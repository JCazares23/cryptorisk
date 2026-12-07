-- prueba: clientes_limite_valido
-- capa: silver
-- revisa: silver.clientes
-- severidad: error
-- Todo cliente necesita un limite mayor a cero y un segmento y perfil conocidos.
SELECT client_id, segment, risk_profile, exposure_limit_usd
FROM silver.clientes
WHERE exposure_limit_usd <= 0
   OR segment NOT IN ('RETAIL', 'PRO', 'INSTITUTIONAL')
   OR risk_profile NOT IN ('CONSERVADOR', 'MODERADO', 'AGRESIVO');
