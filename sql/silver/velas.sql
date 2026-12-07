-- tabla: silver.velas
-- depende:
-- Tipa las velas nuevas de bronze (las que estan despues del checkpoint) y rechaza
-- las que traen precios o volumenes imposibles.
WITH marca AS (
    SELECT COALESCE(
        (SELECT valor::bigint FROM ops.checkpoints WHERE nombre = 'silver_velas'), 0
    ) AS ultimo_id
),
nuevas AS (
    SELECT b.id,
           b.symbol,
           b.contenido,
           to_timestamp(b.open_time_ms / 1000.0) AS open_time,
           (b.contenido ->> 1)::numeric  AS open,
           (b.contenido ->> 2)::numeric  AS high,
           (b.contenido ->> 3)::numeric  AS low,
           (b.contenido ->> 4)::numeric  AS close,
           (b.contenido ->> 5)::numeric  AS volume,
           (b.contenido ->> 7)::numeric  AS quote_volume,
           (b.contenido ->> 8)::integer  AS num_trades,
           (b.contenido ->> 9)::numeric  AS taker_buy_base,
           (b.contenido ->> 10)::numeric AS taker_buy_quote
    FROM bronze.velas b, marca
    WHERE b.id > marca.ultimo_id
),
validadas AS (
    SELECT *,
           CASE
               WHEN open <= 0 OR high <= 0 OR low <= 0 OR close <= 0 THEN 'precio_no_positivo'
               WHEN high < low OR close > high OR close < low
                    OR open > high OR open < low THEN 'ohlc_inconsistente'
               WHEN volume < 0 OR quote_volume < 0 THEN 'volumen_negativo'
           END AS motivo
    FROM nuevas
),
insertadas AS (
    INSERT INTO silver.velas (symbol, open_time, open, high, low, close, volume, quote_volume,
                              num_trades, taker_buy_base, taker_buy_quote, bronze_id)
    SELECT symbol, open_time, open, high, low, close, volume, quote_volume,
           num_trades, taker_buy_base, taker_buy_quote, id
    FROM validadas
    WHERE motivo IS NULL
    ON CONFLICT (symbol, open_time) DO NOTHING
    RETURNING 1
),
rechazadas AS (
    INSERT INTO silver.rechazos (tabla, bronze_id, motivo, contenido)
    SELECT 'velas', id, motivo, contenido::text
    FROM validadas
    WHERE motivo IS NOT NULL
    ON CONFLICT DO NOTHING
    RETURNING 1
),
checkpoint AS (
    INSERT INTO ops.checkpoints (nombre, valor)
    SELECT 'silver_velas', max(id)::text FROM nuevas HAVING count(*) > 0
    ON CONFLICT (nombre) DO UPDATE SET valor = EXCLUDED.valor, actualizado_en = now()
    RETURNING 1
)
SELECT (SELECT count(*) FROM nuevas)     AS leidas,
       (SELECT count(*) FROM insertadas) AS escritas,
       (SELECT count(*) FROM rechazadas) AS rechazadas;
