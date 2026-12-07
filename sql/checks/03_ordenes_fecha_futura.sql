-- prueba: ordenes_fecha_futura
-- capa: silver
-- revisa: silver.ordenes
-- severidad: error
-- Una orden no puede venir del futuro (se deja 5 minutos de tolerancia por relojes).
SELECT order_id, event_time
FROM silver.ordenes
WHERE event_time > now() + interval '5 minutes';
