import pytest

from cryptorisk import db


@pytest.fixture
def conexion():
    """Conexion en una transaccion que siempre se revierte. Si no hay base, se salta la prueba."""
    try:
        conexion = db.conectar()
    except Exception:
        pytest.skip("Postgres no esta disponible")
    try:
        yield conexion
    finally:
        conexion.rollback()
        conexion.close()


@pytest.fixture
def con_datos(conexion):
    """Igual que conexion, pero se salta si todavia no se corrio el flujo."""
    try:
        hay = conexion.execute("SELECT count(*) FROM gold.dim_cliente").fetchone()[0]
    except Exception:
        pytest.skip("No existen las tablas, correr primero: python -m cryptorisk.run pipeline")
    if hay == 0:
        pytest.skip("No hay datos, correr primero: python -m cryptorisk.run pipeline")
    return conexion
