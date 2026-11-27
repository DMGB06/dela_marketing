# Requerimientos del sistema de pronóstico de ventas DELA

Estado: **Hecho** = está en el código y probado. **Pendiente** = falta construirlo o confirmarlo con DELA.

Este archivo manda sobre `MVP_Sistema_DELA_v2.docx`, que quedó desactualizado: habla de producción y de duplicados por mes.

## A. Núcleo del sistema (documento v2)

| ID | Requerimiento | Estado |
|----|---------------|--------|
| R1 | Subir un archivo Excel (cualquier formato) o CSV con historial 2025-2026 | Hecho |
| R2 | Columnas obligatorias: fecha, producto, cantidad, unidad | Hecho. Falta confirmar que el archivo de DELA usa esos nombres |
| R3 | Excluir filas con fecha inválida, cantidad vacía o negativa, y mostrar cuáles con su número de fila | Hecho. Probado en pantalla |
| R4 | Ventas diarias o mensuales: se suman por mes. Bloquear la carga si dos filas tienen el mismo producto y la misma fecha, y listarlas | Hecho. Probado en pantalla |
| R5 | Si un producto tiene más de una unidad, pedir cuál usar (sin convertir) | Hecho |
| R6 | Mostrar historial mensual por producto en gráfico (meses en español) y marcar meses sin datos | Hecho |
| R7 | Un mes sin filas se trata como sin datos, no como cero | Hecho. Falta confirmar con DELA |
| R8 | Pronosticar el próximo mes con método estacional (mismo mes del año anterior) | Hecho. Mínimo 12 meses con datos |
| R9 | Pronosticar el próximo mes con Random Forest, un modelo por producto | Hecho |
| R10 | Comparar ambos métodos con MAE sobre los últimos 4 meses de prueba | Hecho. Mínimo 18 meses con datos |
| R11 | En la prueba, el Random Forest solo usa datos anteriores a cada mes evaluado | Hecho |
| R12 | Recomendar el método con menor MAE; si la diferencia es menor al 1 %, usar el estacional | Hecho |
| R13 | Sugerir una acción: más de 20 % arriba del promedio de 12 meses, evaluar promoción; más de 20 % abajo, revisar oferta | Hecho. Falta confirmar el 20 % con DELA |
| R14 | Verificar el stock de forma manual (el sistema no registra stock) | Hecho (es un paso manual) |
| R15 | Sin inicio de sesión, cualquier usuario | Hecho |
| R16 | No guardar archivos cargados | Hecho |
| R17 | Ejecutar en local con Docker | Hecho |
| R29 | Último mes completo: el último mes del archivo, sin pasar del mes anterior al actual | Hecho |
| R30 | Cantidades con separador de miles ("1.200,5" o "1,200.5") se leen bien | Hecho. Probado en pantalla |

## B. Estrategias de promoción (tesis, objetivo específico 3)

| ID | Requerimiento | Estado |
|----|---------------|--------|
| R18 | Fichas con producto, mes y acción para los 4 meses de prueba y el mes siguiente | Hecho |
| R19 | Lista fija de acciones: **promoción de temporada** (pronóstico 20 % o más arriba del promedio), **revisar oferta** (20 % o más abajo), **sin acción especial** (en otro caso) | Hecho con valores propuestos. Falta validar con DELA |
| R20 | Plazo: promoción de temporada, empezar 2 semanas antes del mes. Revisar oferta, revisar el plan de producción 4 semanas antes | Hecho con valores propuestos. Falta validar con DELA |
| R21 | Indicador: cumplimiento = ventas reales del mes / pronóstico. Meta propuesta: entre 90 % y 110 % | Hecho con meta propuesta. Falta validar con DELA |
| R22 | El indicador usa ventas reales, que son los datos que tiene DELA | Hecho |
| R27 | Resumen de todos los productos: pronóstico, método, acción y plazo del próximo mes | Hecho |

## C. Despliegue y entrega

| ID | Requerimiento | Estado |
|----|---------------|--------|
| R23 | Abrir la app con datos ya cargados, sin subir nada | Hecho con datos ficticios (con aviso en pantalla). Cambiar por el archivo real de DELA cuando exista |
| R24 | Compartir la imagen Docker como archivo `dela-pronostico_v3.tar` (sin publicar en internet) | Hecho |
| R28 | Imagen con usuario sin privilegios y chequeo de salud | Hecho |
| R25 | Hostear el sistema | Pendiente. Fase siguiente |
| R26 | Exportar resultados (CSV o PDF) | Fuera de alcance v1. Falta confirmar con DELA |

## D. Pendientes de DELA

- Enviar el archivo real de ventas (R2, R23).
- Confirmar que un mes vacío es dato faltante y no cero (R7).
- Confirmar el umbral del 20 % (R13).
- Validar las acciones, plazos y meta de promoción (R19, R20, R21).
- Confirmar si necesitan exportación (R26).
