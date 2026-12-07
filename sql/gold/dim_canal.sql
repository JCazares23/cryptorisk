-- tabla: gold.dim_canal
-- depende:
-- Catalogo fijo de canales. DESCONOCIDO recibe las ordenes que llegan sin canal.
WITH canales (canal, descripcion) AS (
    VALUES ('WEB', 'Sitio web'),
           ('MOBILE', 'Aplicacion movil'),
           ('API', 'API para clientes institucionales'),
           ('DESCONOCIDO', 'La orden llego sin canal')
),
insertadas AS (
    INSERT INTO gold.dim_canal (canal, descripcion)
    SELECT canal, descripcion FROM canales
    ON CONFLICT (canal) DO NOTHING
    RETURNING 1
)
SELECT (SELECT count(*) FROM canales), (SELECT count(*) FROM insertadas), 0;
