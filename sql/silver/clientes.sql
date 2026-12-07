-- tabla: silver.clientes
-- depende:
-- Si llego una version nueva de clients.csv (otro sha256) se reemplaza el catalogo
-- completo. Si es el mismo archivo no se hace nada.

-- 1) vaciar el catalogo solo cuando hay un archivo nuevo
DELETE FROM silver.clientes
WHERE (SELECT archivo_sha256 FROM bronze.clientes ORDER BY id DESC LIMIT 1)
      IS DISTINCT FROM (SELECT valor FROM ops.checkpoints WHERE nombre = 'silver_clientes');

-- 2) cargar y validar el archivo nuevo
WITH archivo AS (
    SELECT archivo_sha256 AS sha FROM bronze.clientes ORDER BY id DESC LIMIT 1
),
pendiente AS (
    SELECT sha FROM archivo
    WHERE sha IS DISTINCT FROM (SELECT valor FROM ops.checkpoints WHERE nombre = 'silver_clientes')
),
nuevas AS (
    SELECT b.id,
           b.contenido,
           b.archivo_sha256,
           trim(b.contenido ->> 'client_id')          AS client_id,
           upper(trim(b.contenido ->> 'segment'))     AS segment,
           upper(trim(b.contenido ->> 'country'))     AS country,
           upper(trim(b.contenido ->> 'risk_profile')) AS risk_profile,
           trim(b.contenido ->> 'exposure_limit_usd') AS limite_texto,
           trim(b.contenido ->> 'signup_date')        AS fecha_texto,
           row_number() OVER (PARTITION BY b.contenido ->> 'client_id' ORDER BY b.id) AS repeticion
    FROM bronze.clientes b
    JOIN pendiente p ON p.sha = b.archivo_sha256
),
validadas AS (
    SELECT *,
           CASE
               WHEN client_id IS NULL OR client_id !~ '^C[0-9]{4}$' THEN 'client_id_invalido'
               WHEN segment NOT IN ('RETAIL', 'PRO', 'INSTITUTIONAL') THEN 'segmento_invalido'
               WHEN risk_profile NOT IN ('CONSERVADOR', 'MODERADO', 'AGRESIVO') THEN 'perfil_invalido'
               WHEN limite_texto !~ '^[0-9]+(\.[0-9]+)?$' THEN 'limite_invalido'
               WHEN limite_texto::numeric <= 0 THEN 'limite_invalido'
               WHEN fecha_texto !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' THEN 'fecha_invalida'
               WHEN repeticion > 1 THEN 'client_id_duplicado'
           END AS motivo
    FROM nuevas
),
insertadas AS (
    INSERT INTO silver.clientes (client_id, segment, country, risk_profile,
                                 exposure_limit_usd, signup_date, archivo_sha256)
    SELECT client_id, segment, country, risk_profile,
           limite_texto::numeric, fecha_texto::date, archivo_sha256
    FROM validadas
    WHERE motivo IS NULL
    RETURNING 1
),
rechazadas AS (
    INSERT INTO silver.rechazos (tabla, bronze_id, motivo, contenido)
    SELECT 'clientes', id, motivo, contenido::text
    FROM validadas
    WHERE motivo IS NOT NULL
    ON CONFLICT DO NOTHING
    RETURNING 1
),
checkpoint AS (
    INSERT INTO ops.checkpoints (nombre, valor)
    SELECT 'silver_clientes', sha FROM pendiente
    ON CONFLICT (nombre) DO UPDATE SET valor = EXCLUDED.valor, actualizado_en = now()
    RETURNING 1
)
SELECT (SELECT count(*) FROM nuevas)     AS leidas,
       (SELECT count(*) FROM insertadas) AS escritas,
       (SELECT count(*) FROM rechazadas) AS rechazadas;
