import io
import math

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

REQUERIDAS = ["fecha", "producto", "cantidad", "unidad"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
RF = {"n_estimators": 200, "max_depth": 3, "min_samples_leaf": 2, "random_state": 42}
MIN_PRONOSTICO = 12
MESES_PRUEBA = 4
MIN_PRUEBA = 3
MIN_PREVIOS = 12
MIN_FILAS = 8
VERANO = (12, 1, 2, 3)
INVIERNO = (6, 7, 8, 9)
COLUMNAS_FICHA = ["Línea", "Unidad", "Fecha de corte", "Mes objetivo", "Observado", "Pronóstico estacional",
                  "Pronóstico Random Forest", "Error absoluto estacional", "Error absoluto Random Forest"]
CONVERSION = {"g": ("kg", 0.001), "kg": ("kg", 1), "ml": ("l", 0.001), "l": ("l", 1),
              "litros": ("l", 1), "kilogramos": ("kg", 1)}


def mes_texto(p):
    return f"{MESES[p.month - 1]} {p.year}"


def ultimo_mes_completo(datos, hoy=None):
    hoy = pd.Timestamp.today() if hoy is None else pd.Timestamp(hoy)
    return min(hoy.to_period("M") - 1, datos["mes"].max())


def _a_numero(txt):
    txt = txt.fillna("").astype(str).str.strip()
    ambos = txt.str.contains(".", regex=False) & txt.str.contains(",", regex=False)
    punto_primero = txt.str.find(".") < txt.str.find(",")
    txt = txt.mask(ambos & punto_primero, txt.str.replace(".", "", regex=False))
    txt = txt.mask(ambos & ~punto_primero, txt.str.replace(",", "", regex=False))
    return pd.to_numeric(txt.str.replace(",", ".", regex=False), errors="coerce")


def leer_archivo(contenido, nombre):
    archivo = io.BytesIO(contenido)
    if nombre.lower().endswith(".csv"):
        df = pd.read_csv(archivo, sep=None, engine="python", dtype=str)
    else:
        df = pd.read_excel(archivo, dtype=str)
    df.columns = [str(c).strip().lower() for c in df.columns]

    faltan = [c for c in REQUERIDAS if c not in df.columns]
    if faltan:
        return None, [], [f"Faltan columnas: {', '.join(faltan)}"]

    txt = df["fecha"].fillna("").astype(str).str.strip()
    iso = txt.str.match(r"^\d{4}-\d{2}-\d{2}")
    fecha = pd.to_datetime(txt.where(iso), format="ISO8601", errors="coerce")
    fecha = fecha.fillna(pd.to_datetime(txt.where(~iso), dayfirst=True, errors="coerce"))
    cantidad = _a_numero(df["cantidad"])
    producto = df["producto"].fillna("").astype(str).str.split().str.join(" ").str.upper()
    unidad = df["unidad"].fillna("").astype(str).str.strip().str.lower()
    cantidad = cantidad * unidad.map(lambda u: CONVERSION.get(u, (u, 1))[1])
    unidad = unidad.map(lambda u: CONVERSION.get(u, (u, 1))[0])

    motivo = np.select(
        [fecha.isna(), cantidad.isna(), cantidad < 0, producto == ""],
        ["fecha inválida", "cantidad vacía o no numérica", "cantidad negativa", "producto vacío"],
        default="")
    excluidas = [(i + 2, str(m)) for i, m in enumerate(motivo) if m]

    ok = motivo == ""
    datos = pd.DataFrame({
        "fila": df.index[ok] + 2,
        "fecha": fecha[ok],
        "producto": producto[ok],
        "unidad": unidad[ok],
        "cantidad": cantidad[ok],
    })
    datos["mes"] = datos["fecha"].dt.to_period("M")
    varias = datos.groupby("producto")["unidad"].transform("nunique") > 1
    datos.loc[varias, "producto"] = datos.loc[varias, "producto"] + " (" + datos.loc[varias, "unidad"] + ")"

    duplicados = datos[datos.duplicated(["producto", "fecha"], keep=False)]
    if not duplicados.empty:
        filas = ", ".join(str(f) for f in duplicados["fila"])
        return None, excluidas, [f"Mismo producto y fecha en varias filas: {filas}. Corrige y vuelve a subir."]

    return datos, excluidas, []


def serie_mensual(datos, producto, ultimo):
    d = datos[datos["producto"] == producto]
    mensual = d.groupby("mes")["cantidad"].sum()
    rango = pd.period_range(mensual.index.min(), ultimo, freq="M")
    return mensual.reindex(rango).astype(float)


def analizar_todos(datos, ultimo):
    res = {}
    for p in sorted(datos["producto"].unique()):
        s = serie_mensual(datos, p, ultimo)
        res[p] = (s, analizar(s, ultimo))
    return res


def _vector(s, t):
    previos = [s.get(t - k, np.nan) for k in (1, 2, 3)]
    if any(np.isnan(v) for v in previos):
        return None
    angulo = 2 * math.pi * t.month / 12
    return [math.sin(angulo), math.cos(angulo), previos[0], float(np.mean(previos))]


def _entrenar_rf(s, antes_de):
    X, y = [], []
    for t in s.index[s.index < antes_de]:
        v = _vector(s, t)
        if v is not None and not np.isnan(s[t]):
            X.append(v)
            y.append(s[t])
    if len(y) < MIN_FILAS:
        return None
    return RandomForestRegressor(**RF).fit(X, y)


def _predecir_rf(modelo, s, t):
    v = _vector(s, t)
    if modelo is None or v is None:
        return None
    return float(modelo.predict([v])[0])


def _estacional(s, t):
    v = s.get(t - 12, np.nan)
    return None if np.isnan(v) else float(v)


def _elegir(mae_est, mae_rf):
    return "rf" if mae_rf < mae_est - 1e-9 else "estacional"


def _fragil(pruebas):
    ee = [p["err_estacional"] for p in pruebas]
    er = [p["err_rf"] for p in pruebas]
    if len(pruebas) < 2 or _elegir(np.mean(ee), np.mean(er)) != "rf":
        return False
    return any(_elegir(np.mean(ee[:i] + ee[i + 1:]), np.mean(er[:i] + er[i + 1:])) != "rf"
               for i in range(len(pruebas)))


def validacion(s, ultimo):
    pruebas = []
    for m in pd.period_range(s.index.min(), ultimo, freq="M")[::-1]:
        if len(pruebas) == MESES_PRUEBA:
            break
        real = s.get(m, np.nan)
        e = _estacional(s, m)
        if np.isnan(real) or e is None or s[s.index < m].notna().sum() < MIN_PREVIOS:
            continue
        r = _predecir_rf(_entrenar_rf(s, m), s, m)
        if r is None:
            continue
        pruebas.append({"mes": m, "observado": float(real), "estacional": e, "rf": r,
                        "err_estacional": abs(real - e), "err_rf": abs(real - r)})
    return pruebas[::-1]


def analizar(s, ultimo):
    meses = int(s.notna().sum())
    objetivo = ultimo + 1
    res = {"meses": meses, "objetivo": objetivo, "pronostica": meses >= MIN_PRONOSTICO,
           "estacional": None, "rf": None, "pruebas": [], "compara": False,
           "mae_estacional": None, "mae_rf": None, "diferencia": None, "elegido": None,
           "pronostico": None, "fragil": False, "promedio_3": None, "candidata": None}
    if not res["pronostica"]:
        return res

    res["estacional"] = _estacional(s, objetivo)
    res["rf"] = _predecir_rf(_entrenar_rf(s, objetivo), s, objetivo)
    res["pruebas"] = validacion(s, ultimo)
    res["compara"] = len(res["pruebas"]) >= MIN_PRUEBA
    tres = s[(s.index > ultimo - 3) & (s.index <= ultimo)].dropna()
    res["promedio_3"] = float(tres.mean()) if len(tres) else None
    if not res["compara"]:
        return res

    mn = float(np.mean([p["err_estacional"] for p in res["pruebas"]]))
    mr = float(np.mean([p["err_rf"] for p in res["pruebas"]]))
    res.update(mae_estacional=mn, mae_rf=mr, diferencia=mn - mr, elegido=_elegir(mn, mr),
               fragil=_fragil(res["pruebas"]))
    res["pronostico"] = res["rf"] if res["elegido"] == "rf" else res["estacional"]
    if res["pronostico"] is not None and res["promedio_3"] is not None:
        res["candidata"] = bool(res["pronostico"] >= res["promedio_3"])
    return res


def estacionalidad(s):
    meses = s.index.month
    verano = s[np.isin(meses, VERANO)].dropna()
    invierno = s[np.isin(meses, INVIERNO)].dropna()
    pv = float(verano.mean()) if len(verano) else None
    pi = float(invierno.mean()) if len(invierno) else None
    variacion = 100 * (pv - pi) / pi if pv is not None and pi else None
    return {"prom_verano": pv, "n_verano": len(verano), "prom_invierno": pi,
            "n_invierno": len(invierno), "variacion": variacion}


def cupo(stock, ingresos, pedidos, reserva, capacidad):
    return min(max(stock + ingresos - pedidos - reserva, 0), capacidad)


def hipotesis(analisis):
    total = len(analisis)
    evaluables = sum(1 for _, r in analisis.values() if r["compara"])
    rf_gana = sum(1 for _, r in analisis.values() if r["elegido"] == "rf")
    if evaluables < total:
        he2 = "Inconclusa"
    else:
        he2 = "Se cumple" if rf_gana >= 3 else "No se cumple"
    he1 = "No aplica"
    helados = [s for p, (s, _) in analisis.items() if "HELADO" in p]
    if helados:
        e = estacionalidad(helados[0])
        if e["prom_verano"] is not None and e["prom_invierno"] is not None:
            he1 = "Se cumple" if e["prom_verano"] > e["prom_invierno"] else "No se cumple"
    return {"rf_gana": rf_gana, "evaluables": evaluables, "total": total, "he2": he2, "he1": he1}


def ficha_validacion(producto, unidad, corte, res):
    filas = [[producto, unidad, mes_texto(corte), mes_texto(p["mes"]), p["observado"], p["estacional"],
              p["rf"], p["err_estacional"], p["err_rf"]] for p in res["pruebas"]]
    return pd.DataFrame(filas, columns=COLUMNAS_FICHA)

