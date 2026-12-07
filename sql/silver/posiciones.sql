-- tabla: silver.posiciones
-- depende: silver.clientes, silver.velas
-- Posiciones iniciales de cada cliente. Igual que clientes: se reemplazan completas
-- solo cuando cambia el archivo.

DELETE FROM silver.posiciones
WHERE (SELECT archivo_sha256 FROM bronze.posiciones ORDER BY id DESC LIMIT 1)
      IS DISTINCT FROM (SELECT valor FROM ops.checkpoints WHERE nombre = 'silver_posiciones');

WITH archivo AS (
    SELECT archivo_sha256 AS sha FROM bronze.posiciones ORDER BY id DESC LIMIT 1
),
pendiente AS (
    SELECT sha FROM archivo
    WHERE sha IS DISTINCT FROM (SELECT valor FROM ops.checkpoints WHERE nombre = 'silver_posiciones')
),
nuevas AS (
    SELECT b.id,
           b.contenido,
           trim(b.contenido ->> 'client_id')       AS client_id,
           upper(trim(b.contenido ->> 'symbol'))   AS symbol,
           trim(b.contenido ->> 'quantity')        AS cantidad_texto,
           trim(b.contenido ->> 'as_of')           AS fecha_texto,
           row_number() OVER (PARTITION BY b.contenido ->> 'client_id', b.contenido ->> 'symbol'
                              ORDER BY b.id) AS repeticion
    FROM bronze.posiciones b
    JOIN pendiente p ON p.sha = b.archivo_sha256
),
validadas AS (
    SELECT *,
           CASE
               WHEN client_id NOT IN (SELECT client_id FROM silver.clientes) THEN 'cliente_inexistente'
               WHEN symbol NOT IN (SELECT DISTINCT symbol FROM silver.velas) THEN 'simbolo_desconocido'
               WHEN cantidad_texto !~ '^-?[0-9]+(\.[0-9]+)?([eE][-+]?[0-9]+)?$' THEN 'cantidad_invalida'
               WHEN fecha_texto !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}T' THEN 'fecha_invalida'
               WHEN repeticion > 1 THEN 'posicion_duplicada'
           END AS motivo
    FROM nuevas
),
insertadas AS (
    INSERT INTO silver.posiciones (client_id, symbol, quantity, as_of)
    SELECT client_id, symbol, cantidad_texto::numeric, fecha_texto::timestamptz
    FROM validadas
    WHERE motivo IS NULL
    RETURNING 1
),
rechazadas AS (
    INSERT INTO silver.rechazos (tabla, bronze_id, motivo, contenido)
    SELECT 'posiciones', id, motivo, contenido::text
    FROM validadas
    WHERE motivo IS NOT NULL
    ON CONFLICT DO NOTHING
    RETURNING 1
),
checkpoint AS (
    INSERT INTO ops.checkpoints (nombre, valor)
    SELECT 'silver_posiciones', sha FROM pendiente
    ON CONFLICT (nombre) DO UPDATE SET valor = EXCLUDED.valor, actualizado_en = now()
    RETURNING 1
)
SELECT (SELECT count(*) FROM nuevas)     AS leidas,
       (SELECT count(*) FROM insertadas) AS escritas,
       (SELECT count(*) FROM rechazadas) AS rechazadas;
