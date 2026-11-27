import os

import altair as alt
import pandas as pd
import streamlit as st

from forecast import (ACCIONES, MESES_PRUEBA, META, MIN_COMPARACION, MIN_PRONOSTICO, analizar_todos,
                      leer_archivo, mes_texto, ultimo_mes_completo, unidades_en_conflicto)

DATOS_POR_DEFECTO = os.environ.get("DELA_DATOS", "datos/DATOS_FICTICIOS_PRUEBA_ventas_2025_2026.xlsx")
METODOS = {"rf": "Random Forest", "estacional": "Estacional"}
ETIQUETA_MES = ("['ene','feb','mar','abr','may','jun','jul','ago','sep','oct','nov','dic']"
                "[month(datum.value)] + ' ' + year(datum.value)")


@st.cache_data
def cargar(contenido, nombre):
    return leer_archivo(contenido, nombre)


@st.cache_data(ttl="12h")
def procesar(contenido, nombre, elegidas):
    datos, _, _ = cargar(contenido, nombre)
    for producto, unidad in elegidas:
        datos = datos[(datos["producto"] != producto) | (datos["unidad"] == unidad)]
    return datos, analizar_todos(datos, ultimo_mes_completo(datos))


def fmt(v, unidad):
    return "-" if v is None else f"{v:,.1f} {unidad}"


def grafico(s, objetivo, pronostico):
    puntos = pd.DataFrame({"fecha": s.index.to_timestamp(), "cantidad": s.values, "serie": "Ventas"})
    if pronostico is not None:
        extra = pd.DataFrame({"fecha": [objetivo.to_timestamp()], "cantidad": [pronostico], "serie": ["Pronóstico"]})
        puntos = pd.concat([puntos, extra], ignore_index=True)
    base = alt.Chart(puntos).encode(
        x=alt.X("fecha:T", title=None, axis=alt.Axis(labelExpr=ETIQUETA_MES, tickCount="month", labelAngle=-45)),
        y=alt.Y("cantidad:Q", title="Ventas"),
        color=alt.Color("serie:N", title=None,
                        scale=alt.Scale(domain=["Ventas", "Pronóstico"], range=["#2E7D32", "#E65100"])),
        tooltip=[alt.Tooltip("fecha:T", title="Mes", format="%m/%Y"), alt.Tooltip("cantidad:Q", title="Cantidad")],
    )
    linea = base.transform_filter(alt.datum.serie == "Ventas").mark_line(point=True)
    punto = base.transform_filter(alt.datum.serie == "Pronóstico").mark_point(size=150, filled=True)
    return linea + punto


st.set_page_config(page_title="Pronóstico de ventas DELA", layout="wide")
st.title("Pronóstico de ventas de DELA")

with st.sidebar:
    st.header("Datos")
    subido = st.file_uploader("Historial de ventas (Excel o CSV)", type=["xlsx", "xls", "csv"],
                              help="Columnas: fecha, producto, cantidad, unidad. Puede tener una fila por día.")

if subido is not None:
    contenido, nombre = subido.getvalue(), subido.name
elif os.path.exists(DATOS_POR_DEFECTO):
    with open(DATOS_POR_DEFECTO, "rb") as f:
        contenido = f.read()
    nombre = os.path.basename(DATOS_POR_DEFECTO)
else:
    st.info("No hay datos precargados. Sube un archivo con columnas fecha, producto, cantidad y unidad.")
    st.stop()

if "FICTICIO" in nombre.upper():
    st.warning("Datos ficticios de prueba. No son ventas reales de DELA.")

datos, excluidas, errores = cargar(contenido, nombre)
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

with st.sidebar:
    st.caption(f"Archivo en uso: {nombre}")
    elegidas = []
    for producto, unidades in unidades_en_conflicto(datos).items():
        elegida = st.selectbox(f"Unidad para {producto}", unidades, key=f"unidad_{producto}")
        elegidas.append((producto, elegida))
        st.caption(f"{producto}: se usan solo las filas en {elegida}.")

datos, analisis = procesar(contenido, nombre, tuple(elegidas))
unidad_de = datos.groupby("producto")["unidad"].first().to_dict()

with st.sidebar:
    producto = st.selectbox("Producto (detalle)", list(analisis))

tab_resumen, tab_detalle = st.tabs(["Resumen", "Detalle por producto"])

with tab_resumen:
    filas = []
    for p, (_, r) in analisis.items():
        f = r["fichas"][-1] if r["fichas"] else None
        filas.append({
            "Producto": p,
            "Mes": mes_texto(r["objetivo"]),
            "Pronóstico": fmt(f["pronostico"], unidad_de[p]) if f else "-",
            "Método": METODOS.get(r["elegido"], "-"),
            "Acción": ACCIONES[f["accion"]] if f else ("Comparación pendiente" if r["pronostica"] else "Datos insuficientes"),
            "Plazo": f["plazo"] if f else "-",
        })
    tabla = pd.DataFrame(filas)
    c1, c2, c3 = st.columns(3)
    c1.metric("Productos analizados", len(tabla))
    c2.metric("Con promoción sugerida", int((tabla["Acción"] == ACCIONES["promocion"]).sum()))
    c3.metric("A revisar oferta", int((tabla["Acción"] == ACCIONES["revisar"]).sum()))
    st.dataframe(tabla, hide_index=True)

with tab_detalle:
    s, res = analisis[producto]
    unidad = unidad_de[producto]
    st.altair_chart(grafico(s, res["objetivo"], res["pronostico"]))
    sin_datos = [mes_texto(m) for m in s.index[s.isna()]]
    if sin_datos:
        st.caption("Meses sin datos: " + ", ".join(sin_datos))

    if not res["pronostica"]:
        st.warning(f"Hay {res['meses']} meses con datos. Se necesitan al menos {MIN_PRONOSTICO} para pronosticar.")
        st.stop()

    st.subheader(f"Pronóstico para {mes_texto(res['objetivo'])}")
    c1, c2 = st.columns(2)
    c1.metric("Estacional (mismo mes del año anterior)", fmt(res["estacional"], unidad))
    c2.metric("Random Forest", fmt(res["rf"], unidad))

    if res["mae_estacional"] is None:
        if res["meses"] < MIN_COMPARACION:
            st.info(f"Comparación pendiente: se necesitan al menos {MIN_COMPARACION} meses con datos (hay {res['meses']}).")
        else:
            st.info("Comparación pendiente: no hay meses de prueba con datos suficientes.")
    else:
        st.subheader(f"Error de prueba (últimos {MESES_PRUEBA} meses)")
        st.table(pd.DataFrame(
            {"MAE": [fmt(res["mae_estacional"], unidad), fmt(res["mae_rf"], unidad)]},
            index=["Estacional", "Random Forest"]))
        if res["pronostico"] is not None:
            st.success(f"Método recomendado: {METODOS[res['elegido']]}. Pronóstico: {fmt(res['pronostico'], unidad)}.")
            st.write(res["sugerencia"])

    if res["fichas"]:
        st.subheader("Fichas de promoción")
        fichas = []
        for ficha in res["fichas"]:
            c = ficha["cumplimiento"]
            fichas.append({
                "Producto": producto,
                "Mes": mes_texto(ficha["mes"]),
                "Pronóstico": fmt(ficha["pronostico"], unidad),
                "Real": fmt(ficha["real"], unidad) if ficha["real"] is not None else "-",
                "Acción": ACCIONES[ficha["accion"]],
                "Plazo": ficha["plazo"],
                "Cumplimiento": "-" if c is None else f"{c:.0%}",
                "En meta (90-110 %)": "-" if c is None else ("Sí" if META[0] <= c <= META[1] else "No"),
            })
        st.dataframe(pd.DataFrame(fichas), hide_index=True)
        st.caption("Cumplimiento = ventas reales / pronóstico.")
