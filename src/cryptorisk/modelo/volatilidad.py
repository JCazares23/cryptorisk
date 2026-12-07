"""Entrena, evalua y publica el pronostico de volatilidad de 24 horas.

Se comparan cuatro modelos con validacion walk-forward (TimeSeriesSplit, siempre se
entrena con el pasado y se prueba con el futuro):
    ingenua  -> la volatilidad de las ultimas 24 horas se repite
    ewma     -> promedio exponencial de RiskMetrics (lambda 0.94)
    ridge    -> regresion lineal con regularizacion sobre las variables HAR
    hist_gb  -> arboles de gradiente (HistGradientBoosting)
Se publica el que tenga menor error absoluto medio (MAE). Si ninguno le gana a la
ingenua, se publica la ingenua: asi P1 y P4 nunca dependen de un modelo peor que la referencia.
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from cryptorisk import db
from cryptorisk.modelo.variables import COLUMNAS_MODELO, HORIZONTE, construir_variables

PLIEGUES = 5


def nuevo_modelo(nombre):
    if nombre == "ridge":
        return make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    if nombre == "hist_gb":
        return HistGradientBoostingRegressor(
            max_iter=200, learning_rate=0.05, max_leaf_nodes=15,
            early_stopping=False, random_state=42,
        )
    raise ValueError(nombre)


def pronosticar(nombre, entrenamiento, prueba):
    """Regresa el pronostico de `prueba` con el modelo `nombre`."""
    if nombre == "ingenua":
        return prueba["rv_24h"].to_numpy()
    if nombre == "ewma":
        return prueba["ewma_24h"].to_numpy()
    modelo = nuevo_modelo(nombre)
    modelo.fit(entrenamiento[COLUMNAS_MODELO], entrenamiento["objetivo"])
    return modelo.predict(prueba[COLUMNAS_MODELO])


def validar(datos, modelos=("ingenua", "ewma", "ridge", "hist_gb")):
    """Walk-forward por horas. Regresa un DataFrame con el pronostico de cada modelo."""
    con_objetivo = datos.dropna(subset=["objetivo"])
    horas = np.sort(con_objetivo["ts_hora"].unique())
    # gap de 24 horas: el objetivo mira 24 horas adelante y no debe tocar la prueba
    divisor = TimeSeriesSplit(n_splits=PLIEGUES, gap=HORIZONTE)
    resultados = []
    for pliegue, (i_entrena, i_prueba) in enumerate(divisor.split(horas), start=1):
        entrena = con_objetivo[con_objetivo["ts_hora"].isin(horas[i_entrena])]
        prueba = con_objetivo[con_objetivo["ts_hora"].isin(horas[i_prueba])].copy()
        prueba["pliegue"] = pliegue
        for nombre in modelos:
            prueba[nombre] = pronosticar(nombre, entrena, prueba)
        resultados.append(prueba)
    return pd.concat(resultados, ignore_index=True)


def tabla_de_errores(validacion, modelos=("ingenua", "ewma", "ridge", "hist_gb")):
    """MAE y RMSE por modelo y por cripto (y TODAS), con la mejora contra la ingenua."""
    filas = []
    grupos = [("TODAS", validacion)] + list(validacion.groupby("symbol"))
    for symbol, grupo in grupos:
        mae_ingenua = np.mean(np.abs(grupo["ingenua"] - grupo["objetivo"]))
        for nombre in modelos:
            error = grupo[nombre] - grupo["objetivo"]
            mae = float(np.mean(np.abs(error)))
            filas.append({
                "modelo": nombre,
                "symbol": symbol,
                "mae": mae,
                "rmse": float(np.sqrt(np.mean(error**2))),
                "n": int(len(grupo)),
                "mejora_vs_ingenua_pct": float((mae_ingenua - mae) / mae_ingenua * 100),
            })
    return pd.DataFrame(filas)


def elegir_modelo(errores):
    total = errores[errores["symbol"] == "TODAS"].sort_values("mae")
    return total.iloc[0]["modelo"]


def leer_velas():
    return db.consulta_df(
        """
        SELECT a.symbol, t.ts_hora, t.tiempo_key, f.high, f.low, f.close,
               f.quote_volume, f.log_return
        FROM gold.fact_velas_hora f
        JOIN gold.dim_activo a USING (activo_key)
        JOIN gold.dim_tiempo t USING (tiempo_key)
        ORDER BY a.symbol, t.ts_hora
        """
    )


def correr_modelo(corrida):
    """Paso modelo_volatilidad: solo trabaja si hay una hora nueva desde la ultima vez."""
    with corrida.paso("modelo_volatilidad") as paso:
        velas = leer_velas()
        paso.leidas = len(velas)
        if velas.empty:
            paso.detalle["sin_datos"] = True
            return
        # la ultima hora que tienen todas las criptos
        ultima = velas.groupby("symbol")["tiempo_key"].max().min()
        with db.conectar() as conexion:
            if db.leer_checkpoint(conexion, "modelo_volatilidad") == str(ultima):
                paso.detalle["sin_horas_nuevas"] = True
                return

        datos = construir_variables(velas)
        validacion = validar(datos)
        errores = tabla_de_errores(validacion)
        elegido = elegir_modelo(errores)

        # modelo final: se entrena con todo lo que tiene objetivo y se pronostica la ultima hora
        con_objetivo = datos.dropna(subset=["objetivo"])
        ahora = datos[datos["tiempo_key"] == ultima]
        pronostico = pronosticar(elegido, con_objetivo, ahora)

        with db.conectar() as conexion:
            guardar_evaluacion(conexion, ultima, errores, elegido)
            for (_, fila), valor in zip(ahora.iterrows(), pronostico):
                resultado = conexion.execute(
                    """
                    INSERT INTO gold.fact_pronostico_volatilidad
                        (activo_key, tiempo_key, modelo, vol_pronosticada_24h, vol_ingenua_24h)
                    SELECT activo_key, %s, %s, %s, %s FROM gold.dim_activo WHERE symbol = %s
                    ON CONFLICT (activo_key, tiempo_key, modelo) DO UPDATE
                    SET vol_pronosticada_24h = EXCLUDED.vol_pronosticada_24h,
                        vol_ingenua_24h = EXCLUDED.vol_ingenua_24h
                    """,
                    (int(ultima), elegido, float(max(valor, 0.0)), float(fila["rv_24h"]), fila["symbol"]),
                )
                paso.escritas += resultado.rowcount
            paso.detalle["observados"] = llenar_observados(conexion, datos)
            db.guardar_checkpoint(conexion, "modelo_volatilidad", ultima)

        total = errores[errores["symbol"] == "TODAS"].set_index("modelo")
        paso.detalle["elegido"] = elegido
        paso.detalle["mae"] = {m: round(v, 5) for m, v in total["mae"].items()}
        paso.detalle["mejora_vs_ingenua_pct"] = round(total.loc[elegido, "mejora_vs_ingenua_pct"], 2)


def guardar_evaluacion(conexion, tiempo_key, errores, elegido):
    conexion.execute("DELETE FROM gold.evaluacion_modelo WHERE tiempo_key = %s", (int(tiempo_key),))
    for fila in errores.itertuples():
        conexion.execute(
            """
            INSERT INTO gold.evaluacion_modelo
                (tiempo_key, modelo, symbol, mae, rmse, n, mejora_vs_ingenua_pct, elegido)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (int(tiempo_key), fila.modelo, fila.symbol, fila.mae, fila.rmse, fila.n,
             fila.mejora_vs_ingenua_pct, fila.modelo == elegido),
        )


def llenar_observados(conexion, datos):
    """Cuando ya pasaron 24 horas, guarda la volatilidad real para medir el error."""
    reales = datos.dropna(subset=["objetivo"])[["symbol", "tiempo_key", "objetivo"]]
    pendientes = conexion.execute(
        """
        SELECT a.symbol, f.tiempo_key
        FROM gold.fact_pronostico_volatilidad f
        JOIN gold.dim_activo a USING (activo_key)
        WHERE f.vol_observada_24h IS NULL
        """
    ).fetchall()
    if not pendientes:
        return 0
    pendientes = pd.DataFrame(pendientes, columns=["symbol", "tiempo_key"])
    listos = pendientes.merge(reales, on=["symbol", "tiempo_key"])
    for fila in listos.itertuples():
        conexion.execute(
            """
            UPDATE gold.fact_pronostico_volatilidad f
            SET vol_observada_24h = %s,
                error_abs_modelo = abs(f.vol_pronosticada_24h - %s),
                error_abs_ingenua = abs(f.vol_ingenua_24h - %s)
            FROM gold.dim_activo a
            WHERE a.activo_key = f.activo_key AND a.symbol = %s AND f.tiempo_key = %s
            """,
            (fila.objetivo, fila.objetivo, fila.objetivo, fila.symbol, int(fila.tiempo_key)),
        )
    return len(listos)
