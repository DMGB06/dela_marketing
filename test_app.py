import os
import tempfile

from streamlit.testing.v1 import AppTest

FICTICIO = "datos/DATOS_FICTICIOS_PRUEBA_ventas_2025_2026.xlsx"


def correr(ruta):
    os.environ["DELA_DATOS"] = ruta
    return AppTest.from_file("app.py", default_timeout=120).run()


def textos(elementos):
    return [e.value for e in elementos]


def main():
    at = correr(FICTICIO)
    assert not at.exception, at.exception
    assert any("Datos ficticios" in t for t in textos(at.warning))
    assert any("Pronóstico para" in t for t in textos(at.subheader))
    assert len(at.tabs) == 2
    assert at.dataframe[0].value.shape[0] == 8

    at = correr("no_existe.xlsx")
    assert not at.exception, at.exception
    assert any("Sube un archivo" in t for t in textos(at.info))

    with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8") as f:
        f.write("fecha;producto;cantidad;unidad\nmal;A;-1;u\n")
    try:
        at = correr(f.name)
        assert not at.exception, at.exception
        assert any("No quedan filas válidas" in t for t in textos(at.error))
    finally:
        os.remove(f.name)

    with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8") as f:
        f.write("fecha;producto;cantidad;unidad\n"
                + "".join(f"01/{i % 12 + 1:02d}/{2025 + i // 12};B;10;u\n" for i in range(13)))
    try:
        at = correr(f.name)
        assert not at.exception, at.exception
        assert at.dataframe[0].value["Acción"].iloc[0] == "Comparación pendiente"
    finally:
        os.remove(f.name)

    print("app checks ok")


if __name__ == "__main__":
    main()
