"""Orden completo de una corrida y que hacer cuando un paso falla.

Reglas de fallo:
- Si falla la ingesta de una fuente, se registra y se sigue con las demas: lo que ya
  estaba en bronze sigue sirviendo y la siguiente corrida retoma desde su checkpoint.
- Si falla una transformacion o una prueba con severidad error, se revierte TODO silver y
  gold de esa corrida (una sola transaccion) y no se corre el modelo: es mejor mostrar
  datos de hace 15 minutos que datos a medias.
- Si falla el modelo, el dashboard sigue mostrando el ultimo pronostico con su hora.
- Si otra corrida esta en curso (candado de Postgres), esta se sale sin tocar nada.
"""
from cryptorisk import db
from cryptorisk.ingesta import archivos, ordenes, velas
from cryptorisk.modelo import volatilidad
from cryptorisk.registro import Corrida
from cryptorisk.transformar import correr_transformaciones

TABLAS_GOLD = [
    "gold.dim_tiempo",
    "gold.dim_activo",
    "gold.dim_canal",
    "gold.dim_cliente",
    "gold.fact_velas_hora",
    "gold.fact_ordenes",
    "gold.fact_exposicion_hora",
    "gold.fact_pronostico_volatilidad",
    "gold.evaluacion_modelo",
]


def huella_gold():
    """Filas y una suma de hashes por tabla de gold: si no cambia nada, la huella es igual."""
    huella = {}
    with db.conectar() as conexion:
        for tabla in TABLAS_GOLD:
            filas, suma = conexion.execute(
                f"SELECT count(*), COALESCE(sum(hashtextextended(t::text, 0)), 0) FROM {tabla} t"
            ).fetchone()
            huella[tabla] = {"filas": filas, "hash": format(int(suma) % 16**12, "012x")}
    return huella


def correr_pipeline(tipo="manual"):
    """Una corrida completa. Regresa 0 si todo salio bien, 1 si algo fallo y 2 si estaba ocupado."""
    candado = db.conectar(autocommit=True)
    if not db.tomar_candado(candado):
        print("Ya hay otra corrida en curso, esta se omite.")
        candado.close()
        return 2

    corrida = Corrida(tipo)
    print(f"Corrida {corrida.run_id}")
    fallas = []
    try:
        for nombre, paso in [
            ("bronze_velas", lambda: velas.cargar_velas(corrida)),
            ("bronze_clientes", lambda: archivos.cargar_csv(corrida, "clientes")),
            ("bronze_posiciones", lambda: archivos.cargar_csv(corrida, "posiciones")),
            ("bronze_ordenes", lambda: ordenes.cargar_ordenes(corrida)),
        ]:
            try:
                paso()
            except Exception:
                fallas.append(nombre)

        try:
            correr_transformaciones(corrida)
        except Exception:
            fallas.append("transformaciones")
            return 1

        try:
            volatilidad.correr_modelo(corrida)
        except Exception:
            fallas.append("modelo_volatilidad")

        with corrida.paso("huella_gold") as paso:
            paso.detalle = huella_gold()
            paso.leidas = sum(t["filas"] for t in paso.detalle.values())
        return 1 if fallas else 0
    finally:
        if fallas:
            print(f"Pasos con falla: {', '.join(fallas)}")
        corrida.cerrar()
        db.soltar_candado(candado)
        candado.close()
