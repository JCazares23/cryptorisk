import numpy as np
import pandas as pd

from cryptorisk.modelo.variables import construir_variables


def velas_de_prueba(horas=400):
    rng = np.random.default_rng(1)
    ts = pd.date_range("2026-01-01", periods=horas, freq="h", tz="UTC")
    filas = []
    for symbol in ["BTCUSDT", "ETHUSDT"]:
        retornos = rng.normal(0, 0.01, horas)
        cierre = 100 * np.exp(np.cumsum(retornos))
        filas.append(pd.DataFrame({
            "symbol": symbol, "ts_hora": ts, "close": cierre,
            "high": cierre * 1.005, "low": cierre * 0.995,
            "quote_volume": 1000.0, "log_return": retornos,
        }))
    return pd.concat(filas, ignore_index=True)


def test_rv_24h_es_la_raiz_de_la_suma_de_cuadrados():
    velas = velas_de_prueba()
    datos = construir_variables(velas)
    fila = datos[datos["symbol"] == "BTCUSDT"].iloc[0]
    btc = velas[velas["symbol"] == "BTCUSDT"].set_index("ts_hora")
    ultimas = btc.loc[:fila["ts_hora"], "log_return"].tail(24)
    assert np.isclose(fila["rv_24h"], np.sqrt((ultimas**2).sum()))


def test_el_objetivo_solo_usa_horas_futuras():
    velas = velas_de_prueba()
    datos = construir_variables(velas)
    fila = datos[datos["symbol"] == "BTCUSDT"].iloc[10]
    btc = velas[velas["symbol"] == "BTCUSDT"].set_index("ts_hora")
    siguientes = btc.loc[fila["ts_hora"]:, "log_return"].iloc[1:25]
    assert np.isclose(fila["objetivo"], np.sqrt((siguientes**2).sum()))


def test_las_ultimas_24_horas_no_tienen_objetivo():
    datos = construir_variables(velas_de_prueba())
    ultimas = datos[datos["symbol"] == "BTCUSDT"].tail(24)
    assert ultimas["objetivo"].isna().all()
