-- prueba: dim_cliente_una_version_actual
-- capa: gold
-- revisa: gold.dim_cliente
-- severidad: error
-- SCD tipo 2: cada cliente tiene exactamente una version actual y sus vigencias no se enciman.
SELECT a.client_id, a.cliente_key, b.cliente_key AS otra_version
FROM gold.dim_cliente a
JOIN gold.dim_cliente b
  ON a.client_id = b.client_id
 AND a.cliente_key < b.cliente_key
 AND a.valido_desde < b.valido_hasta
 AND b.valido_desde < a.valido_hasta
UNION ALL
SELECT client_id, NULL, NULL
FROM gold.dim_cliente
GROUP BY client_id
HAVING count(*) FILTER (WHERE es_actual) <> 1;
