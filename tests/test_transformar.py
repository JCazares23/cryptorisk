from cryptorisk import transformar


def nombres(rutas):
    return [transformar.leer_cabecera(r)[0] for r in rutas]


def test_silver_respeta_dependencias():
    orden = nombres(transformar.archivos_de_capa("silver"))
    assert orden.index("silver.clientes") < orden.index("silver.ordenes")
    assert orden.index("silver.velas") < orden.index("silver.ordenes")
    assert orden.index("silver.clientes") < orden.index("silver.posiciones")


def test_gold_respeta_dependencias():
    orden = nombres(transformar.archivos_de_capa("gold"))
    for dimension in ["gold.dim_cliente", "gold.dim_activo", "gold.dim_canal", "gold.dim_tiempo"]:
        assert orden.index(dimension) < orden.index("gold.fact_ordenes")
    assert orden.index("gold.fact_ordenes") < orden.index("gold.fact_exposicion_hora")
    assert orden.index("gold.fact_velas_hora") < orden.index("gold.fact_exposicion_hora")
    assert orden.index("gold.exposicion_actual") < orden.index("gold.p3_clientes_limite")
    assert orden.index("gold.p1_volatilidad_esperada") < orden.index("gold.p4_concentracion_segmento")


def test_un_archivo_por_tabla():
    for capa in ("silver", "gold"):
        tablas = nombres(transformar.archivos_de_capa(capa))
        assert len(tablas) == len(set(tablas))
