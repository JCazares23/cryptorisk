-- prueba: exposicion_sin_cortos
-- capa: gold
-- revisa: gold.fact_exposicion_hora
-- severidad: aviso
-- Regla de negocio: sin margen no hay posiciones negativas. El simulador ya rechaza las
-- ventas sin saldo; esta prueba vigila que no aparezcan. Es aviso porque una orden tardia
-- puede dejar una posicion negativa por unos minutos en el corte de una hora.
SELECT cliente_key, activo_key, tiempo_key, posicion_qty
FROM gold.fact_exposicion_hora
WHERE posicion_qty < 0;
