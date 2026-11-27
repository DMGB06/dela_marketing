import os

import altair as alt
import pandas as pd
import streamlit as st

from forecast import (MIN_PRONOSTICO, MIN_PRUEBA, VERANO, analizar_todos, cupo, estacionalidad,
                      ficha_validacion, hipotesis, leer_archivo, mes_texto, ultimo_mes_completo)

DATOS_POR_DEFECTO = os.environ.get("DELA_DATOS", "datos/produccion_dela_2025_2026.xlsx")
METODOS = {"rf": "Random Forest", "estacional": "Estacional"}
VERDE, NARANJA, ARENA = "#2F6B4F", "#C2410C", "#EDE7DA"
ETIQUETA_MES = ("['ene','feb','mar','abr','may','jun','jul','ago','sep','oct','nov','dic']"
                "[month(datum.value)] + ' ' + year(datum.value)")
NUMERO = st.column_config.NumberColumn(format="%.1f")
CSS = """<style>
[data-testid="stMetric"] {border: 1px solid #E4DFD3; border-radius: 10px; padding: 12px 16px; background: #FFFFFF;}
[data-testid="stMetricValue"], [data-testid="stDataFrame"] {font-variant-numeric: tabular-nums;}
.stButton button, .stDownloadButton button {transition: transform 160ms cubic-bezier(0.23, 1, 0.32, 1);}
.stButton button:active, .stDownloadButton button:active {transform: scale(0.97);}
@media (prefers-reduced-motion: reduce) {
  .stButton button, .stDownloadButton button {transition: none;}
  .stButton button:active, .stDownloadButton button:active {transform: none;}
}
</style>"""


@st.cache_data
def cargar(contenido, nombre):
    return leer_archivo(contenido, nombre)


@st.cache_data(ttl="12h")
def procesar(contenido, nombre):
    datos, _, _ = cargar(contenido, nombre)
    ultimo = ultimo_mes_completo(datos)
    return analizar_todos(datos, ultimo), ultimo


def fmt(v, unidad):
    return "-" if v is None else f"{v:,.1f} {unidad}"


def senal(r):
    if not r["pronostica"]:
        return "Datos insuficientes"
    if not r["compara"]:
        return "Comparación pendiente"
    if r["candidata"] is None:
        return "Sin pronóstico"
    return "Candidata" if r["candidata"] else "No candidata"


def grafico(s, objetivo, pronostico, unidad):
    verano = [m for m in list(s.index) + [objetivo] if m.month in VERANO]
    bandas = pd.DataFrame({"inicio": [m.to_timestamp() for m in verano],
                           "fin": [(m + 1).to_timestamp() for m in verano]})
    puntos = pd.DataFrame({"fecha": s.index.to_timestamp(), "cantidad": s.values,
                           "mes": [mes_texto(m) for m in s.index], "serie": "Producción"})
    if pronostico is not None:
        extra = pd.DataFrame({"fecha": [objetivo.to_timestamp()], "cantidad": [pronostico],
                              "mes": [mes_texto(objetivo)], "serie": ["Pronóstico"]})
        puntos = pd.concat([puntos, extra], ignore_index=True)
    eje = alt.Axis(labelExpr=ETIQUETA_MES, tickCount="month", labelAngle=-45, grid=False)
    franjas = alt.Chart(bandas).mark_rect(color=ARENA).encode(x=alt.X("inicio:T", title=None, axis=eje), x2="fin:T")
    base = alt.Chart(puntos).encode(
        x=alt.X("fecha:T", title=None, axis=eje),
        y=alt.Y("cantidad:Q", title=f"Producción ({unidad})"),
        color=alt.Color("serie:N", title=None,
                        scale=alt.Scale(domain=["Producción", "Pronóstico"], range=[VERDE, NARANJA])),
        tooltip=[alt.Tooltip("mes:N", title="Mes"),
                 alt.Tooltip("cantidad:Q", title=f"Cantidad ({unidad})", format=",.1f")],
    )
    linea = base.transform_filter(alt.datum.serie == "Producción").mark_line(point=True)
    punto = base.transform_filter(alt.datum.serie == "Pronóstico").mark_point(size=160, filled=True)
    return franjas + linea + punto


st.set_page_config(page_title="Pronóstico de producción DELA", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)

with st.sidebar:
    st.header("Datos")
    subido = st.file_uploader("Historial de producción (Excel o CSV)", type=["xlsx", "xls", "csv"],
                              help="Columnas: fecha, producto, cantidad, unidad. Puede tener una fila por día; se suma por mes.")
    if subido is not None:
        st.caption(f"Archivo en uso: {subido.name}")

if subido is not None:
    contenido, nombre = subido.getvalue(), subido.name
elif os.path.exists(DATOS_POR_DEFECTO):
    with open(DATOS_POR_DEFECTO, "rb") as f:
        contenido = f.read()
    nombre = os.path.basename(DATOS_POR_DEFECTO)
else:
    st.title("Pronóstico de producción de lácteos")
    st.info("No hay datos cargados. Sube un archivo con columnas fecha, producto, cantidad y unidad.")
    st.stop()

datos, excluidas, errores = cargar(contenido, nombre)
st.title("Pronóstico de producción de lácteos")
if excluidas:
    st.warning("Filas excluidas (número de fila y motivo)")
    st.dataframe(pd.DataFrame(excluidas, columns=["fila", "motivo"]), hide_index=True)
for e in errores:
    st.error(e)
if errores:
    st.stop()
if datos.empty:
    st.error("No quedan filas válidas en el archivo.")
    st.stop()

analisis, ultimo = procesar(contenido, nombre)
unidad_de = datos.groupby("producto")["unidad"].first().to_dict()
st.caption(f"DELA | Corte: {mes_texto(ultimo)} | {len(analisis)} líneas | horizonte de 1 mes")

tab_resumen, tab_detalle = st.tabs(["Resumen", "Detalle por línea"])

with tab_resumen:
    h = hipotesis(analisis)
    c1, c2, c3 = st.columns(3)
    c1.metric("Líneas evaluadas", f"{h['evaluables']} de {h['total']}")
    c2.metric("Candidatas a campaña", sum(1 for _, r in analisis.values() if r["candidata"]))
    c3.metric("Random Forest gana", f"{h['rf_gana']} de {h['evaluables']}")
    c3.caption(f"HE2 (gana en al menos 3 líneas): {h['he2']}")

    filas = []
    for p, (_, r) in analisis.items():
        filas.append({
            "Línea": p,
            "Unidad": unidad_de[p],
            "Mes objetivo": mes_texto(r["objetivo"]),
            "Pronóstico": r["pronostico"],
            "Método": METODOS.get(r["elegido"], "-"),
            "MAE estacional": r["mae_estacional"],
            "MAE Random Forest": r["mae_rf"],
            "Diferencia": r["diferencia"],
            "Señal": senal(r),
        })
    st.dataframe(pd.DataFrame(filas), hide_index=True, column_config={
        "Pronóstico": NUMERO, "MAE estacional": NUMERO, "MAE Random Forest": NUMERO, "Diferencia": NUMERO})
    st.caption("Diferencia = MAE estacional - MAE Random Forest. Un valor positivo favorece a Random Forest. "
               "Candidata: el pronóstico iguala o supera el promedio de sus 3 meses anteriores. "
               "No candidata: evaluar solo si hay stock que rotar.")

    st.subheader("Producción en verano e invierno")
    estaciones = []
    for p, (s, _) in analisis.items():
        e = estacionalidad(s)
        estaciones.append({"Línea": p, "Prom. verano": e["prom_verano"], "Meses verano": e["n_verano"],
                           "Prom. invierno": e["prom_invierno"], "Meses invierno": e["n_invierno"],
                           "Variación %": e["variacion"]})
    st.dataframe(pd.DataFrame(estaciones), hide_index=True, column_config={
        "Prom. verano": NUMERO, "Prom. invierno": NUMERO, "Variación %": NUMERO})
    st.caption(f"Verano: dic-mar. Invierno: jun-sep. HE1 (helado mayor en verano): {h['he1']}")

with tab_detalle:
    linea = st.selectbox("Línea", list(analisis), key="linea")
    s, res = analisis[linea]
    unidad = unidad_de[linea]
    st.altair_chart(grafico(s, res["objetivo"], res["pronostico"], unidad))
    sin_datos = [mes_texto(m) for m in s.index[s.isna()]]
    st.caption("Franjas claras: verano (dic-mar)." + (" Meses sin datos: " + ", ".join(sin_datos) if sin_datos else ""))

    if not res["pronostica"]:
        st.warning(f"Hay {res['meses']} meses con datos. Se necesitan al menos {MIN_PRONOSTICO} para pronosticar.")
        st.stop()

    st.subheader(f"Pronóstico para {mes_texto(res['objetivo'])}")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Estacional", fmt(res["estacional"], unidad))
    c2.metric("Random Forest", fmt(res["rf"], unidad))
    c3.metric("MAE estacional", fmt(res["mae_estacional"], unidad))
    c4.metric("MAE Random Forest", fmt(res["mae_rf"], unidad))

    if not res["compara"]:
        st.info(f"Comparación pendiente: se necesitan al menos {MIN_PRUEBA} meses de prueba válidos "
                f"(hay {len(res['pruebas'])}).")
        st.stop()

    st.success(f"Método elegido: {METODOS[res['elegido']]}. Pronóstico: {fmt(res['pronostico'], unidad)}. "
               f"Diferencia de MAE: {res['diferencia']:,.1f} {unidad}.")
    if res["fragil"]:
        st.warning("Mejora frágil: depende de un solo mes.")

    st.subheader("Validación mes a mes")
    ficha = ficha_validacion(linea, unidad, ultimo, res)
    st.dataframe(ficha, hide_index=True, column_config={c: NUMERO for c in ficha.columns[4:]})
    st.download_button("Descargar ficha de validación (CSV)", ficha.to_csv(index=False).encode("utf-8-sig"),
                       file_name=f"validacion_{linea}.csv", mime="text/csv")

    st.subheader("Regla comercial")
    st.write(f"{senal(res)}. Pronóstico de {fmt(res['pronostico'], unidad)} frente al promedio de los 3 meses "
             f"anteriores de {fmt(res['promedio_3'], unidad)}.")
    campos = [("stock", "Stock vendible"), ("ingresos", "Ingresos liberados"), ("pedidos", "Pedidos comprometidos"),
              ("reserva", "Reserva acordada"), ("capacidad", "Capacidad de conservación y entrega")]
    columnas = st.columns(len(campos))
    valores = {clave: col.number_input(etiqueta, min_value=0.0, step=1.0, key=clave)
               for col, (clave, etiqueta) in zip(columnas, campos)}
    st.metric("Cupo", f"{cupo(**valores):,.0f}")
    st.caption(f"En {unidad}. Cupo = stock vendible + ingresos liberados - pedidos comprometidos - reserva, "
               "con tope en la capacidad. No se guarda.")
