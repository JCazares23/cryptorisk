import json
import random
from datetime import datetime, timedelta, timezone

from cryptorisk import generador
from generators.orders import OrderSimulator


def test_las_ordenes_ejecutadas_nunca_traen_defectos():
    rng = random.Random(0)
    orden = {"order_id": "x", "status": "FILLED", "client_id": "C0001", "quantity": 1.5}
    for _ in range(500):
        linea = generador.meter_defecto(rng, dict(orden))
        assert json.loads(linea) == orden


def test_nadie_vende_mas_de_lo_que_tiene():
    clientes = [{"client_id": f"C{i:04d}", "segment": "RETAIL", "risk_profile": "AGRESIVO",
                 "exposure_limit_usd": 5000} for i in range(1, 21)]
    precios = {"BTCUSDT": 60000, "ETHUSDT": 2000, "SOLUSDT": 80, "XRPUSDT": 1, "BNBUSDT": 600}
    simulador = OrderSimulator(clientes, precios, seed=7)
    momento = datetime(2026, 12, 1, tzinfo=timezone.utc)
    for _ in range(5000):
        momento += timedelta(seconds=1)
        simulador.next_order(momento)
        # tolerancia por el redondeo de float; la cantidad minima publicada es 1e-8
        assert min(simulador.positions.values(), default=0) > -1e-9


def test_el_archivo_se_escribe_completo(tmp_path, monkeypatch):
    monkeypatch.setattr(generador.config, "CARPETA_ORDENES", tmp_path / "orders")
    monkeypatch.setattr(generador, "ARCHIVO_ESTADO", tmp_path / "estado.json")
    monkeypatch.setattr(generador, "precios_actuales", lambda: {
        "BTCUSDT": 60000, "ETHUSDT": 2000, "SOLUSDT": 80, "XRPUSDT": 1, "BNBUSDT": 600})
    destino, filas = generador.generar_archivo(60, datetime(2026, 12, 1, tzinfo=timezone.utc))
    assert destino.exists() and filas > 0
    assert not list((tmp_path / "orders").glob("*.tmp"))
    assert (tmp_path / "estado.json").exists()
