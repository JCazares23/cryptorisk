-- prueba: velas_sin_huecos
-- capa: gold
-- revisa: gold.fact_velas_hora
-- severidad: aviso
-- Horas que faltan entre la primera y la ultima vela de cada cripto. Es aviso y no error
-- porque a veces Binance no publica alguna hora (mantenimiento) y no se puede inventar.
WITH limites AS (
    SELECT f.activo_key, min(t.ts_hora) AS desde, max(t.ts_hora) AS hasta
    FROM gold.fact_velas_hora f
    JOIN gold.dim_tiempo t USING (tiempo_key)
    GROUP BY f.activo_key
)
SELECT a.symbol, t.ts_hora AS hora_faltante
FROM limites l
JOIN gold.dim_activo a USING (activo_key)
JOIN gold.dim_tiempo t ON t.ts_hora BETWEEN l.desde AND l.hasta
LEFT JOIN gold.fact_velas_hora f ON f.activo_key = l.activo_key AND f.tiempo_key = t.tiempo_key
WHERE f.tiempo_key IS NULL;
