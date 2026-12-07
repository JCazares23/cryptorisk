"""Pruebas de calidad: cada archivo de sql/checks regresa las filas malas que encuentra.

Encabezado de cada archivo:
    -- prueba: nombre_corto
    -- capa: silver | gold
    -- revisa: tabla que se revisa (para contar filas leidas)
    -- severidad: error (detiene y revierte la corrida) | aviso (solo se registra)
"""
from cryptorisk import config
from cryptorisk.registro import Paso, ahora


def leer_cabecera(ruta):
    datos = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        if linea.startswith("-- ") and ":" in linea:
            clave, valor = linea[3:].split(":", 1)
            datos[clave.strip()] = valor.strip()
    return datos


def pruebas_de_capa(capa):
    pruebas = []
    for ruta in sorted((config.CARPETA_SQL / "checks").glob("*.sql")):
        cabecera = leer_cabecera(ruta)
        if cabecera.get("capa") == capa:
            pruebas.append((ruta, cabecera))
    return pruebas


def correr_prueba(conexion, ruta, cabecera):
    """Corre una prueba y regresa un Paso con las filas malas en `rechazadas`."""
    paso = Paso(f"prueba_{cabecera['prueba']}")
    paso.detalle["severidad"] = cabecera.get("severidad", "error")
    tabla = cabecera.get("revisa")
    if tabla:
        paso.leidas = conexion.execute(f"SELECT count(*) FROM {tabla}").fetchone()[0]
    with conexion.cursor() as cursor:
        cursor.execute(ruta.read_text(encoding="utf-8"))
        filas_malas = cursor.fetchall()
    paso.rechazadas = len(filas_malas)
    if filas_malas:
        paso.detalle["ejemplos"] = [str(fila) for fila in filas_malas[:5]]
    return paso


def correr_pruebas(conexion, capa):
    """Genera (paso, inicio) por cada prueba de la capa."""
    for ruta, cabecera in pruebas_de_capa(capa):
        inicio = ahora()
        yield correr_prueba(conexion, ruta, cabecera), inicio
