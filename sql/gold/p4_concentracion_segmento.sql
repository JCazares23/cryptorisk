-- tabla: gold.p4_concentracion_segmento
-- depende: gold.exposicion_actual, gold.p1_volatilidad_esperada
-- P4. Que segmentos y perfiles concentran mas exposicion en las 2 criptomonedas con
-- mayor volatilidad esperada?
CREATE OR REPLACE VIEW gold.p4_concentracion_segmento AS
WITH mas_volatiles AS (
    SELECT symbol FROM gold.p1_volatilidad_esperada WHERE ranking <= 2
),
por_grupo AS (
    SELECT e.symbol, e.segment, e.risk_profile, sum(e.exposicion_abs_usd) AS exposicion_usd
    FROM gold.exposicion_actual e
    JOIN mas_volatiles m ON m.symbol = e.symbol
    GROUP BY 1, 2, 3
)
SELECT symbol,
       segment,
       risk_profile,
       round(exposicion_usd, 2) AS exposicion_usd,
       round(exposicion_usd / sum(exposicion_usd) OVER (PARTITION BY symbol) * 100, 1) AS pct_del_activo
FROM por_grupo;
