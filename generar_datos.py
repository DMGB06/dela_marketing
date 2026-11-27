import math

import numpy as np
import pandas as pd

LINEAS = [
    ("LECHE", "l", 900, 0.10, 7),
    ("YOGUR", "l", 400, 0.20, 1),
    ("YOGUR GRIEGO", "kg", 120, 0.20, 1),
    ("QUESOS", "kg", 300, 0.10, 6),
    ("HELADOS", "l", 250, 0.45, 1),
]
FALTANTES = {("QUESOS", "2025-06")}
SALIDA = "datos/produccion_dela_2025_2026.xlsx"


def main():
    rng = np.random.default_rng(2026)
    filas = []
    for linea, unidad, base, amplitud, pico in LINEAS:
        for t, p in enumerate(pd.period_range("2025-01", "2026-10", freq="M")):
            if (linea, str(p)) in FALTANTES:
                continue
            estacion = 1 + amplitud * math.cos(2 * math.pi * (p.month - pico) / 12)
            valor = base * 1.002 ** t * estacion * (1 + rng.normal(0, 0.05))
            filas.append({"fecha": p.start_time.to_pydatetime(), "producto": linea,
                          "cantidad": round(valor, 1), "unidad": unidad})
    pd.DataFrame(filas).to_excel(SALIDA, index=False, sheet_name="produccion")
    print(len(filas), "filas en", SALIDA)


if __name__ == "__main__":
    main()
