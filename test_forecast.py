import numpy as np
import pandas as pd

from forecast import analizar, analizar_todos, leer_archivo, serie_mensual, ultimo_mes_completo

FICTICIO = "datos/DATOS_FICTICIOS_PRUEBA_ventas_2025_2026.xlsx"


def serie_mensual_fake(valores, inicio="2025-01"):
    return pd.Series(valores, index=pd.period_range(inicio, periods=len(valores), freq="M"), dtype=float)


def csv(filas):
    return ("fecha;producto;cantidad;unidad\n" + "\n".join(filas) + "\n").encode("utf-8")


def main():
    ultimo = pd.Period("2026-10", "M")
    ciclo = [100 + 30 * np.sin(2 * np.pi * i / 12) for i in range(22)]

    r = analizar(serie_mensual_fake(ciclo), ultimo)
    assert r["pronostica"] and r["compara"]
    assert str(r["objetivo"]) == "2026-11"
    assert abs(r["estacional"] - ciclo[10]) < 1e-9
    assert r["elegido"] == "estacional"

    corto = analizar(serie_mensual_fake(ciclo[:11]), pd.Period("2025-11", "M"))
    assert not corto["pronostica"]

    medio = analizar(serie_mensual_fake(ciclo[:17]), pd.Period("2026-05", "M"))
    assert medio["pronostica"] and not medio["compara"] and medio["mae_estacional"] is None

    plana = [100.0] * 22
    plana[10] = 200.0
    s = analizar(serie_mensual_fake(plana), ultimo)
    assert s["estacional"] == 200.0
    assert s["sugerencia"].startswith("Evaluar una promoción en noviembre 2026")
    assert s["fichas"][-1]["accion"] == "promocion"
    assert s["fichas"][-1]["plazo"] == "Empezar antes del 18/10/2026"

    assert len(r["fichas"]) == 5
    for ficha in r["fichas"][:4]:
        assert abs(ficha["cumplimiento"] - 1) < 1e-9

    datos, excluidas, errores = leer_archivo(csv(["2025-01-01;A;1;u", "2025-02-01;A;2;u", "2025-03-01;A;3;u"]), "iso.csv")
    assert errores == [] and excluidas == []
    assert sorted(str(m) for m in datos["mes"]) == ["2025-01", "2025-02", "2025-03"]

    datos, _, errores = leer_archivo(csv(["01/01/2025;A;1;u", "01/02/2025;A;2;u"]), "dmy.csv")
    assert errores == [] and sorted(str(m) for m in datos["mes"]) == ["2025-01", "2025-02"]

    datos, _, errores = leer_archivo(csv(["01/01/2025;A;1;u", "15/01/2025;A;2;u"]), "diario.csv")
    assert errores == []
    enero = pd.Period("2025-01", "M")
    assert serie_mensual(datos, "A", enero)[enero] == 3

    _, _, errores = leer_archivo(csv(["01/01/2025;A;1;u", "01/01/2025;A;2;u"]), "dup.csv")
    assert "Mismo producto y fecha" in errores[0]

    datos, _, errores = leer_archivo(
        csv(["01/01/2025;A;1.200,5;u", "01/02/2025;A;1,200.5;u", "01/03/2025;A;12,5;u", "01/04/2025;A;12.5;u"]),
        "miles.csv")
    assert errores == [] and list(datos["cantidad"]) == [1200.5, 1200.5, 12.5, 12.5]

    hasta_oct = pd.DataFrame({"mes": pd.period_range("2025-01", "2026-10", freq="M")})
    assert ultimo_mes_completo(hasta_oct, "2027-03-15") == pd.Period("2026-10", "M")
    assert ultimo_mes_completo(hasta_oct, "2026-11-26") == pd.Period("2026-10", "M")
    hasta_nov = pd.DataFrame({"mes": pd.period_range("2025-01", "2026-11", freq="M")})
    assert ultimo_mes_completo(hasta_nov, "2026-11-26") == pd.Period("2026-10", "M")

    with open(FICTICIO, "rb") as f:
        datos, _, errores = leer_archivo(f.read(), FICTICIO)
    assert errores == []
    assert len(analizar_todos(datos, ultimo_mes_completo(datos, "2026-11-26"))) == 8

    print("forecast checks ok")


if __name__ == "__main__":
    main()
