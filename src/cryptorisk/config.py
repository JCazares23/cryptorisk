"""Lee la configuracion del archivo .env y de las variables de entorno."""
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def _cargar_env():
    archivo = RAIZ / ".env"
    if not archivo.exists():
        return
    for linea in archivo.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        nombre, valor = linea.split("=", 1)
        # las variables que ya vienen del entorno (docker compose) tienen prioridad
        os.environ.setdefault(nombre.strip(), valor.strip())


_cargar_env()

POSTGRES_USER = os.getenv("POSTGRES_USER", "cryptorisk")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "cryptorisk")
POSTGRES_DB = os.getenv("POSTGRES_DB", "cryptorisk")
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_PORT = int(os.getenv("POSTGRES_PORT", "5433"))

SEED = int(os.getenv("SEED", "42"))
SYMBOLS = os.getenv("SYMBOLS", "BTCUSDT,ETHUSDT,SOLUSDT,XRPUSDT,BNBUSDT").split(",")
DIAS_HISTORIA = int(os.getenv("DIAS_HISTORIA", "365"))
MINUTOS_ENTRE_CORRIDAS = int(os.getenv("MINUTOS_ENTRE_CORRIDAS", "15"))
SEGUNDOS_ENTRE_ARCHIVOS = int(os.getenv("SEGUNDOS_ENTRE_ARCHIVOS", "300"))

CARPETA_SQL = RAIZ / "sql"
CARPETA_DATOS = RAIZ / "data"
CARPETA_ORDENES = RAIZ / "landing" / "orders"
CARPETA_LOGS = RAIZ / "logs"
ARCHIVO_CLIENTES = CARPETA_DATOS / "clients.csv"
ARCHIVO_POSICIONES = CARPETA_DATOS / "positions_seed.csv"

URL_BINANCE = "https://data-api.binance.vision/api/v3/klines"


def url_postgres():
    return (
        f"postgresql://{POSTGRES_USER}:{POSTGRES_PASSWORD}"
        f"@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}"
    )
