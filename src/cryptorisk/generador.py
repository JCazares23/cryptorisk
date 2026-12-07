"""Escribe archivos de ordenes sinteticas en landing/orders usando el simulador.

Ademas de los defectos que ya mete el simulador (duplicados, tardios y canal nulo)
se agregan algunas filas malas a proposito para que las pruebas tengan que atraparlas.
"""
import csv
import json
import os
import random
import time
from datetime import datetime, timedelta, timezone

from cryptorisk import config, db
from generators.orders import MEAN_SECONDS_BETWEEN_ORDERS, OrderSimulator, _format_time

TASA_CLIENTE_INEXISTENTE = 0.003
TASA_CANTIDAD_INVALIDA = 0.003
TASA_JSON_ROTO = 0.002
TASA_DUPLICADO = 0.01


def leer_clientes():
    with open(config.ARCHIVO_CLIENTES, newline="", encoding="utf-8") as archivo:
        return list(csv.DictReader(archivo))


def precios_actuales():
    """Ultimo cierre de cada cripto en la base; si no hay, los precios de muestra."""
    precios = {}
    try:
        with db.conectar() as conexion:
            filas = conexion.execute(
                """
                SELECT DISTINCT ON (symbol) symbol, close
                FROM silver.velas ORDER BY symbol, open_time DESC
                """
            ).fetchall()
        precios = {symbol: float(close) for symbol, close in filas}
    except Exception:
        pass
    if len(precios) < len(config.SYMBOLS):
        muestra = json.loads(
            (config.RAIZ / "samples" / "collection_report.json").read_text(encoding="utf-8")
        )
        for symbol, precio in muestra["reference_prices"].items():
            precios.setdefault(symbol, precio)
    return precios


def posiciones_iniciales():
    posiciones = {}
    with open(config.ARCHIVO_POSICIONES, newline="", encoding="utf-8") as archivo:
        for fila in csv.DictReader(archivo):
            posiciones[(fila["client_id"], fila["symbol"])] = float(fila["quantity"])
    return posiciones


def meter_defecto(rng, orden):
    """Regresa la linea de texto de la orden, a veces con un defecto a proposito."""
    sorteo = rng.random()
    if sorteo < TASA_CLIENTE_INEXISTENTE:
        orden["client_id"] = "C9999"
    elif sorteo < TASA_CLIENTE_INEXISTENTE + TASA_CANTIDAD_INVALIDA:
        orden["quantity"] = 0
    linea = json.dumps(orden)
    if rng.random() < TASA_JSON_ROTO:
        linea = linea[: len(linea) // 2]
    return linea


def generar_archivo(segundos=None, fin=None):
    """Genera las ordenes de los ultimos `segundos` y las deja en un archivo nuevo."""
    segundos = segundos or config.SEGUNDOS_ENTRE_ARCHIVOS
    fin = fin or datetime.now(timezone.utc)
    inicio = fin - timedelta(seconds=segundos)
    marca = fin.strftime("%Y%m%dT%H%M%S")

    rng = random.Random(f"{config.SEED}-{marca}")
    simulador = OrderSimulator(leer_clientes(), precios_actuales(), seed=rng.randint(0, 10**9))
    simulador.positions.update(posiciones_iniciales())

    lineas = []
    momento = inicio
    while True:
        momento += timedelta(seconds=rng.expovariate(1 / MEAN_SECONDS_BETWEEN_ORDERS))
        if momento > fin:
            break
        orden = simulador.next_order(momento)
        orden["emitido_en"] = _format_time(momento)
        linea = meter_defecto(rng, orden)
        lineas.append(linea)
        if rng.random() < TASA_DUPLICADO:
            lineas.append(linea)

    config.CARPETA_ORDENES.mkdir(parents=True, exist_ok=True)
    destino = config.CARPETA_ORDENES / f"orders_{marca}.jsonl"
    temporal = destino.with_suffix(".tmp")
    temporal.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    # se renombra al final para que la ingesta nunca lea un archivo a medias
    os.replace(temporal, destino)
    return destino, len(lineas)


def generar_continuo():
    """Modo servicio: un archivo nuevo cada SEGUNDOS_ENTRE_ARCHIVOS."""
    while True:
        destino, filas = generar_archivo()
        print(f"{destino.name}: {filas} ordenes", flush=True)
        time.sleep(config.SEGUNDOS_ENTRE_ARCHIVOS)
