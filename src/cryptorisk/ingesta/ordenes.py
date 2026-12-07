"""Ingesta de los archivos de ordenes (landing/orders/*.jsonl) hacia bronze.ordenes."""
from cryptorisk import config, db


def archivos_pendientes(conexion):
    """Archivos .jsonl que todavia no estan en ops.archivos_cargados."""
    cargados = {
        fila[0] for fila in conexion.execute("SELECT archivo FROM ops.archivos_cargados")
    }
    todos = sorted(config.CARPETA_ORDENES.glob("*.jsonl"))
    return [ruta for ruta in todos if ruta.name not in cargados]


def cargar_ordenes(corrida):
    """Paso bronze_ordenes: cada archivo se carga completo o no se carga."""
    with corrida.paso("bronze_ordenes") as paso:
        with db.conectar() as conexion:
            pendientes = archivos_pendientes(conexion)
        paso.detalle["archivos"] = [ruta.name for ruta in pendientes]
        for ruta in pendientes:
            lineas = ruta.read_text(encoding="utf-8").splitlines()
            filas = [
                (ruta.name, numero, linea, corrida.run_id)
                for numero, linea in enumerate(lineas, start=1)
                if linea.strip()
            ]
            with db.conectar() as conexion:
                with conexion.cursor() as cursor:
                    cursor.executemany(
                        """
                        INSERT INTO bronze.ordenes (archivo, linea, contenido, run_id)
                        VALUES (%s, %s, %s, %s)
                        ON CONFLICT (archivo, linea) DO NOTHING
                        """,
                        filas,
                    )
                    paso.escritas += max(cursor.rowcount, 0)
                conexion.execute(
                    "INSERT INTO ops.archivos_cargados (archivo, filas, run_id) VALUES (%s, %s, %s)",
                    (ruta.name, len(filas), corrida.run_id),
                )
                paso.leidas += len(filas)
