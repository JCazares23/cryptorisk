-- tabla: gold.dim_activo
-- depende: silver.velas
-- Una fila por criptomoneda. Tipo 1: los simbolos no cambian.
WITH simbolos AS (
    SELECT DISTINCT symbol FROM silver.velas
),
insertadas AS (
    INSERT INTO gold.dim_activo (symbol, base_asset, quote_asset)
    SELECT symbol, replace(symbol, 'USDT', ''), 'USDT'
    FROM simbolos
    ON CONFLICT (symbol) DO NOTHING
    RETURNING 1
)
SELECT (SELECT count(*) FROM simbolos), (SELECT count(*) FROM insertadas), 0;
