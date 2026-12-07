-- prueba: velas_ohlc_consistente
-- capa: silver
-- revisa: silver.velas
-- severidad: error
-- El maximo debe ser mayor o igual que el minimo y la apertura y el cierre deben estar entre los dos.
SELECT symbol, open_time, open, high, low, close
FROM silver.velas
WHERE high < low
   OR open NOT BETWEEN low AND high
   OR close NOT BETWEEN low AND high
   OR volume < 0;
