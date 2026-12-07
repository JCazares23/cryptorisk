-- prueba: ordenes_signo_correcto
-- capa: gold
-- revisa: gold.fact_ordenes
-- severidad: error
-- Compras suman, ventas restan y las ordenes no ejecutadas no mueven la posicion.
SELECT order_id, side, status, quantity, signed_qty
FROM gold.fact_ordenes
WHERE (status <> 'FILLED' AND signed_qty <> 0)
   OR (status = 'FILLED' AND side = 'BUY' AND signed_qty <> quantity)
   OR (status = 'FILLED' AND side = 'SELL' AND signed_qty <> -quantity);
