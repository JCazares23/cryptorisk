"""Dashboard de riesgos para Laura. Solo lee las vistas de gold y el registro de corridas."""
import streamlit as st

from cryptorisk import db

AZUL = "#2a78d6"

st.set_page_config(page_title="CryptoRisk", layout="wide")


@st.cache_data(ttl=60)
def leer(sql):
    return db.consulta_df(sql)


def leer_seguro(sql):
    try:
        return leer(sql)
    except Exception as error:
        st.warning(f"No se pudo leer la base de datos ({error}). Revisa que el flujo este corriendo.")
        st.stop()


st.title("CryptoRisk: exposicion de clientes en criptomonedas")
st.caption(
    "Precios reales de Binance (velas de 1 hora). Clientes y ordenes son sinteticos. "
    "Se supone 1 USDT = 1 USD. Todas las horas en UTC."
)

p3 = leer_seguro("SELECT * FROM gold.p3_clientes_limite")
p2 = leer_seguro("SELECT * FROM gold.p2_exposicion_por_activo ORDER BY exposicion_usd DESC")
salud = leer_seguro(
    """
    SELECT DISTINCT ON (paso) paso, estado, fin
    FROM ops.corridas ORDER BY paso, fin DESC
    """
)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Exposicion total (USD)", f"{p2['exposicion_usd'].sum():,.0f}")
col2.metric("Clientes REBASADOS", int((p3["estado"] == "REBASADO").sum()))
col3.metric("Clientes en ALERTA", int((p3["estado"] == "ALERTA").sum()))
ultima = p2["actualizado_utc"].max() if not p2.empty else None
col4.metric("Ultima orden procesada", ultima.strftime("%Y-%m-%d %H:%M") if ultima is not None else "sin datos")

tabs = st.tabs([
    "P1 Volatilidad", "P2 Exposicion", "P3 Limites", "P4 Concentracion",
    "P5 Volumen", "Modelo", "Salud del flujo",
])

with tabs[0]:
    st.subheader("Que criptomonedas van a estar mas volatiles en las proximas 24 horas?")
    p1 = leer_seguro("SELECT * FROM gold.p1_volatilidad_esperada ORDER BY ranking")
    if p1.empty:
        st.info("Todavia no hay pronostico.")
    else:
        st.write(
            f"Pronostico emitido {p1['emitido_utc'].iloc[0]:%Y-%m-%d %H:%M} UTC "
            f"con el modelo **{p1['modelo'].iloc[0]}**."
        )
        st.bar_chart(p1, x="symbol", y="vol_esperada_24h_pct", color=AZUL,
                     x_label="Criptomoneda", y_label="Volatilidad esperada 24 h (%)")
        st.dataframe(p1, hide_index=True, width="stretch")

with tabs[1]:
    st.subheader("Cuanta exposicion en dolares tienen hoy los clientes en cada criptomoneda?")
    st.bar_chart(p2, x="symbol", y="exposicion_usd", color=AZUL,
                 x_label="Criptomoneda", y_label="Exposicion (USD)")
    st.dataframe(p2, hide_index=True, width="stretch")

with tabs[2]:
    st.subheader("Que clientes ya rebasaron su limite o estan a punto de hacerlo?")
    st.write("OK: menos de 80 % del limite. ALERTA: desde 80 %. REBASADO: desde 100 %.")
    estados = st.multiselect("Estado", ["REBASADO", "ALERTA", "OK"], default=["REBASADO", "ALERTA"])
    filtrado = p3[p3["estado"].isin(estados)].sort_values("uso_pct", ascending=False)
    st.dataframe(filtrado, hide_index=True, width="stretch")

with tabs[3]:
    st.subheader("Que segmentos y perfiles concentran mas exposicion en las 2 criptos mas volatiles?")
    p4 = leer_seguro("SELECT * FROM gold.p4_concentracion_segmento ORDER BY symbol, exposicion_usd DESC")
    st.caption("Las 2 criptos salen del pronostico de P1 (el modelo publicado nunca es peor que la referencia ingenua).")
    for symbol, grupo in p4.groupby("symbol"):
        st.markdown(f"**{symbol}**")
        grupo = grupo.assign(grupo=grupo["segment"] + " / " + grupo["risk_profile"])
        st.bar_chart(grupo, x="grupo", y="exposicion_usd", color=AZUL, horizontal=True,
                     x_label="Exposicion (USD)", y_label="")
    st.dataframe(p4, hide_index=True, width="stretch")

with tabs[4]:
    st.subheader("Cada hora, cuanto operan los clientes comparado con el volumen del mercado?")
    p5 = leer_seguro("SELECT * FROM gold.p5_volumen_vs_mercado ORDER BY hora_utc DESC, symbol")
    if p5.empty:
        st.info("Todavia no hay ordenes.")
    else:
        symbol = st.selectbox("Criptomoneda", sorted(p5["symbol"].unique()))
        serie = p5[p5["symbol"] == symbol].sort_values("hora_utc")
        st.line_chart(serie, x="hora_utc", y="participacion_pb", color=AZUL,
                      x_label="Hora (UTC)", y_label="Participacion (puntos base)")
        st.dataframe(p5, hide_index=True, width="stretch")

with tabs[5]:
    st.subheader("Evaluacion del modelo de volatilidad (validacion walk-forward)")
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
    st.write("Error absoluto medio (menor es mejor). Se publica el modelo con menor MAE.")
    st.bar_chart(todas, x="modelo", y="mae", color=AZUL, x_label="Modelo", y_label="MAE")
    st.dataframe(evaluacion, hide_index=True, width="stretch")

with tabs[6]:
    st.subheader("Ultimo estado de cada paso")
    st.dataframe(salud, hide_index=True, width="stretch")
    st.subheader("Ultimas corridas")
    corridas = leer_seguro(
        """
        SELECT run_id, tipo, min(inicio) AS inicio, max(fin) AS fin,
               sum(filas_leidas) AS leidas, sum(filas_escritas) AS escritas,
               sum(filas_rechazadas) FILTER (WHERE paso NOT LIKE 'prueba_%') AS rechazadas,
               count(*) FILTER (WHERE estado = 'FALLO') AS pasos_con_falla
        FROM ops.corridas GROUP BY run_id, tipo ORDER BY min(inicio) DESC LIMIT 20
        """
    )
    st.dataframe(corridas, hide_index=True, width="stretch")
