-- tabla: gold.dim_cliente
-- depende: silver.clientes
-- SCD tipo 2 para segment, risk_profile y exposure_limit_usd: si cambian se cierra la
-- version actual y se abre una nueva. country y signup_date son correcciones de captura
-- y se sobrescriben (tipo 1). Si nada cambio, no se toca ninguna fila.

-- 1) cerrar la version actual de los clientes que cambiaron
UPDATE gold.dim_cliente d
SET valido_hasta = now(),
    es_actual = false
FROM silver.clientes s
WHERE d.client_id = s.client_id
  AND d.es_actual
  AND d.hash_atributos <> md5(s.segment || '|' || s.risk_profile || '|' || s.exposure_limit_usd::text);

-- 2) tipo 1: corregir pais y fecha de alta en todas las versiones
UPDATE gold.dim_cliente d
SET country = s.country,
    signup_date = s.signup_date
FROM silver.clientes s
WHERE d.client_id = s.client_id
  AND (d.country <> s.country OR d.signup_date <> s.signup_date);

-- 3) abrir version nueva para clientes nuevos o que cambiaron
WITH origen AS (
    SELECT s.*,
           md5(s.segment || '|' || s.risk_profile || '|' || s.exposure_limit_usd::text) AS hash_atributos
    FROM silver.clientes s
),
insertadas AS (
    INSERT INTO gold.dim_cliente (client_id, segment, country, risk_profile, exposure_limit_usd,
                                  signup_date, valido_desde, valido_hasta, es_actual, hash_atributos)
    SELECT o.client_id, o.segment, o.country, o.risk_profile, o.exposure_limit_usd, o.signup_date,
           -- la primera version vale desde siempre para poder evaluar horas pasadas
           CASE WHEN EXISTS (SELECT 1 FROM gold.dim_cliente d WHERE d.client_id = o.client_id)
                THEN now() ELSE '-infinity'::timestamptz END,
           'infinity'::timestamptz,
           true,
           o.hash_atributos
    FROM origen o
    WHERE NOT EXISTS (
        SELECT 1 FROM gold.dim_cliente d WHERE d.client_id = o.client_id AND d.es_actual
    )
    RETURNING 1
)
SELECT (SELECT count(*) FROM origen), (SELECT count(*) FROM insertadas), 0;
