-- tabla: gold.p2_exposicion_por_activo
-- depende: gold.exposicion_actual
-- P2. Cuanta exposicion en dolares tienen hoy nuestros clientes en cada criptomoneda?
-- No hay columna "corta": sin margen los clientes no pueden tener posiciones negativas.
CREATE OR REPLACE VIEW gold.p2_exposicion_por_activo AS
SELECT symbol,
       round(sum(exposicion_usd), 2) AS exposicion_usd,
       count(DISTINCT client_id) AS clientes_con_posicion,
       round(sum(exposicion_usd) / sum(sum(exposicion_usd)) OVER () * 100, 1) AS pct_del_total,
       max(actualizado_utc) AS actualizado_utc
FROM gold.exposicion_actual
GROUP BY symbol;
