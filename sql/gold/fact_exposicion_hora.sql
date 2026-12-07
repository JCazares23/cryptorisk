-- tabla: gold.fact_exposicion_hora
-- depende: gold.fact_ordenes, gold.fact_velas_hora, gold.dim_cliente, gold.dim_activo, gold.dim_tiempo, silver.posiciones
-- Grano: un cliente y una criptomoneda al cierre de una hora (solo posiciones distintas de 0).
-- posicion = posicion inicial + suma de ordenes FILLED antes del fin de la hora,
-- valuada con el cierre de esa hora y comparada con el limite vigente en esa hora.
-- Incremental: solo se recalculan las horas desde la orden pendiente mas vieja (por
-- ordenes tardias) o desde la siguiente hora que todavia no se calcula.

-- 1) rango de horas a recalcular
DROP TABLE IF EXISTS rango_exposicion;
CREATE TEMP TABLE rango_exposicion AS
SELECT
    -- la hora mas vieja entre: orden pendiente y siguiente hora sin calcular
    GREATEST(
        LEAST(
            (SELECT min(date_trunc('hour', event_time)) FROM silver.ordenes WHERE NOT procesada_gold),
            COALESCE(
                (SELECT valor::timestamptz + interval '1 hour' FROM ops.checkpoints
                 WHERE nombre = 'gold_exposicion'),
                (SELECT min(as_of) FROM silver.posiciones)
            )
        ),
        (SELECT min(as_of) FROM silver.posiciones)
    ) AS desde,
    -- ultima hora que ya tiene vela en todas las criptomonedas
    (SELECT min(ultima) FROM (
        SELECT max(t.ts_hora) AS ultima
        FROM gold.fact_velas_hora f JOIN gold.dim_tiempo t USING (tiempo_key)
        GROUP BY f.activo_key
    ) x) AS hasta,
    (SELECT min(as_of) FROM silver.posiciones) AS inicio_posiciones;
-- sin estadisticas el planificador cree que la tabla temporal es grande y se vuelve lento
ANALYZE rango_exposicion;

-- 2) borrar las horas que se van a recalcular
DELETE FROM gold.fact_exposicion_hora f
USING gold.dim_tiempo t, rango_exposicion r
WHERE f.tiempo_key = t.tiempo_key
  AND t.ts_hora >= r.desde;

-- 3) recalcular, marcar las ordenes como procesadas y mover el checkpoint
-- (los WITH que modifican datos se ejecutan aunque el SELECT final no los use)
WITH r AS (
    SELECT * FROM rango_exposicion
),
horas AS (
    SELECT t.tiempo_key, t.ts_hora
    FROM gold.dim_tiempo t, r
    WHERE t.ts_hora >= r.inicio_posiciones
      AND t.ts_hora <= r.hasta
      AND r.desde <= r.hasta  -- si no hay horas nuevas no se calcula nada
),
movimientos AS (
    SELECT c.client_id, a.symbol, date_trunc('hour', o.event_time) AS hora, sum(o.signed_qty) AS qty
    FROM gold.fact_ordenes o
    JOIN gold.dim_cliente c USING (cliente_key)
    JOIN gold.dim_activo a USING (activo_key)
    WHERE o.status = 'FILLED'
      AND o.event_time >= (SELECT inicio_posiciones FROM r)
    GROUP BY 1, 2, 3
),
pares AS (
    SELECT client_id, symbol FROM silver.posiciones
    UNION
    SELECT client_id, symbol FROM movimientos
),
rejilla AS (
    SELECT p.client_id, p.symbol, h.tiempo_key, h.ts_hora,
           COALESCE(pi.quantity, 0) AS inicial,
           COALESCE(m.qty, 0) AS movimiento
    FROM pares p
    CROSS JOIN horas h
    LEFT JOIN silver.posiciones pi ON pi.client_id = p.client_id AND pi.symbol = p.symbol
    LEFT JOIN movimientos m ON m.client_id = p.client_id AND m.symbol = p.symbol AND m.hora = h.ts_hora
),
acumulado AS (
    SELECT client_id, symbol, tiempo_key, ts_hora,
           inicial + sum(movimiento) OVER (PARTITION BY client_id, symbol ORDER BY ts_hora) AS posicion
    FROM rejilla
),
calculadas AS (
    SELECT x.*
    FROM acumulado x, r
    WHERE x.ts_hora >= r.desde
),
insertadas AS (
    INSERT INTO gold.fact_exposicion_hora (cliente_key, activo_key, tiempo_key, posicion_qty,
                                           precio_valuacion, exposicion_usd, exposicion_abs_usd,
                                           limite_usd_vigente)
    SELECT c.cliente_key, a.activo_key, x.tiempo_key, x.posicion, v.close,
           x.posicion * v.close, abs(x.posicion * v.close), c.exposure_limit_usd
    FROM calculadas x
    JOIN gold.dim_activo a ON a.symbol = x.symbol
    JOIN gold.fact_velas_hora v ON v.activo_key = a.activo_key AND v.tiempo_key = x.tiempo_key
    JOIN gold.dim_cliente c
      ON c.client_id = x.client_id
     AND x.ts_hora + interval '1 hour' > c.valido_desde
     AND x.ts_hora + interval '1 hour' <= c.valido_hasta
    WHERE x.posicion <> 0
    RETURNING 1
),
procesadas AS (
    UPDATE silver.ordenes
    SET procesada_gold = true
    WHERE NOT procesada_gold
      AND date_trunc('hour', event_time) <= (SELECT hasta FROM r)
    RETURNING 1
),
checkpoint AS (
    INSERT INTO ops.checkpoints (nombre, valor)
    SELECT 'gold_exposicion', hasta::text FROM r WHERE hasta IS NOT NULL
    ON CONFLICT (nombre) DO UPDATE SET valor = EXCLUDED.valor, actualizado_en = now()
    RETURNING 1
)
SELECT (SELECT count(*) FROM calculadas),
       (SELECT count(*) FROM insertadas),
       0;
