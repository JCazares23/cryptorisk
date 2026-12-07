-- prueba: exposicion_calculo
-- capa: gold
-- revisa: gold.fact_exposicion_hora
-- severidad: error
-- La exposicion debe ser posicion por precio y el limite vigente debe ser positivo.
SELECT cliente_key, activo_key, tiempo_key, posicion_qty, precio_valuacion, exposicion_usd
FROM gold.fact_exposicion_hora
WHERE abs(exposicion_usd - posicion_qty * precio_valuacion) > 0.01
   OR exposicion_abs_usd <> abs(exposicion_usd)
   OR limite_usd_vigente <= 0;
