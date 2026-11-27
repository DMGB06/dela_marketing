# Requerimientos del sistema según la tesis final

Fuente: `Marketing_DELA_final.docx` ("Pronóstico de la producción de lácteos para la planificación de marketing en DELA Cañete 2026"). Este archivo manda sobre `MVP_Sistema_DELA_v2.docx`, que quedó desactualizado.

Estado: **Hecho** = está en el código y probado. **Pendiente** = falta un dato o una decisión de DELA. **Fuera del sistema** = parte del documento o del trabajo de campo.

## A. Datos (1.5, 4.2, 4.4)

| ID | Requerimiento | Sección | Estado |
|----|---------------|---------|--------|
| R1 | Registros de producción 2025-2026 por línea (Excel o CSV: fecha, producto, cantidad, unidad), agregados por mes cerrado | 1.5, 4.2 | Hecho. Con datos de ejemplo hasta que DELA entregue los reales |
| R2 | Excluir y listar registros con fecha, cantidad o producto inválidos | 4.2 | Hecho |
| R3 | Marcar duplicados (mismo producto y fecha) para confirmarlos con la fuente | 4.4 | Hecho (bloquea la carga y lista las filas) |
| R4 | Homologar unidades: g a kg y ml a l; unidades incompatibles quedan separadas | 4.4 | Hecho |
| R5 | Un mes ausente es dato faltante, nunca cero; se informan los meses sin datos | 4.4 | Hecho |
| R6 | Solo meses cerrados: último mes del archivo sin pasar del mes anterior al actual | 1.5 | Hecho |

## B. Análisis descriptivo (OE1, HE1, 4.4)

| ID | Requerimiento | Sección | Estado |
|----|---------------|---------|--------|
| R7 | Gráfico de cada serie con los meses de verano marcados | 4.4 | Hecho |
| R8 | Promedio de verano (dic-mar) e invierno (jun-sep), meses de cada uno y variación % = 100 × (verano − invierno) / invierno | 4.4 | Hecho |
| R9 | HE1: helado con mayor producción media en verano | 3.1 | Hecho (se informa "Se cumple", "No se cumple" o "No aplica") |

## C. Pronóstico y validación (OE2, HE2, 4.5)

| ID | Requerimiento | Sección | Estado |
|----|---------------|---------|--------|
| R10 | Random Forest por línea: 200 árboles, profundidad 3, mínimo 2 por hoja, semilla 42 | 4.5 | Hecho |
| R11 | Variables: mes cíclico (seno y coseno), mes anterior y media de los 3 meses previos | 4.5 | Hecho |
| R12 | Método ingenuo estacional (mismo mes del año anterior) | 4.5 | Hecho |
| R13 | Prueba: hasta 4 últimos meses elegibles, mínimo 3; 12 meses previos y 8 filas de entrenamiento; cierre mensual simulado | 4.5 | Hecho |
| R14 | MAE por método, diferencia (estacional − Random Forest), errores por mes y unidad | 4.5 | Hecho |
| R15 | Elegir el método con menor MAE por línea; en empate, estacional; mejora de un solo mes marcada como frágil | 4.5 | Hecho |
| R16 | HE2: Random Forest gana en al menos 3 de las 5 líneas; inconclusa si alguna no es evaluable | 3.1 | Hecho |
| R17 | Ficha de validación de pronósticos (Anexo C) descargable en CSV | Anexo C | Hecho |

## D. Regla comercial (OE3, 5.2)

| ID | Requerimiento | Sección | Estado |
|----|---------------|---------|--------|
| R18 | Línea candidata si el pronóstico iguala o supera el promedio de sus 3 meses cerrados anteriores | 5.2 | Hecho |
| R19 | Cupo = stock vendible + ingresos liberados − pedidos comprometidos − reserva, con tope en la capacidad | 5.2 | Hecho (cálculo en pantalla, no se guarda) |
| R20 | MAE mensual acumulado para revisar el método elegido | Tabla 6 | Hecho (se recalcula al cargar datos nuevos) |

## E. Entrega

| ID | Requerimiento | Estado |
|----|---------------|--------|
| R21 | Abrir con datos ya cargados, sin aviso en pantalla | Hecho |
| R22 | Imagen Docker con usuario sin privilegios y chequeo de salud, entregada como `dela-pronostico_v4.tar` | Hecho |
| R23 | Hostear el sistema | Pendiente. Fase siguiente |

## F. Fuera del sistema

- FODA y comparación con Gloria, Laive y productores artesanales (5.1).
- Acciones de las 4P con responsables, momentos e indicadores (5.2, Tabla 5).
- Entrevista semiestructurada y fichas de extracción y observación competitiva (4.3, Anexos B y C).
- Indicadores del piloto: tasa de atención, merma, conversión de reservas y margen (5.3, Tabla 6). Necesitan registros del piloto.

## G. Pendientes de DELA

- Entregar los registros reales de producción de las 5 líneas.
- Confirmar los meses sin producción (cero confirmado) frente a los meses sin registro.
