-- tabla: gold.dim_tiempo
-- depende:
-- Una fila por hora. El rango es fijo para que correr dos veces no agregue filas.
WITH horas AS (
    SELECT generate_series(
        timestamptz '2025-11-01 00:00+00',
        timestamptz '2027-12-31 23:00+00',
        interval '1 hour'
    ) AS ts_hora
),
insertadas AS (
    INSERT INTO gold.dim_tiempo (tiempo_key, ts_hora, fecha, hora, dia_semana, semana_iso,
                                 mes, anio, es_fin_de_semana)
    SELECT to_char(ts_hora, 'YYYYMMDDHH24')::integer,
           ts_hora,
           ts_hora::date,
           extract(hour FROM ts_hora)::integer,
           extract(isodow FROM ts_hora)::integer,
           extract(week FROM ts_hora)::integer,
           extract(month FROM ts_hora)::integer,
           extract(year FROM ts_hora)::integer,
           extract(isodow FROM ts_hora) IN (6, 7)
    FROM horas
    ON CONFLICT (tiempo_key) DO NOTHING
    RETURNING 1
)
SELECT (SELECT count(*) FROM horas), (SELECT count(*) FROM insertadas), 0;
