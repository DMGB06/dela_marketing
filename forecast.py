import datetime as dt
import io

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

REQUERIDAS = ["fecha", "producto", "cantidad", "unidad"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
MIN_PRONOSTICO = 12
MIN_COMPARACION = 18
MESES_PRUEBA = 4
EMPATE = 0.01
UMBRAL = 0.20
META = (0.90, 1.10)
ACCIONES = {"promocion": "Promoción de temporada", "revisar": "Revisar oferta", "sin": "Sin acción especial"}
PLAZO_DIAS = {"promocion": 14, "revisar": 28}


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

    duplicados = datos[datos.duplicated(["producto", "fecha"], keep=False)]
    if not duplicados.empty:
        filas = ", ".join(str(f) for f in duplicados["fila"])
        return None, excluidas, [f"Mismo producto y fecha en varias filas: {filas}. Corrige y vuelve a subir."]

    return datos, excluidas, []


def unidades_en_conflicto(datos):
    g = datos.groupby("producto")["unidad"].unique()
    return {p: sorted(u) for p, u in g.items() if len(u) > 1}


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
    a, b = s.get(t - 1, np.nan), s.get(t - 2, np.nan)
    if np.isnan(a) or np.isnan(b):
        return None
    return [t.month, a, b]


def _entrenar_rf(s, antes_de):
    X, y = [], []
    for t in s.index[s.index < antes_de]:
        v = _vector(s, t)
        if v is not None and not np.isnan(s[t]):
            X.append(v)
            y.append(s[t])
    if len(y) < 2:
        return None
    modelo = RandomForestRegressor(n_estimators=200, random_state=42)
    modelo.fit(X, y)
    return modelo


def _predecir_rf(modelo, s, t):
    v = _vector(s, t)
    if modelo is None or v is None:
        return None
    return float(modelo.predict([v])[0])


def _estacional(s, t):
    v = s.get(t - 12, np.nan)
    return None if np.isnan(v) else float(v)


def accion(f, promedio):
    if f >= (1 + UMBRAL) * promedio:
        return "promocion"
    if f <= (1 - UMBRAL) * promedio:
        return "revisar"
    return "sin"


def plazo(clave, mes):
    if clave == "sin":
        return "-"
    fecha = mes.start_time - dt.timedelta(days=PLAZO_DIAS[clave])
    verbo = "Empezar" if clave == "promocion" else "Revisar plan de producción"
    return f"{verbo} antes del {fecha:%d/%m/%Y}"


def analizar(s, ultimo):
    meses = int(s.notna().sum())
    objetivo = ultimo + 1
    res = {"meses": meses, "objetivo": objetivo, "pronostica": meses >= MIN_PRONOSTICO,
           "compara": meses >= MIN_COMPARACION, "mae_estacional": None, "mae_rf": None,
           "elegido": None, "pronostico": None, "sugerencia": None, "fichas": []}
    if not res["pronostica"]:
        return res

    res["estacional"] = _estacional(s, objetivo)
    res["rf"] = _predecir_rf(_entrenar_rf(s, objetivo), s, objetivo)

    pruebas = []
    if res["compara"]:
        err_e, err_r = [], []
        for m in pd.period_range(ultimo - MESES_PRUEBA + 1, ultimo, freq="M"):
            real = s.get(m, np.nan)
            e = _estacional(s, m)
            r = _predecir_rf(_entrenar_rf(s, m), s, m)
            if np.isnan(real) or e is None or r is None:
                continue
            pruebas.append((m, real, e, r))
            err_e.append(abs(real - e))
            err_r.append(abs(real - r))
        if err_e:
            res["mae_estacional"] = float(np.mean(err_e))
            res["mae_rf"] = float(np.mean(err_r))

    mn, mr = res["mae_estacional"], res["mae_rf"]
    if mn is None:
        return res
    usa_rf = mr < mn and abs(mr - mn) / max(mn, 1e-9) >= EMPATE
    res["elegido"] = "rf" if usa_rf else "estacional"
    f = res["rf"] if usa_rf else res["estacional"]
    res["pronostico"] = f
    if f is None:
        return res

    promedio = float(s[s.index >= ultimo - 11].mean())
    clave = accion(f, promedio)
    res["sugerencia"] = {
        "promocion": f"Evaluar una promoción en {mes_texto(objetivo)}. Verificar el stock antes de actuar.",
        "revisar": f"Revisar la oferta antes de promocionar en {mes_texto(objetivo)}.",
        "sin": "Sin acción especial.",
    }[clave]

    fichas = []
    for m, real, e, r in pruebas:
        pf = r if usa_rf else e
        fichas.append({"mes": m, "pronostico": pf, "real": real, "accion": accion(pf, promedio),
                       "cumplimiento": real / pf if pf else None, "plazo": "-"})
    fichas.append({"mes": objetivo, "pronostico": f, "real": None, "accion": clave,
                   "cumplimiento": None, "plazo": plazo(clave, objetivo)})
    res["fichas"] = fichas
    return res
