-- tabla: gold.p2_exposicion_por_activo
-- depende: gold.exposicion_actual
-- P2. Cuanta exposicion en dolares tienen hoy nuestros clientes en cada criptomoneda?
CREATE OR REPLACE VIEW gold.p2_exposicion_por_activo AS
SELECT symbol,
       round(sum(exposicion_usd) FILTER (WHERE exposicion_usd > 0), 2) AS larga_usd,
       round(COALESCE(sum(exposicion_usd) FILTER (WHERE exposicion_usd < 0), 0), 2) AS corta_usd,
       round(sum(exposicion_usd), 2) AS neta_usd,
       count(DISTINCT client_id) AS clientes_con_posicion,
       max(actualizado_utc) AS actualizado_utc
FROM gold.exposicion_actual
GROUP BY symbol;
