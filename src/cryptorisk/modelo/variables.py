"""Variables para pronosticar la volatilidad de las siguientes 24 horas.

Idea del modelo HAR (Corsi, 2009): la volatilidad que viene se parece a la de
distintos horizontes pasados (6 h, 24 h y una semana). Se agregan el rango alto-bajo
(Parkinson), el volumen relativo, la volatilidad de BTC como "mercado" y la hora del dia.
Todas las volatilidades estan escaladas a 24 horas para poder compararlas.
"""
import numpy as np
import pandas as pd

LAMBDA_EWMA = 0.94
HORIZONTE = 24

COLUMNAS_MODELO = [
    "rv_6h",
    "rv_24h",
    "rv_168h",
    "parkinson_24h",
    "volumen_relativo",
    "rv_24h_btc",
    "hora_sin",
    "hora_cos",
]


def volatilidad_realizada(retornos, ventana):
    """Raiz de la suma de retornos al cuadrado en la ventana, escalada a 24 horas."""
    suma = (retornos**2).rolling(ventana).sum()
    return np.sqrt(suma * HORIZONTE / ventana)


def variables_de_un_activo(df):
    """df: velas de una sola cripto ordenadas por hora (ts_hora, high, low, quote_volume, log_return)."""
    df = df.sort_values("ts_hora").copy()
    r = df["log_return"].fillna(0.0)

    df["rv_6h"] = volatilidad_realizada(r, 6)
    df["rv_24h"] = volatilidad_realizada(r, 24)
    df["rv_168h"] = volatilidad_realizada(r, 168)

    rango = np.log(df["high"] / df["low"]) ** 2
    df["parkinson_24h"] = np.sqrt(rango.rolling(24).sum() / (4 * np.log(2)))

    volumen_dia = df["quote_volume"].rolling(24).sum()
    volumen_semana = df["quote_volume"].rolling(168).sum() / 7
    df["volumen_relativo"] = np.log(volumen_dia / volumen_semana)

    # EWMA de RiskMetrics: varianza que da mas peso a lo reciente
    varianza = (r**2).ewm(alpha=1 - LAMBDA_EWMA, adjust=False).mean()
    df["ewma_24h"] = np.sqrt(varianza * HORIZONTE)

    # objetivo: la volatilidad realizada de las 24 horas siguientes (no se usa como variable)
    futuro = (r**2).rolling(HORIZONTE).sum().shift(-HORIZONTE)
    df["objetivo"] = np.sqrt(futuro)
    return df


def construir_variables(velas):
    """velas: columnas symbol, ts_hora, high, low, close, quote_volume, log_return."""
    velas = velas.copy()
    for columna in ["high", "low", "close", "quote_volume", "log_return"]:
        velas[columna] = velas[columna].astype(float)

    partes = [variables_de_un_activo(grupo) for _, grupo in velas.groupby("symbol")]
    datos = pd.concat(partes, ignore_index=True)

    btc = datos.loc[datos["symbol"] == "BTCUSDT", ["ts_hora", "rv_24h"]]
    datos = datos.merge(btc.rename(columns={"rv_24h": "rv_24h_btc"}), on="ts_hora", how="left")

    hora = pd.to_datetime(datos["ts_hora"], utc=True).dt.hour
    datos["hora_sin"] = np.sin(2 * np.pi * hora / 24)
    datos["hora_cos"] = np.cos(2 * np.pi * hora / 24)

    # se quitan las primeras 168 horas de cada cripto (no alcanza la ventana larga)
    datos = datos.dropna(subset=COLUMNAS_MODELO)
    return datos.sort_values(["ts_hora", "symbol"]).reset_index(drop=True)
