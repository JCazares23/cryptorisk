-- Punto de control de cada carga incremental (ultimo id, ultima vela, hash del archivo, etc.)
CREATE TABLE IF NOT EXISTS ops.checkpoints (
    nombre          text PRIMARY KEY,
    valor           text,
    actualizado_en  timestamptz NOT NULL DEFAULT now()
);

-- Archivos de ordenes ya cargados: la ingesta solo lee los que no estan aqui
CREATE TABLE IF NOT EXISTS ops.archivos_cargados (
    archivo     text PRIMARY KEY,
    filas       integer NOT NULL,
    cargado_en  timestamptz NOT NULL DEFAULT now(),
    run_id      uuid
);

-- Registro de corridas: un renglon por paso
CREATE TABLE IF NOT EXISTS ops.corridas (
    id                bigserial PRIMARY KEY,
    run_id            uuid NOT NULL,
    tipo              text NOT NULL,
    paso              text NOT NULL,
    inicio            timestamptz NOT NULL,
    fin               timestamptz NOT NULL,
    duracion_s        numeric(10, 2),
    estado            text NOT NULL,
    filas_leidas      integer NOT NULL DEFAULT 0,
    filas_escritas    integer NOT NULL DEFAULT 0,
    filas_rechazadas  integer NOT NULL DEFAULT 0,
    detalle           jsonb,
    error             text
);
CREATE INDEX IF NOT EXISTS corridas_run_id ON ops.corridas (run_id);
