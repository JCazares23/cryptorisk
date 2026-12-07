"""Linea de comandos del proyecto.

    python -m cryptorisk.run init        crea esquemas y tablas
    python -m cryptorisk.run pipeline    una corrida completa (la primera carga un ano de velas)
    python -m cryptorisk.run generar     deja un archivo nuevo de ordenes en landing/orders
    python -m cryptorisk.run log         muestra el registro de las ultimas corridas
    python -m cryptorisk.run huella      filas y hash de cada tabla de gold
    python -m cryptorisk.run servicio    init + pipeline y despues cada 15 minutos
"""
import argparse
import sys

from cryptorisk import config, db, generador
from cryptorisk.pipeline import correr_pipeline, huella_gold


def comando_log(cuantas):
    corridas = db.consulta_df(
        """
        SELECT run_id FROM ops.corridas
        GROUP BY run_id ORDER BY min(inicio) DESC LIMIT %s
        """,
        (cuantas,),
    )
    for run_id in reversed(corridas["run_id"].tolist()):
        pasos = db.consulta_df(
            """
            SELECT to_char(inicio, 'YYYY-MM-DD HH24:MI:SS') AS inicio_utc, tipo, paso, estado,
                   filas_leidas AS leidas, filas_escritas AS escritas,
                   filas_rechazadas AS rechazadas, duracion_s
            FROM ops.corridas WHERE run_id = %s ORDER BY id
            """,
            (run_id,),
        )
        print(f"\nCorrida {run_id}")
        print(pasos.to_string(index=False))


def comando_huella():
    for tabla, datos in huella_gold().items():
        print(f"{tabla:<36} filas={datos['filas']:<9} hash={datos['hash']}")


def comando_servicio():
    from apscheduler.schedulers.blocking import BlockingScheduler

    db.aplicar_migraciones()
    correr_pipeline("programada")
    programador = BlockingScheduler(timezone="UTC")
    programador.add_job(
        correr_pipeline,
        "interval",
        minutes=config.MINUTOS_ENTRE_CORRIDAS,
        args=["programada"],
        max_instances=1,
        coalesce=True,
    )
    print(f"Siguiente corrida en {config.MINUTOS_ENTRE_CORRIDAS} minutos", flush=True)
    programador.start()


def main():
    parser = argparse.ArgumentParser(description="CryptoRisk")
    sub = parser.add_subparsers(dest="comando", required=True)
    sub.add_parser("init")
    sub.add_parser("pipeline")
    generar = sub.add_parser("generar")
    generar.add_argument("--segundos", type=int, default=None)
    generar.add_argument("--continuo", action="store_true")
    log = sub.add_parser("log")
    log.add_argument("--corridas", type=int, default=2)
    sub.add_parser("huella")
    sub.add_parser("servicio")
    args = parser.parse_args()

    if args.comando == "init":
        print("Migraciones:", ", ".join(db.aplicar_migraciones()))
    elif args.comando == "pipeline":
        db.aplicar_migraciones()
        sys.exit(correr_pipeline())
    elif args.comando == "generar":
        if args.continuo:
            generador.generar_continuo()
        destino, filas = generador.generar_archivo(args.segundos)
        print(f"{destino.name}: {filas} ordenes")
    elif args.comando == "log":
        comando_log(args.corridas)
    elif args.comando == "huella":
        comando_huella()
    elif args.comando == "servicio":
        comando_servicio()


if __name__ == "__main__":
    main()
