-- tabla: silver.ordenes
-- depende: silver.clientes, silver.velas
-- Parsea las lineas nuevas de bronze.ordenes, valida cada campo, quita duplicados
-- por order_id y manda las filas malas a silver.rechazos con su motivo.
WITH marca AS (
    SELECT COALESCE(
        (SELECT valor::bigint FROM ops.checkpoints WHERE nombre = 'silver_ordenes'), 0
    ) AS ultimo_id
),
nuevas AS (
    SELECT b.id,
           b.contenido,
           CASE WHEN b.contenido IS JSON OBJECT THEN b.contenido::jsonb END AS j
    FROM bronze.ordenes b, marca
    WHERE b.id > marca.ultimo_id
),
campos AS (
    SELECT id,
           contenido,
           j,
           j ->> 'order_id'          AS order_id,
           j ->> 'event_time'        AS evento_texto,
           j ->> 'emitido_en'        AS emitido_texto,
           j ->> 'client_id'         AS client_id,
           upper(j ->> 'symbol')     AS symbol,
           upper(j ->> 'side')       AS side,
           upper(j ->> 'order_type') AS order_type,
           j ->> 'quantity'          AS cantidad_texto,
           j ->> 'price'             AS precio_texto,
           upper(j ->> 'channel')    AS channel,
           upper(j ->> 'status')     AS status,
           row_number() OVER (PARTITION BY j ->> 'order_id' ORDER BY id) AS repeticion
    FROM nuevas
),
validadas AS (
    SELECT *,
           CASE
               WHEN j IS NULL THEN 'json_invalido'
               WHEN order_id IS NULL
                    OR order_id !~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
                    THEN 'order_id_invalido'
               WHEN evento_texto IS NULL
                    OR evento_texto !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}'
                    THEN 'fecha_invalida'
               WHEN client_id IS NULL
                    OR client_id NOT IN (SELECT client_id FROM silver.clientes) THEN 'cliente_inexistente'
               WHEN symbol IS NULL
                    OR symbol NOT IN (SELECT DISTINCT symbol FROM silver.velas) THEN 'simbolo_desconocido'
               WHEN side IS NULL OR side NOT IN ('BUY', 'SELL') THEN 'lado_invalido'
               WHEN status IS NULL OR status NOT IN ('FILLED', 'REJECTED', 'CANCELLED') THEN 'estado_invalido'
               WHEN cantidad_texto IS NULL
                    OR cantidad_texto !~ '^-?[0-9]+(\.[0-9]+)?([eE][-+]?[0-9]+)?$' THEN 'cantidad_invalida'
               WHEN cantidad_texto::numeric <= 0 THEN 'cantidad_invalida'
               WHEN precio_texto IS NULL
                    OR precio_texto !~ '^-?[0-9]+(\.[0-9]+)?([eE][-+]?[0-9]+)?$' THEN 'precio_invalido'
               WHEN precio_texto::numeric <= 0 THEN 'precio_invalido'
               WHEN repeticion > 1 THEN 'order_id_duplicado'
               WHEN EXISTS (SELECT 1 FROM silver.ordenes s WHERE s.order_id = campos.order_id::uuid)
                    THEN 'order_id_duplicado'
           END AS motivo
    FROM campos
),
insertadas AS (
    INSERT INTO silver.ordenes (order_id, event_time, emitido_en, client_id, symbol, side,
                                order_type, quantity, price, notional_usd, signed_qty,
                                channel, status, es_tardio, bronze_id)
    SELECT order_id::uuid,
           evento_texto::timestamptz,
           emitido_texto::timestamptz,
           client_id,
           symbol,
           side,
           COALESCE(order_type, 'DESCONOCIDO'),
           cantidad_texto::numeric,
           precio_texto::numeric,
           cantidad_texto::numeric * precio_texto::numeric,
           CASE
               WHEN status <> 'FILLED' THEN 0
               WHEN side = 'BUY' THEN cantidad_texto::numeric
               ELSE -cantidad_texto::numeric
           END,
           COALESCE(channel, 'DESCONOCIDO'),
           status,
           COALESCE(emitido_texto::timestamptz - evento_texto::timestamptz > interval '60 seconds', false),
           id
    FROM validadas
    WHERE motivo IS NULL
    ON CONFLICT (order_id) DO NOTHING
    RETURNING 1
),
rechazadas AS (
    INSERT INTO silver.rechazos (tabla, bronze_id, motivo, contenido)
    SELECT 'ordenes', id, motivo, contenido
    FROM validadas
    WHERE motivo IS NOT NULL
    ON CONFLICT DO NOTHING
    RETURNING 1
),
checkpoint AS (
    INSERT INTO ops.checkpoints (nombre, valor)
    SELECT 'silver_ordenes', max(id)::text FROM nuevas HAVING count(*) > 0
    ON CONFLICT (nombre) DO UPDATE SET valor = EXCLUDED.valor, actualizado_en = now()
    RETURNING 1
)
SELECT (SELECT count(*) FROM nuevas)     AS leidas,
       (SELECT count(*) FROM insertadas) AS escritas,
       (SELECT count(*) FROM rechazadas) AS rechazadas;
