-- Silver: datos tipados, limpios y sin duplicados.

CREATE TABLE IF NOT EXISTS silver.velas (
    symbol           text NOT NULL,
    open_time        timestamptz NOT NULL,
    open             numeric NOT NULL,
    high             numeric NOT NULL,
    low              numeric NOT NULL,
    close            numeric NOT NULL,
    volume           numeric NOT NULL,
    quote_volume     numeric NOT NULL,
    num_trades       integer NOT NULL,
    taker_buy_base   numeric,
    taker_buy_quote  numeric,
    bronze_id        bigint NOT NULL,
    PRIMARY KEY (symbol, open_time)
);

CREATE TABLE IF NOT EXISTS silver.clientes (
    client_id           text PRIMARY KEY,
    segment             text NOT NULL,
    country             text NOT NULL,
    risk_profile        text NOT NULL,
    exposure_limit_usd  numeric NOT NULL,
    signup_date         date NOT NULL,
    archivo_sha256      text NOT NULL
);

CREATE TABLE IF NOT EXISTS silver.posiciones (
    client_id  text NOT NULL,
    symbol     text NOT NULL,
    quantity   numeric NOT NULL,
    as_of      timestamptz NOT NULL,
    PRIMARY KEY (client_id, symbol)
);

CREATE TABLE IF NOT EXISTS silver.ordenes (
    order_id        uuid PRIMARY KEY,
    event_time      timestamptz NOT NULL,
    emitido_en      timestamptz,
    client_id       text NOT NULL,
    symbol          text NOT NULL,
    side            text NOT NULL,
    order_type      text NOT NULL,
    quantity        numeric NOT NULL,
    price           numeric NOT NULL,
    notional_usd    numeric NOT NULL,
    signed_qty      numeric NOT NULL,
    channel         text NOT NULL,
    status          text NOT NULL,
    es_tardio       boolean NOT NULL DEFAULT false,
    procesada_gold  boolean NOT NULL DEFAULT false,
    bronze_id       bigint NOT NULL
);
CREATE INDEX IF NOT EXISTS ordenes_pendientes ON silver.ordenes (procesada_gold) WHERE NOT procesada_gold;

-- Filas que no pasaron la validacion, con su motivo
CREATE TABLE IF NOT EXISTS silver.rechazos (
    id            bigserial PRIMARY KEY,
    tabla         text NOT NULL,
    bronze_id     bigint NOT NULL,
    motivo        text NOT NULL,
    contenido     text,
    rechazado_en  timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tabla, bronze_id, motivo)
);
