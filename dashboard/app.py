"""Dashboard de riesgos para Laura. Solo lee las vistas de gold y el registro de corridas."""
import altair as alt
import streamlit as st

from cryptorisk import db

AZUL = "#2f6fce"
GRIS = "#9aa3ad"

st.set_page_config(page_title="CryptoRisk", layout="wide")

# nombre y formato de cada columna que aparece en las tablas
DINERO = "dollar"
COLUMNAS = {
    "symbol": st.column_config.TextColumn("Cripto"),
    "client_id": st.column_config.TextColumn("Cliente"),
    "segment": st.column_config.TextColumn("Segmento"),
    "risk_profile": st.column_config.TextColumn("Perfil"),
    "exposicion_usd": st.column_config.NumberColumn("Exposición (USD)", format=DINERO),
    "limite_usd": st.column_config.NumberColumn("Límite (USD)", format=DINERO),
    "uso_pct": st.column_config.NumberColumn("Uso del límite", format="%.1f %%"),
    "estado": st.column_config.TextColumn("Estado"),
    "mayor_activo": st.column_config.TextColumn("Mayor activo"),
    "clientes_con_posicion": st.column_config.NumberColumn("Clientes con posición"),
    "pct_del_total": st.column_config.NumberColumn("% del total", format="%.1f %%"),
    "pct_del_activo": st.column_config.NumberColumn("% del activo", format="%.1f %%"),
    "actualizado_utc": st.column_config.DatetimeColumn("Actualizado (UTC)", format="YYYY-MM-DD HH:mm"),
    "emitido_utc": st.column_config.DatetimeColumn("Emitido (UTC)", format="YYYY-MM-DD HH:mm"),
    "modelo": st.column_config.TextColumn("Modelo"),
    "vol_esperada_24h_pct": st.column_config.NumberColumn("Vol. esperada 24 h", format="%.2f %%"),
    "vol_ultimas_24h_pct": st.column_config.NumberColumn("Vol. últimas 24 h", format="%.2f %%"),
    "ranking": st.column_config.NumberColumn("Lugar"),
    "hora_utc": st.column_config.DatetimeColumn("Hora (UTC)", format="YYYY-MM-DD HH:mm"),
    "ordenes": st.column_config.NumberColumn("Órdenes"),
    "volumen_clientes_usd": st.column_config.NumberColumn("Volumen clientes (USD)", format=DINERO),
    "volumen_mercado_usd": st.column_config.NumberColumn("Volumen mercado (USD)", format=DINERO),
    "participacion_pb": st.column_config.NumberColumn("Participación (pb)", format="%.1f"),
    "mae": st.column_config.NumberColumn("MAE", format="%.5f"),
    "rmse": st.column_config.NumberColumn("RMSE", format="%.5f"),
    "n": st.column_config.NumberColumn("Pronósticos"),
    "mejora_vs_ingenua_pct": st.column_config.NumberColumn("Mejora vs ingenua", format="%.1f %%"),
    "elegido": st.column_config.CheckboxColumn("Publicado"),
    "paso": st.column_config.TextColumn("Paso"),
    "fin": st.column_config.DatetimeColumn("Terminó (UTC)", format="YYYY-MM-DD HH:mm:ss"),
    "inicio": st.column_config.DatetimeColumn("Inició (UTC)", format="YYYY-MM-DD HH:mm:ss"),
    "run_id": st.column_config.TextColumn("Corrida"),
    "tipo": st.column_config.TextColumn("Tipo"),
    "leidas": st.column_config.NumberColumn("Leídas"),
    "escritas": st.column_config.NumberColumn("Escritas"),
    "rechazadas": st.column_config.NumberColumn("Rechazadas"),
    "pasos_con_falla": st.column_config.NumberColumn("Pasos con falla"),
}

ICONO_ESTADO = {"REBASADO": "▲ REBASADO", "ALERTA": "△ ALERTA", "OK": "OK",
                "FALLO": "▲ FALLO", "REVERTIDO": "▲ REVERTIDO", "AVISO": "△ AVISO"}


@st.cache_data(ttl=60)
def leer(sql):
    df = db.consulta_df(sql)
    # las fechas se muestran en UTC; sin esto el navegador las pasa a hora local
    for columna in df.columns:
        if hasattr(df[columna], "dt") and getattr(df[columna].dt, "tz", None) is not None:
            df[columna] = df[columna].dt.tz_convert("UTC").dt.tz_localize(None)
    if "symbol" in df.columns:
        df["cripto"] = df["symbol"].str.replace("USDT", "", regex=False)
    return df


def leer_seguro(sql):
    try:
        return leer(sql)
    except Exception as error:
        st.warning(f"No se pudo leer la base de datos ({error}). Revisa que el flujo esté corriendo.")
        st.stop()


def tabla(df, ocultar=("cripto",)):
    columnas = [c for c in df.columns if c not in ocultar]
    st.dataframe(df[columnas], hide_index=True, width="stretch", column_config=COLUMNAS)


def barras(df, categoria, valor, titulo_valor, horizontal=False, color=None, formato=",.0f", orden="-"):
    """Barras ordenadas (de mayor a menor por defecto) con una sola escala."""
    eje_cat = alt.Y if horizontal else alt.X
    eje_val = alt.X if horizontal else alt.Y
    grafica = alt.Chart(df).mark_bar(cornerRadiusEnd=4, color=AZUL).encode(
        eje_cat(f"{categoria}:N", sort=orden + ("x" if horizontal else "y"), title=None,
                axis=alt.Axis(labelAngle=0, labelLimit=260)),
        eje_val(f"{valor}:Q", title=titulo_valor, axis=alt.Axis(format=formato)),
        tooltip=[alt.Tooltip(f"{categoria}:N", title="Grupo"),
                 alt.Tooltip(f"{valor}:Q", title=titulo_valor, format=formato)],
    )
    if color is not None:
        grafica = grafica.encode(color=color)
    alto = max(160, 34 * len(df)) if horizontal else 320
    st.altair_chart(grafica.properties(height=alto), width="stretch")


st.title("CryptoRisk")
st.markdown("Exposición de los clientes contra su límite, con precios reales de Binance.")
st.caption("Velas de 1 hora de Binance. Clientes y órdenes son sintéticos. Se supone 1 USDT = 1 USD. Horas en UTC.")

p3 = leer_seguro("SELECT * FROM gold.p3_clientes_limite")
p2 = leer_seguro("SELECT * FROM gold.p2_exposicion_por_activo ORDER BY exposicion_usd DESC")

rebasados = int((p3["estado"] == "REBASADO").sum())
en_alerta = int((p3["estado"] == "ALERTA").sum())
ultima = p2["actualizado_utc"].max() if not p2.empty else None

col1, col2, col3, col4 = st.columns(4)
col1.metric("Clientes rebasados", rebasados, help="Exposición igual o mayor a su límite.")
col2.metric("Clientes en alerta", en_alerta, help="Exposición entre 80 % y 99 % de su límite.")
col3.metric("Exposición total", f"${p2['exposicion_usd'].sum() / 1e6:,.1f} M",
            help="Suma en USD de las posiciones de todos los clientes a precio de la última vela.")
col4.metric("Última orden procesada (UTC)", ultima.strftime("%Y-%m-%d %H:%M") if ultima is not None else "sin datos")

tabs = st.tabs([
    "P1 Volatilidad", "P2 Exposición", "P3 Límites", "P4 Concentración",
    "P5 Volumen", "Modelo", "Salud del flujo",
])

with tabs[0]:
    st.subheader("¿Qué criptomonedas van a estar más volátiles en las próximas 24 horas?")
    p1 = leer_seguro("SELECT * FROM gold.p1_volatilidad_esperada ORDER BY ranking")
    if p1.empty:
        st.info("Todavía no hay pronóstico. Aparece después de la primera corrida completa del flujo.")
    else:
        st.caption(
            f"Pronóstico emitido {p1['emitido_utc'].iloc[0]:%Y-%m-%d %H:%M} UTC "
            f"con el modelo {p1['modelo'].iloc[0]}."
        )
        barras(p1, "cripto", "vol_esperada_24h_pct", "Volatilidad esperada 24 h (%)", formato=".2f")
        tabla(p1)

with tabs[1]:
    st.subheader("¿Cuánta exposición en dólares tienen hoy los clientes en cada criptomoneda?")
    barras(p2, "cripto", "exposicion_usd", "Exposición (USD)", formato="$,.0f")
    tabla(p2)

with tabs[2]:
    st.subheader("¿Qué clientes ya rebasaron su límite o están a punto de hacerlo?")
    st.caption("OK: menos de 80 % del límite. ALERTA: desde 80 %. REBASADO: desde 100 %.")
    estados = st.multiselect("Estado", ["REBASADO", "ALERTA", "OK"], default=["REBASADO", "ALERTA"])
    filtrado = p3[p3["estado"].isin(estados)].sort_values("uso_pct", ascending=False)
    filtrado = filtrado.assign(estado=filtrado["estado"].map(ICONO_ESTADO))
    if filtrado.empty:
        st.info("Ningún cliente con ese estado.")
    else:
        st.write(f"{len(filtrado)} clientes, ordenados por uso del límite.")
        tabla(filtrado)

with tabs[3]:
    st.subheader("¿Qué segmentos y perfiles concentran más exposición en las 2 criptos más volátiles?")
    p4 = leer_seguro("SELECT * FROM gold.p4_concentracion_segmento ORDER BY symbol, exposicion_usd DESC")
    st.caption("Las 2 criptos salen del pronóstico de P1. El modelo publicado nunca es peor que la referencia ingenua.")
    if p4.empty:
        st.info("Todavía no hay pronóstico para elegir las 2 criptos.")
    else:
        columnas = st.columns(p4["symbol"].nunique())
        for columna, (cripto, grupo) in zip(columnas, p4.groupby("cripto")):
            with columna:
                st.markdown(f"**{cripto}**")
                grupo = grupo.assign(grupo=grupo["segment"] + " / " + grupo["risk_profile"])
                barras(grupo, "grupo", "exposicion_usd", "Exposición (USD)", horizontal=True, formato="$,.0f")
        tabla(p4)

with tabs[4]:
    st.subheader("Cada hora, ¿cuánto operan los clientes comparado con el volumen del mercado?")
    p5 = leer_seguro("SELECT * FROM gold.p5_volumen_vs_mercado ORDER BY hora_utc DESC, symbol")
    if p5.empty:
        st.info("Todavía no hay órdenes. El generador deja un archivo nuevo cada 5 minutos.")
    else:
        cripto = st.selectbox("Criptomoneda", sorted(p5["cripto"].unique()))
        serie = p5[p5["cripto"] == cripto]
        linea = alt.Chart(serie).mark_line(color=AZUL, strokeWidth=2, point=alt.OverlayMarkDef(size=64, color=AZUL)).encode(
            alt.X("hora_utc:T", title="Hora (UTC)", axis=alt.Axis(format="%m-%d %H:%M")),
            alt.Y("participacion_pb:Q", title="Participación (puntos base)"),
            tooltip=[alt.Tooltip("hora_utc:T", title="Hora (UTC)", format="%Y-%m-%d %H:%M"),
                     alt.Tooltip("ordenes:Q", title="Órdenes"),
                     alt.Tooltip("participacion_pb:Q", title="Participación (pb)", format=",.1f")],
        )
        st.altair_chart(linea.properties(height=320), width="stretch")
        st.caption("100 puntos base = 1 % del volumen del mercado en esa hora.")
        tabla(p5)

with tabs[5]:
    st.subheader("Evaluación del modelo de volatilidad (validación walk-forward)")
    evaluacion = leer_seguro(
        """
        SELECT modelo, symbol, round(mae::numeric, 5) AS mae, round(rmse::numeric, 5) AS rmse, n,
               round(mejora_vs_ingenua_pct::numeric, 1) AS mejora_vs_ingenua_pct, elegido
        FROM gold.evaluacion_modelo
        WHERE tiempo_key = (SELECT max(tiempo_key) FROM gold.evaluacion_modelo)
        ORDER BY symbol, mae
        """
    )
    todas = evaluacion[evaluacion["symbol"] == "TODAS"]
    st.caption("Error absoluto medio, menor es mejor. Se publica el modelo con menor MAE (en azul).")
    color = alt.condition("datum.elegido", alt.value(AZUL), alt.value(GRIS))
    barras(todas, "modelo", "mae", "MAE", horizontal=True, color=color, formato=".5f", orden="")
    tabla(evaluacion)

with tabs[6]:
    st.subheader("Último estado de cada paso")
    salud = leer_seguro(
        """
        SELECT DISTINCT ON (paso) paso, estado, fin
        FROM ops.corridas ORDER BY paso, fin DESC
        """
    )
    fallas = salud[salud["estado"] != "OK"]
    if fallas.empty:
        st.success(f"Los {len(salud)} pasos terminaron bien en su última corrida.")
    else:
        st.error(f"{len(fallas)} pasos no terminaron bien en su última corrida.")
    tabla(salud.assign(estado=salud["estado"].map(lambda e: ICONO_ESTADO.get(e, e))))
    st.subheader("Últimas corridas")
    corridas = leer_seguro(
        """
        SELECT left(run_id::text, 8) AS run_id, tipo, min(inicio) AS inicio, max(fin) AS fin,
               sum(filas_leidas) AS leidas, sum(filas_escritas) AS escritas,
               sum(filas_rechazadas) FILTER (WHERE paso NOT LIKE 'prueba_%') AS rechazadas,
               count(*) FILTER (WHERE estado = 'FALLO') AS pasos_con_falla
        FROM ops.corridas GROUP BY run_id, tipo ORDER BY min(inicio) DESC LIMIT 20
        """
    )
    tabla(corridas)
