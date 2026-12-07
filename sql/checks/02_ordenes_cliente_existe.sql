-- prueba: ordenes_cliente_existe
-- capa: silver
-- revisa: silver.ordenes
-- severidad: error
-- Cada orden debe pertenecer a un cliente del catalogo.
SELECT o.order_id, o.client_id
FROM silver.ordenes o
LEFT JOIN silver.clientes c ON c.client_id = o.client_id
WHERE c.client_id IS NULL;
