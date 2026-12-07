-- Una capa por esquema: bronze (crudo), silver (limpio), gold (modelo estrella y vistas)
-- y ops (control del flujo: checkpoints y registro de corridas).
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE SCHEMA IF NOT EXISTS silver;
CREATE SCHEMA IF NOT EXISTS gold;
CREATE SCHEMA IF NOT EXISTS ops;
