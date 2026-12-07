-- tabla: gold.exposicion_actual
-- depende: gold.fact_exposicion_hora, gold.fact_ordenes, gold.fact_velas_hora, gold.dim_cliente, gold.dim_activo
-- Vista: posicion de la ultima hora cerrada mas las ordenes que llegaron despues,
-- valuada con el ultimo cierre. Es lo que ve Laura "ahora".
CREATE OR REPLACE VIEW gold.exposicion_actual AS
WITH ultima_hora AS (
    SELECT max(tiempo_key) AS tiempo_key FROM gold.fact_exposicion_hora
),
base AS (
    SELECT c.client_id, f.activo_key, f.posicion_qty
    FROM gold.fact_exposicion_hora f
    JOIN gold.dim_cliente c USING (cliente_key)
    WHERE f.tiempo_key = (SELECT tiempo_key FROM ultima_hora)
),
despues AS (
    SELECT c.client_id, o.activo_key, sum(o.signed_qty) AS qty
    FROM gold.fact_ordenes o
    JOIN gold.dim_cliente c USING (cliente_key)
    WHERE o.tiempo_key > (SELECT tiempo_key FROM ultima_hora)
      AND o.status = 'FILLED'
    GROUP BY 1, 2
),
posicion AS (
    SELECT COALESCE(b.client_id, d.client_id) AS client_id,
           COALESCE(b.activo_key, d.activo_key) AS activo_key,
           COALESCE(b.posicion_qty, 0) + COALESCE(d.qty, 0) AS posicion_qty
    FROM base b
    FULL JOIN despues d ON d.client_id = b.client_id AND d.activo_key = b.activo_key
),
precio AS (
    SELECT DISTINCT ON (activo_key) activo_key, close
    FROM gold.fact_velas_hora
    ORDER BY activo_key, tiempo_key DESC
)
SELECT p.client_id,
       c.cliente_key,
       c.segment,
       c.risk_profile,
       a.symbol,
       p.posicion_qty,
       pr.close AS precio_usd,
       p.posicion_qty * pr.close AS exposicion_usd,
       abs(p.posicion_qty * pr.close) AS exposicion_abs_usd,
       c.exposure_limit_usd AS limite_usd,
       (SELECT max(event_time) FROM gold.fact_ordenes) AS actualizado_utc
FROM posicion p
JOIN gold.dim_cliente c ON c.client_id = p.client_id AND c.es_actual
JOIN gold.dim_activo a ON a.activo_key = p.activo_key
JOIN precio pr ON pr.activo_key = p.activo_key
WHERE p.posicion_qty <> 0;
