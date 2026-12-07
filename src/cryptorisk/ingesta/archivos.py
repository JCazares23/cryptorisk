"""Ingesta de los CSV de clientes y posiciones iniciales hacia bronze."""
import csv
import hashlib
import json

from cryptorisk import config, db

ARCHIVOS = {
    "clientes": config.ARCHIVO_CLIENTES,
    "posiciones": config.ARCHIVO_POSICIONES,
}


def sha256_archivo(ruta):
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def cargar_csv(corrida, tipo):
    """Carga el CSV solo si cambio desde la ultima vez (se compara su sha256)."""
    ruta = ARCHIVOS[tipo]
    with corrida.paso(f"bronze_{tipo}") as paso:
        huella = sha256_archivo(ruta)
        nombre_checkpoint = f"bronze_{tipo}_sha256"
        with db.conectar() as conexion:
            if db.leer_checkpoint(conexion, nombre_checkpoint) == huella:
                paso.detalle["sin_cambios"] = True
                return
            with open(ruta, newline="", encoding="utf-8") as archivo:
                filas = list(csv.DictReader(archivo))
            paso.leidas = len(filas)
            for numero, fila in enumerate(filas, start=1):
                resultado = conexion.execute(
                    f"""
                    INSERT INTO bronze.{tipo} (archivo_sha256, fila, contenido, run_id)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (archivo_sha256, fila) DO NOTHING
                    """,
                    (huella, numero, json.dumps(fila), corrida.run_id),
                )
                paso.escritas += resultado.rowcount
            db.guardar_checkpoint(conexion, nombre_checkpoint, huella)
            paso.detalle["sha256"] = huella[:12]
