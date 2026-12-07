-- Bronze guarda los datos tal como llegan. Nunca se modifica, solo se agregan filas.

CREATE TABLE IF NOT EXISTS bronze.velas (
    id            bigserial PRIMARY KEY,
    symbol        text NOT NULL,
    open_time_ms  bigint NOT NULL,
    contenido     jsonb NOT NULL,
    cargado_en    timestamptz NOT NULL DEFAULT now(),
    run_id        uuid,
    UNIQUE (symbol, open_time_ms)
);

CREATE TABLE IF NOT EXISTS bronze.clientes (
    id              bigserial PRIMARY KEY,
    archivo_sha256  text NOT NULL,
    fila            integer NOT NULL,
    contenido       jsonb NOT NULL,
    cargado_en      timestamptz NOT NULL DEFAULT now(),
    run_id          uuid,
    UNIQUE (archivo_sha256, fila)
);

CREATE TABLE IF NOT EXISTS bronze.posiciones (
    id              bigserial PRIMARY KEY,
    archivo_sha256  text NOT NULL,
    fila            integer NOT NULL,
    contenido       jsonb NOT NULL,
    cargado_en      timestamptz NOT NULL DEFAULT now(),
    run_id          uuid,
    UNIQUE (archivo_sha256, fila)
);

-- La linea se guarda como texto: si el JSON viene roto se rechaza en silver, no aqui
CREATE TABLE IF NOT EXISTS bronze.ordenes (
    id          bigserial PRIMARY KEY,
    archivo     text NOT NULL,
    linea       integer NOT NULL,
    contenido   text NOT NULL,
    cargado_en  timestamptz NOT NULL DEFAULT now(),
    run_id      uuid,
    UNIQUE (archivo, linea)
);
