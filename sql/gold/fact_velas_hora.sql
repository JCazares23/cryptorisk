-- tabla: gold.fact_velas_hora
-- depende: silver.velas, gold.dim_activo, gold.dim_tiempo
-- Grano: una criptomoneda en una hora cerrada. Solo se agregan las horas que faltan.
WITH con_retorno AS (
    SELECT v.*,
           ln(v.close / lag(v.close) OVER (PARTITION BY v.symbol ORDER BY v.open_time))::double precision
               AS log_return
    FROM silver.velas v
),
nuevas AS (
    SELECT a.activo_key, t.tiempo_key, r.*
    FROM con_retorno r
    JOIN gold.dim_activo a ON a.symbol = r.symbol
    JOIN gold.dim_tiempo t ON t.ts_hora = r.open_time
    WHERE NOT EXISTS (
        SELECT 1 FROM gold.fact_velas_hora f
        WHERE f.activo_key = a.activo_key AND f.tiempo_key = t.tiempo_key
    )
),
insertadas AS (
    INSERT INTO gold.fact_velas_hora (activo_key, tiempo_key, open, high, low, close, volume,
                                      quote_volume, num_trades, taker_buy_base, taker_buy_quote,
                                      log_return)
    SELECT activo_key, tiempo_key, open, high, low, close, volume,
           quote_volume, num_trades, taker_buy_base, taker_buy_quote, log_return
    FROM nuevas
    ON CONFLICT (activo_key, tiempo_key) DO NOTHING
    RETURNING 1
)
SELECT (SELECT count(*) FROM nuevas), (SELECT count(*) FROM insertadas), 0;
