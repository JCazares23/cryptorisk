"""Conexion a Postgres, ejecucion de archivos .sql y checkpoints."""
from decimal import Decimal

import pandas as pd
import psycopg

from cryptorisk import config

# numero fijo para el candado de Postgres que evita dos corridas al mismo tiempo
ID_CANDADO = 20261206


def conectar(autocommit=False):
    # todas las horas del proyecto son UTC
    return psycopg.connect(
        config.url_postgres(), autocommit=autocommit, connect_timeout=10,
        options="-c TimeZone=UTC",
    )


def ejecutar_archivo(conexion, ruta):
    """Ejecuta un archivo .sql y regresa el resultado de su ultima consulta (si tiene)."""
    texto = ruta.read_text(encoding="utf-8")
    with conexion.cursor() as cursor:
        cursor.execute(texto)
        ultimo = None
        while True:
            if cursor.description is not None:
                ultimo = cursor.fetchall()
            if not cursor.nextset():
                break
    return ultimo


def consulta_df(sql, parametros=None):
    """Corre una consulta y regresa un DataFrame (lo usan el dashboard y el modelo)."""
    with conectar() as conexion, conexion.cursor() as cursor:
        cursor.execute(sql, parametros)
        columnas = [c.name for c in cursor.description]
        df = pd.DataFrame(cursor.fetchall(), columns=columnas)
    # los numeric de Postgres llegan como Decimal; las graficas necesitan float
    for columna in df.columns:
        if df[columna].map(lambda x: isinstance(x, Decimal)).any():
            df[columna] = df[columna].astype(float)
    return df


def leer_checkpoint(conexion, nombre):
    fila = conexion.execute(
        "SELECT valor FROM ops.checkpoints WHERE nombre = %s", (nombre,)
    ).fetchone()
    return fila[0] if fila else None


def guardar_checkpoint(conexion, nombre, valor):
    conexion.execute(
        """
        INSERT INTO ops.checkpoints (nombre, valor, actualizado_en)
        VALUES (%s, %s, now())
        ON CONFLICT (nombre) DO UPDATE
        SET valor = EXCLUDED.valor, actualizado_en = now()
        """,
        (nombre, str(valor)),
    )


def tomar_candado(conexion):
    """Regresa True si nadie mas esta corriendo el flujo."""
    return conexion.execute("SELECT pg_try_advisory_lock(%s)", (ID_CANDADO,)).fetchone()[0]


def soltar_candado(conexion):
    conexion.execute("SELECT pg_advisory_unlock(%s)", (ID_CANDADO,))


def aplicar_migraciones():
    """Crea esquemas y tablas. Se puede correr varias veces (todo usa IF NOT EXISTS)."""
    archivos = sorted((config.CARPETA_SQL / "migraciones").glob("*.sql"))
    with conectar() as conexion:
        for archivo in archivos:
            ejecutar_archivo(conexion, archivo)
    return [a.name for a in archivos]
