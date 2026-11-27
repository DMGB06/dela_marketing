import os
import tempfile

from streamlit.testing.v1 import AppTest

DATOS = "datos/produccion_dela_2025_2026.xlsx"


def correr(ruta):
    os.environ["DELA_DATOS"] = ruta
    return AppTest.from_file("app.py", default_timeout=180).run()


def textos(elementos):
    return [str(e.value) for e in elementos]


def con_csv(contenido):
    f = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8")
    f.write(contenido)
    f.close()
    return f.name


def main():
    at = correr(DATOS)
    assert not at.exception, at.exception
    visibles = textos(at.warning) + textos(at.info) + textos(at.markdown) + textos(at.caption)
    assert not any("ficticio" in t.lower() for t in visibles)
    assert [t.label for t in at.tabs] == ["Resumen", "Detalle por línea"]
    assert at.dataframe[0].value.shape[0] == 5
    assert at.dataframe[1].value.shape[0] == 5
    assert any("Random Forest gana" in m.label for m in at.metric)

    for clave, valor in [("stock", 100), ("ingresos", 20), ("pedidos", 30), ("reserva", 10), ("capacidad", 50)]:
        at.number_input(key=clave).set_value(valor)
    at.run()
    assert not at.exception, at.exception
    assert any(m.label == "Cupo" and m.value == "50" for m in at.metric)

    at = correr("no_existe.xlsx")
    assert not at.exception, at.exception
    assert any("Sube un archivo" in t for t in textos(at.info))

    ruta = con_csv("fecha;producto;cantidad;unidad\nmal;A;-1;u\n")
    try:
        at = correr(ruta)
        assert not at.exception, at.exception
        assert any("No quedan filas válidas" in t for t in textos(at.error))
    finally:
        os.remove(ruta)

    ruta = con_csv("fecha;producto;cantidad;unidad\n"
                   + "".join(f"01/{i % 12 + 1:02d}/{2025 + i // 12};B;10;l\n" for i in range(13)))
    try:
        at = correr(ruta)
        assert not at.exception, at.exception
        assert at.dataframe[0].value["Señal"].iloc[0] == "Comparación pendiente"
    finally:
        os.remove(ruta)

    print("app checks ok")


if __name__ == "__main__":
    main()
