-- tabla: gold.p5_volumen_vs_mercado
-- depende: gold.fact_ordenes, gold.fact_velas_hora, gold.dim_activo, gold.dim_tiempo
-- P5. Cada hora, cuanto operan nuestros clientes comparado con el volumen del mercado?
-- participacion_pb = puntos base (1 pb = 0.01 %).
CREATE OR REPLACE VIEW gold.p5_volumen_vs_mercado AS
WITH clientes AS (
    SELECT tiempo_key, activo_key, count(*) AS ordenes, sum(notional_usd) AS volumen_usd
    FROM gold.fact_ordenes
    WHERE status = 'FILLED'
    GROUP BY 1, 2
)
SELECT t.ts_hora AS hora_utc,
       a.symbol,
       c.ordenes,
       round(c.volumen_usd, 2) AS volumen_clientes_usd,
       round(v.quote_volume, 2) AS volumen_mercado_usd,
       round(c.volumen_usd / NULLIF(v.quote_volume, 0) * 10000, 2) AS participacion_pb
FROM clientes c
JOIN gold.fact_velas_hora v USING (tiempo_key, activo_key)
JOIN gold.dim_activo a USING (activo_key)
JOIN gold.dim_tiempo t USING (tiempo_key);
