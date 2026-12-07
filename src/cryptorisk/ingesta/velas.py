"""Ingesta de velas de 1 hora desde la API publica de Binance hacia bronze.velas."""
import json
import time
from datetime import datetime, timedelta, timezone

import requests

from cryptorisk import config, db

UNA_HORA_MS = 3_600_000
MAX_VELAS_POR_CONSULTA = 1000
ESPERAS_REINTENTO = [2, 4, 8]


def pedir_velas(symbol, desde_ms):
    """Pide hasta 1000 velas desde desde_ms. Reintenta 3 veces si la API falla."""
    parametros = {
        "symbol": symbol,
        "interval": "1h",
        "startTime": desde_ms,
        "limit": MAX_VELAS_POR_CONSULTA,
    }
    ultimo_error = None
    for intento in range(len(ESPERAS_REINTENTO) + 1):
        espera = ESPERAS_REINTENTO[min(intento, len(ESPERAS_REINTENTO) - 1)]
        try:
            respuesta = requests.get(config.URL_BINANCE, params=parametros, timeout=20)
            if respuesta.status_code in (429, 418):
                # limite de uso: Binance dice cuantos segundos esperar en Retry-After
                espera = int(respuesta.headers.get("Retry-After", "10"))
                ultimo_error = f"limite de la API ({respuesta.status_code})"
            else:
                respuesta.raise_for_status()
                return respuesta.json()
        except requests.RequestException as error:
            ultimo_error = error
        if intento < len(ESPERAS_REINTENTO):
            time.sleep(espera)
    raise RuntimeError(f"Binance no respondio para {symbol}: {ultimo_error}")


def inicio_por_defecto_ms():
    inicio = datetime.now(timezone.utc) - timedelta(days=config.DIAS_HISTORIA)
    inicio = inicio.replace(minute=0, second=0, microsecond=0)
    return int(inicio.timestamp() * 1000)


def cargar_symbol(conexion, symbol, run_id, paso):
    """Carga las velas cerradas nuevas de un simbolo. Regresa cuantas se guardaron."""
    nombre_checkpoint = f"bronze_velas_{symbol}"
    ultimo = db.leer_checkpoint(conexion, nombre_checkpoint)
    desde_ms = int(ultimo) + UNA_HORA_MS if ultimo else inicio_por_defecto_ms()
    ahora_ms = int(time.time() * 1000)
    guardadas = 0

    while desde_ms < ahora_ms:
        velas = pedir_velas(symbol, desde_ms)
        if not velas:
            break
        # la vela en curso todavia no cierra, se ignora (close_time es el campo 6)
        cerradas = [v for v in velas if v[6] < ahora_ms]
        paso.leidas += len(velas)
        with conexion.cursor() as cursor:
            cursor.executemany(
                """
                INSERT INTO bronze.velas (symbol, open_time_ms, contenido, run_id)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (symbol, open_time_ms) DO NOTHING
                """,
                [(symbol, vela[0], json.dumps(vela), run_id) for vela in cerradas],
            )
            guardadas += max(cursor.rowcount, 0)
        if cerradas:
            db.guardar_checkpoint(conexion, nombre_checkpoint, cerradas[-1][0])
        if len(velas) < MAX_VELAS_POR_CONSULTA:
            break
        desde_ms = velas[-1][0] + UNA_HORA_MS
    return guardadas


def cargar_velas(corrida):
    """Paso bronze_velas: un simbolo por transaccion para no perder lo ya descargado."""
    with corrida.paso("bronze_velas") as paso:
        errores = {}
        for symbol in config.SYMBOLS:
            try:
                with db.conectar() as conexion:
                    nuevas = cargar_symbol(conexion, symbol, corrida.run_id, paso)
                paso.escritas += nuevas
                paso.detalle[symbol] = nuevas
            except Exception as error:
                errores[symbol] = str(error)
        if errores:
            paso.detalle["errores"] = errores
            raise RuntimeError(f"fallaron {len(errores)} simbolos: {', '.join(errores)}")
