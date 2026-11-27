import math

import numpy as np
import pandas as pd

import forecast
from forecast import (_elegir, _fragil, _vector, analizar, analizar_todos, cupo, estacionalidad,
                      ficha_validacion, hipotesis, leer_archivo, serie_mensual, ultimo_mes_completo)

DATOS = "datos/produccion_dela_2025_2026.xlsx"
COLUMNAS_FICHA = ["Línea", "Unidad", "Fecha de corte", "Mes objetivo", "Observado", "Pronóstico estacional",
                  "Pronóstico Random Forest", "Error absoluto estacional", "Error absoluto Random Forest"]


def serie(valores, inicio="2025-01"):
    return pd.Series(valores, index=pd.period_range(inicio, periods=len(valores), freq="M"), dtype=float)


def csv(filas):
    return ("fecha;producto;cantidad;unidad\n" + "\n".join(filas) + "\n").encode("utf-8")


def modelo():
    assert forecast.RF == {"n_estimators": 200, "max_depth": 3, "min_samples_leaf": 2, "random_state": 42}

    v = _vector(serie([10, 20, 30, 40]), pd.Period("2025-05", "M"))
    esperado = [math.sin(2 * math.pi * 5 / 12), math.cos(2 * math.pi * 5 / 12), 40, 30]
    assert all(abs(a - b) < 1e-9 for a, b in zip(v, esperado))

    ultimo = pd.Period("2026-10", "M")
    ciclo = [100 + 30 * np.sin(2 * np.pi * i / 12) for i in range(22)]
    r = analizar(serie(ciclo), ultimo)
    assert len(r["pruebas"]) == 4 and r["compara"]
    assert r["elegido"] == "estacional" and r["diferencia"] <= 0

    medio = analizar(serie(ciclo[:17]), pd.Period("2026-05", "M"))
    assert medio["compara"] and len(medio["pruebas"]) == 4

    corto = analizar(serie(ciclo[:14]), pd.Period("2026-02", "M"))
    assert len(corto["pruebas"]) == 2 and not corto["compara"] and corto["elegido"] is None

    assert _elegir(5.0, 5.0) == "estacional" and _elegir(5.0, 4.0) == "rf"
    fila = lambda e, f: {"err_estacional": e, "err_rf": f}
    assert _fragil([fila(5, 1), fila(5, 6), fila(5, 6)])
    assert not _fragil([fila(5, 4), fila(5, 4), fila(5, 4)])

    plana = [100.0] * 22
    plana[10] = 200.0
    p = analizar(serie(plana), ultimo)
    assert p["pronostico"] == 200.0 and p["candidata"] is True


def reglas():
    valores = {12: 20, 1: 20, 2: 20, 3: 20, 6: 10, 7: 10, 8: 10, 9: 10}
    s = serie([valores.get(m, 15) for m in range(1, 13)])
    e = estacionalidad(s)
    assert e["variacion"] == 100.0 and e["n_verano"] == 4 and e["n_invierno"] == 4
    s0 = serie([0 if m in (6, 7, 8, 9) else 20 for m in range(1, 13)])
    assert estacionalidad(s0)["variacion"] is None

    assert cupo(100, 20, 30, 10, 50) == 50
    assert cupo(100, 20, 30, 10, 1000) == 80
    assert cupo(10, 0, 30, 0, 50) == 0

    def linea(compara, elegido):
        return (serie([1.0] * 12), {"compara": compara, "elegido": elegido})

    cinco = {f"L{i}": linea(True, "rf" if i < 3 else "estacional") for i in range(5)}
    h = hipotesis(cinco)
    assert h["he2"] == "Se cumple" and h["rf_gana"] == 3 and h["evaluables"] == 5 and h["he1"] == "No aplica"
    cinco["L4"] = linea(False, None)
    assert hipotesis(cinco)["he2"] == "Inconclusa"

    ultimo = pd.Period("2026-10", "M")
    r = analizar(serie([100 + 30 * np.sin(2 * np.pi * i / 12) for i in range(22)]), ultimo)
    assert list(ficha_validacion("A", "l", ultimo, r).columns) == COLUMNAS_FICHA


def lectura():
    datos, excluidas, errores = leer_archivo(csv(["2025-01-01;A;1;u", "2025-02-01;A;2;u", "2025-03-01;A;3;u"]), "iso.csv")
    assert errores == [] and excluidas == []
    assert sorted(str(m) for m in datos["mes"]) == ["2025-01", "2025-02", "2025-03"]

    datos, _, errores = leer_archivo(csv(["01/01/2025;A;1;u", "15/01/2025;A;2;u"]), "diario.csv")
    enero = pd.Period("2025-01", "M")
    assert errores == [] and serie_mensual(datos, "A", enero)[enero] == 3

    _, _, errores = leer_archivo(csv(["01/01/2025;A;1;u", "01/01/2025;A;2;u"]), "dup.csv")
    assert "Mismo producto y fecha" in errores[0]

    datos, _, errores = leer_archivo(
        csv(["01/01/2025;A;1.200,5;u", "01/02/2025;A;1,200.5;u", "01/03/2025;A;12,5;u", "01/04/2025;A;12.5;u"]),
        "miles.csv")
    assert errores == [] and list(datos["cantidad"]) == [1200.5, 1200.5, 12.5, 12.5]

    datos, _, errores = leer_archivo(csv(["01/01/2025;Queso;500;g", "01/02/2025;Queso;1;kg"]), "g.csv")
    assert errores == [] and list(datos["cantidad"]) == [0.5, 1.0]
    assert set(datos["unidad"]) == {"kg"} and set(datos["producto"]) == {"QUESO"}

    datos, _, errores = leer_archivo(csv(["01/01/2025;Yogur;1;l", "01/02/2025;Yogur;2;unidades"]), "u.csv")
    assert errores == [] and set(datos["producto"]) == {"YOGUR (l)", "YOGUR (unidades)"}

    hasta_oct = pd.DataFrame({"mes": pd.period_range("2025-01", "2026-10", freq="M")})
    assert ultimo_mes_completo(hasta_oct, "2027-03-15") == pd.Period("2026-10", "M")
    hasta_nov = pd.DataFrame({"mes": pd.period_range("2025-01", "2026-11", freq="M")})
    assert ultimo_mes_completo(hasta_nov, "2026-11-26") == pd.Period("2026-10", "M")

    with open(DATOS, "rb") as f:
        datos, _, errores = leer_archivo(f.read(), DATOS)
    assert errores == [] and len(analizar_todos(datos, ultimo_mes_completo(datos, "2026-11-26"))) == 5


def main():
    modelo()
    reglas()
    lectura()
    print("forecast checks ok")


if __name__ == "__main__":
    main()
