"""Registro de corridas: cada paso queda en ops.corridas y en logs/pipeline.log."""
import json
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

from cryptorisk import config, db


class Paso:
    """Contadores que llena cada paso mientras corre."""

    def __init__(self, nombre):
        self.nombre = nombre
        self.leidas = 0
        self.escritas = 0
        self.rechazadas = 0
        self.detalle = {}


class Corrida:
    def __init__(self, tipo="pipeline"):
        self.run_id = str(uuid.uuid4())
        self.tipo = tipo
        # conexion aparte en autocommit para que el registro se guarde aunque el paso falle
        self.conexion = db.conectar(autocommit=True)
        config.CARPETA_LOGS.mkdir(parents=True, exist_ok=True)

    def registrar(self, paso, inicio, fin, estado, error=None):
        fila = {
            "run_id": self.run_id,
            "tipo": self.tipo,
            "paso": paso.nombre,
            "inicio_utc": inicio.isoformat(timespec="seconds"),
            "fin_utc": fin.isoformat(timespec="seconds"),
            "duracion_s": round((fin - inicio).total_seconds(), 2),
            "estado": estado,
            "filas_leidas": paso.leidas,
            "filas_escritas": paso.escritas,
            "filas_rechazadas": paso.rechazadas,
            "detalle": paso.detalle,
            "error": error,
        }
        self.conexion.execute(
            """
            INSERT INTO ops.corridas (run_id, tipo, paso, inicio, fin, duracion_s, estado,
                filas_leidas, filas_escritas, filas_rechazadas, detalle, error)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                self.run_id, self.tipo, paso.nombre, inicio, fin, fila["duracion_s"], estado,
                paso.leidas, paso.escritas, paso.rechazadas,
                json.dumps(paso.detalle, default=str), error,
            ),
        )
        with open(config.CARPETA_LOGS / "pipeline.log", "a", encoding="utf-8") as archivo:
            archivo.write(json.dumps(fila, ensure_ascii=False, default=str) + "\n")
        print(
            f"{fila['inicio_utc']}  {paso.nombre:<32} {estado:<9} "
            f"leidas={paso.leidas:<7} escritas={paso.escritas:<7} rechazadas={paso.rechazadas}"
            + (f"  error={error}" if error else ""),
            flush=True,
        )

    @contextmanager
    def paso(self, nombre):
        """Mide un paso y lo registra como OK o FALLO."""
        paso = Paso(nombre)
        inicio = datetime.now(timezone.utc)
        try:
            yield paso
        except Exception as error:
            self.registrar(paso, inicio, datetime.now(timezone.utc), "FALLO", str(error)[:500])
            raise
        self.registrar(paso, inicio, datetime.now(timezone.utc), "OK")

    def cerrar(self):
        self.conexion.close()


def ahora():
    return datetime.now(timezone.utc)
