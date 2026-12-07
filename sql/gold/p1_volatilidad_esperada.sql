-- tabla: gold.p1_volatilidad_esperada
-- depende: gold.fact_pronostico_volatilidad, gold.dim_activo, gold.dim_tiempo
-- P1. Que criptomonedas van a estar mas volatiles en las proximas 24 horas?
CREATE OR REPLACE VIEW gold.p1_volatilidad_esperada AS
SELECT a.symbol,
       t.ts_hora AS emitido_utc,
       f.modelo,
       round((f.vol_pronosticada_24h * 100)::numeric, 2) AS vol_esperada_24h_pct,
       round((f.vol_ingenua_24h * 100)::numeric, 2) AS vol_ultimas_24h_pct,
       rank() OVER (ORDER BY f.vol_pronosticada_24h DESC) AS ranking
FROM gold.fact_pronostico_volatilidad f
JOIN gold.dim_activo a USING (activo_key)
JOIN gold.dim_tiempo t USING (tiempo_key)
WHERE f.tiempo_key = (SELECT max(tiempo_key) FROM gold.fact_pronostico_volatilidad);
