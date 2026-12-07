-- Gold: modelo estrella. Las vistas de cada pregunta estan en sql/gold/.

CREATE TABLE IF NOT EXISTS gold.dim_tiempo (
    tiempo_key        integer PRIMARY KEY,          -- AAAAMMDDHH
    ts_hora           timestamptz NOT NULL UNIQUE,
    fecha             date NOT NULL,
    hora              integer NOT NULL,
    dia_semana        integer NOT NULL,
    semana_iso        integer NOT NULL,
    mes               integer NOT NULL,
    anio              integer NOT NULL,
    es_fin_de_semana  boolean NOT NULL
);

CREATE TABLE IF NOT EXISTS gold.dim_activo (
    activo_key   serial PRIMARY KEY,
    symbol       text NOT NULL UNIQUE,
    base_asset   text NOT NULL,
    quote_asset  text NOT NULL
);

CREATE TABLE IF NOT EXISTS gold.dim_canal (
    canal_key    serial PRIMARY KEY,
    canal        text NOT NULL UNIQUE,
    descripcion  text NOT NULL
);

-- SCD tipo 2: una fila por version del cliente
CREATE TABLE IF NOT EXISTS gold.dim_cliente (
    cliente_key         bigserial PRIMARY KEY,
    client_id           text NOT NULL,
    segment             text NOT NULL,
    country             text NOT NULL,
    risk_profile        text NOT NULL,
    exposure_limit_usd  numeric NOT NULL,
    signup_date         date NOT NULL,
    valido_desde        timestamptz NOT NULL,
    valido_hasta        timestamptz NOT NULL DEFAULT 'infinity',
    es_actual           boolean NOT NULL DEFAULT true,
    hash_atributos      text NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS dim_cliente_actual ON gold.dim_cliente (client_id) WHERE es_actual;

CREATE TABLE IF NOT EXISTS gold.fact_velas_hora (
    activo_key       integer NOT NULL REFERENCES gold.dim_activo,
    tiempo_key       integer NOT NULL REFERENCES gold.dim_tiempo,
    open             numeric NOT NULL,
    high             numeric NOT NULL,
    low              numeric NOT NULL,
    close            numeric NOT NULL,
    volume           numeric NOT NULL,
    quote_volume     numeric NOT NULL,
    num_trades       integer NOT NULL,
    taker_buy_base   numeric,
    taker_buy_quote  numeric,
    log_return       double precision,
    PRIMARY KEY (activo_key, tiempo_key)
);

CREATE TABLE IF NOT EXISTS gold.fact_ordenes (
    order_id      uuid PRIMARY KEY,
    tiempo_key    integer NOT NULL REFERENCES gold.dim_tiempo,
    cliente_key   bigint NOT NULL REFERENCES gold.dim_cliente,
    activo_key    integer NOT NULL REFERENCES gold.dim_activo,
    canal_key     integer NOT NULL REFERENCES gold.dim_canal,
    side          text NOT NULL,
    order_type    text NOT NULL,
    status        text NOT NULL,
    quantity      numeric NOT NULL,
    price         numeric NOT NULL,
    notional_usd  numeric NOT NULL,
    signed_qty    numeric NOT NULL,
    event_time    timestamptz NOT NULL,
    es_tardio     boolean NOT NULL
);

-- Foto de cada hora: posicion de cada cliente en cada cripto al cierre de la hora
CREATE TABLE IF NOT EXISTS gold.fact_exposicion_hora (
    cliente_key         bigint NOT NULL REFERENCES gold.dim_cliente,
    activo_key          integer NOT NULL REFERENCES gold.dim_activo,
    tiempo_key          integer NOT NULL REFERENCES gold.dim_tiempo,
    posicion_qty        numeric NOT NULL,
    precio_valuacion    numeric NOT NULL,
    exposicion_usd      numeric NOT NULL,
    exposicion_abs_usd  numeric NOT NULL,
    limite_usd_vigente  numeric NOT NULL,
    PRIMARY KEY (cliente_key, activo_key, tiempo_key)
);
CREATE INDEX IF NOT EXISTS exposicion_tiempo ON gold.fact_exposicion_hora (tiempo_key);

CREATE TABLE IF NOT EXISTS gold.fact_pronostico_volatilidad (
    activo_key            integer NOT NULL REFERENCES gold.dim_activo,
    tiempo_key            integer NOT NULL REFERENCES gold.dim_tiempo,
    modelo                text NOT NULL,
    vol_pronosticada_24h  double precision NOT NULL,
    vol_ingenua_24h       double precision NOT NULL,
    vol_observada_24h     double precision,
    error_abs_modelo      double precision,
    error_abs_ingenua     double precision,
    PRIMARY KEY (activo_key, tiempo_key, modelo)
);

-- Resultado de la validacion del modelo en cada entrenamiento
CREATE TABLE IF NOT EXISTS gold.evaluacion_modelo (
    tiempo_key              integer NOT NULL,
    modelo                  text NOT NULL,
    symbol                  text NOT NULL,
    mae                     double precision NOT NULL,
    rmse                    double precision NOT NULL,
    n                       integer NOT NULL,
    mejora_vs_ingenua_pct   double precision,
    elegido                 boolean NOT NULL DEFAULT false,
    PRIMARY KEY (tiempo_key, modelo, symbol)
);
