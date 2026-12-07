"""Cada prueba de calidad debe encontrar la fila mala que se mete a proposito.

Todo pasa dentro de una transaccion que se revierte, asi que la base no cambia.
"""
import pytest

from cryptorisk import config
from cryptorisk.pruebas_calidad import correr_prueba, leer_cabecera


def correr(conexion, nombre):
    ruta = next((config.CARPETA_SQL / "checks").glob(f"*_{nombre}.sql"))
    return correr_prueba(conexion, ruta, leer_cabecera(ruta))


def meter_orden(conexion, **cambios):
    orden = {
        "order_id": "00000000-0000-4000-8000-000000000001",
        "event_time": "2026-12-01 10:00+00", "client_id": "C0001", "symbol": "BTCUSDT",
        "side": "BUY", "order_type": "MARKET", "quantity": 1, "price": 100,
        "notional_usd": 100, "signed_qty": 1, "channel": "WEB", "status": "FILLED",
        "bronze_id": 0,
    }
    orden.update(cambios)
    columnas = ", ".join(orden)
    marcas = ", ".join(["%s"] * len(orden))
    conexion.execute(f"INSERT INTO silver.ordenes ({columnas}) VALUES ({marcas})", list(orden.values()))


def test_hay_al_menos_cinco_pruebas():
    assert len(list((config.CARPETA_SQL / "checks").glob("*.sql"))) >= 5


def test_cantidad_negativa(conexion):
    meter_orden(conexion, quantity=-1, notional_usd=-100)
    assert correr(conexion, "ordenes_valores_positivos").rechazadas >= 1


def test_cliente_inexistente(conexion):
    meter_orden(conexion, client_id="C9999")
    assert correr(conexion, "ordenes_cliente_existe").rechazadas >= 1


def test_orden_del_futuro(conexion):
    meter_orden(conexion, event_time="2099-01-01 00:00+00")
    assert correr(conexion, "ordenes_fecha_futura").rechazadas >= 1


def test_vela_imposible(conexion):
    conexion.execute(
        """
        INSERT INTO silver.velas (symbol, open_time, open, high, low, close, volume,
                                  quote_volume, num_trades, bronze_id)
        VALUES ('PRUEBA', '2000-01-01 00:00+00', 10, 5, 8, 9, 1, 1, 1, 0)
        """
    )
    assert correr(conexion, "velas_ohlc_consistente").rechazadas >= 1


def test_limite_en_cero(conexion):
    conexion.execute(
        """
        INSERT INTO silver.clientes VALUES
            ('C9998', 'RETAIL', 'MX', 'MODERADO', 0, '2024-01-01', 'prueba')
        """
    )
    assert correr(conexion, "clientes_limite_valido").rechazadas >= 1


def test_versiones_encimadas(con_datos):
    con_datos.execute(
        """
        INSERT INTO gold.dim_cliente (client_id, segment, country, risk_profile, exposure_limit_usd,
                                      signup_date, valido_desde, valido_hasta, es_actual, hash_atributos)
        VALUES ('C0001', 'RETAIL', 'MX', 'MODERADO', 1, '2024-01-01', '-infinity', 'infinity', false, 'x')
        """
    )
    assert correr(con_datos, "dim_cliente_una_version_actual").rechazadas >= 1


def test_signo_de_venta_equivocado(con_datos):
    con_datos.execute(
        """
        INSERT INTO gold.fact_ordenes
        SELECT '00000000-0000-4000-8000-000000000002', 2026120110,
               (SELECT min(cliente_key) FROM gold.dim_cliente),
               (SELECT min(activo_key) FROM gold.dim_activo),
               (SELECT min(canal_key) FROM gold.dim_canal),
               'SELL', 'MARKET', 'FILLED', 1, 100, 100, 1, '2026-12-01 10:00+00', false
        """
    )
    assert correr(con_datos, "ordenes_signo_correcto").rechazadas >= 1


@pytest.mark.parametrize("prueba", ["exposicion_calculo", "exposicion_sin_cortos"])
def test_exposicion_mal_calculada_o_negativa(con_datos, prueba):
    con_datos.execute(
        """
        INSERT INTO gold.fact_exposicion_hora
        SELECT (SELECT max(cliente_key) FROM gold.dim_cliente), (SELECT max(activo_key) FROM gold.dim_activo),
               2025110100, -2, 10, 999, 999, 0
        ON CONFLICT DO NOTHING
        """
    )
    assert correr(con_datos, prueba).rechazadas >= 1
