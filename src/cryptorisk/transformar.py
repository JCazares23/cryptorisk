"""Ejecuta los archivos SQL de silver y gold en el orden de sus dependencias.

Cada archivo empieza con dos comentarios:
    -- tabla: gold.fact_ordenes
    -- depende: silver.ordenes, gold.dim_cliente
Con eso se arma un grafo y se ordena con TopologicalSorter. Todo corre en una sola
transaccion junto con las pruebas de calidad: si algo falla, no se guarda nada.
"""
from graphlib import TopologicalSorter

from cryptorisk import config, db, pruebas_calidad
from cryptorisk.registro import Paso, ahora


def leer_cabecera(ruta):
    """Regresa (tabla, [dependencias]) leyendo los comentarios del archivo."""
    tabla = None
    dependencias = []
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        if linea.startswith("-- tabla:"):
            tabla = linea.split(":", 1)[1].strip()
        elif linea.startswith("-- depende:"):
            texto = linea.split(":", 1)[1]
            dependencias = [d.strip() for d in texto.split(",") if d.strip()]
    if tabla is None:
        raise ValueError(f"{ruta.name} no tiene el comentario '-- tabla:'")
    return tabla, dependencias


def ordenar_archivos(rutas):
    """Ordena los archivos para que cada tabla corra despues de las que usa."""
    por_tabla = {}
    grafo = {}
    for ruta in rutas:
        tabla, dependencias = leer_cabecera(ruta)
        por_tabla[tabla] = ruta
        grafo[tabla] = dependencias
    # las dependencias que no salen de un archivo (bronze, ops) ya existen
    for tabla in grafo:
        grafo[tabla] = [d for d in grafo[tabla] if d in por_tabla]
    orden = TopologicalSorter(grafo).static_order()
    return [por_tabla[tabla] for tabla in orden]


def archivos_de_capa(capa):
    rutas = list((config.CARPETA_SQL / capa).glob("*.sql"))
    return ordenar_archivos(rutas)


def correr_archivo(conexion, ruta):
    """Corre un archivo y regresa un Paso con sus filas leidas, escritas y rechazadas."""
    tabla, _ = leer_cabecera(ruta)
    paso = Paso(tabla)
    resultado = db.ejecutar_archivo(conexion, ruta)
    if resultado:
        paso.leidas, paso.escritas, paso.rechazadas = (int(x) for x in resultado[0])
    return paso


def correr_transformaciones(corrida):
    """Silver, pruebas de silver, gold y pruebas de gold en una sola transaccion."""
    terminados = []
    paso_actual = None
    inicio = ahora()
    try:
        with db.conectar() as conexion:
            for capa in ("silver", "gold"):
                for ruta in archivos_de_capa(capa):
                    paso_actual = Paso(leer_cabecera(ruta)[0])
                    inicio_paso = ahora()
                    paso = correr_archivo(conexion, ruta)
                    terminados.append((paso, inicio_paso, ahora()))
                for paso, inicio_paso in pruebas_calidad.correr_pruebas(conexion, capa):
                    terminados.append((paso, inicio_paso, ahora()))
                    if paso.detalle.get("severidad") == "error" and paso.rechazadas > 0:
                        paso_actual = paso
                        raise RuntimeError(
                            f"la prueba {paso.nombre} encontro {paso.rechazadas} filas malas"
                        )
                paso_actual = None
    except Exception as error:
        # se registra todo lo que corrio como REVERTIDO porque la transaccion no se guardo
        for paso, inicio_paso, fin_paso in terminados:
            if paso is not paso_actual:
                corrida.registrar(paso, inicio_paso, fin_paso, "REVERTIDO")
        if paso_actual is not None:
            corrida.registrar(paso_actual, inicio, ahora(), "FALLO", str(error)[:500])
        raise
    for paso, inicio_paso, fin_paso in terminados:
        estado = "OK"
        if paso.nombre.startswith("prueba_") and paso.rechazadas > 0:
            estado = "AVISO"
        corrida.registrar(paso, inicio_paso, fin_paso, estado)
