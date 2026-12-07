-- tabla: gold.p3_clientes_limite
-- depende: gold.exposicion_actual
-- P3. Que clientes ya rebasaron su limite o estan a punto de hacerlo?
-- OK menos de 80 %, ALERTA desde 80 %, REBASADO desde 100 %.
CREATE OR REPLACE VIEW gold.p3_clientes_limite AS
WITH por_cliente AS (
    SELECT client_id, segment, risk_profile, limite_usd,
           sum(exposicion_abs_usd) AS exposicion_usd,
           (array_agg(symbol ORDER BY exposicion_abs_usd DESC))[1] AS mayor_activo
    FROM gold.exposicion_actual
    GROUP BY client_id, segment, risk_profile, limite_usd
)
SELECT client_id,
       segment,
       risk_profile,
       round(exposicion_usd, 2) AS exposicion_usd,
       limite_usd,
       round(exposicion_usd / limite_usd * 100, 1) AS uso_pct,
       CASE
           WHEN exposicion_usd >= limite_usd THEN 'REBASADO'
           WHEN exposicion_usd >= 0.8 * limite_usd THEN 'ALERTA'
           ELSE 'OK'
       END AS estado,
       mayor_activo
FROM por_cliente;
