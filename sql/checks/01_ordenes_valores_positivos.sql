-- prueba: ordenes_valores_positivos
-- capa: silver
-- revisa: silver.ordenes
-- severidad: error
-- Ninguna orden puede tener cantidad, precio o monto en cero o negativos.
SELECT order_id, quantity, price, notional_usd
FROM silver.ordenes
WHERE quantity <= 0 OR price <= 0 OR notional_usd <= 0;
