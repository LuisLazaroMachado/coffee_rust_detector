# Resultados del modelo de RoyaScan

Modelo final: **U-Net + MobileNetV4** (C1), con umbral de píxel de roya **0.25** calibrado en validación, más una **cabeza de enfermedades** (minador, phoma, ojo de gallo).

## Detección de roya: metas del informe (OE4-I1)

| Métrica | Meta | Test interno | Saposoa (Perú, nunca visto) |
|---|---|---|---|
| F1 | ≥ 70 % | 93.8 % ✅ | 94.1 % ✅ |
| Precision | ≥ 70 % | 94.2 % ✅ | 91.2 % ✅ |
| Especificidad | ≥ 75 % | 98.1 % ✅ | 95.3 % ✅ |
| Recall | — | 93.4 % | 97.2 % |
| AUC | — | 0.987 | 0.995 |

## Nivel de severidad (escala del equipo)

Escala: 0 sin roya · 1 ≤ 5 % · 2 5–10 % · 3 10–20 % · 4 ≥ 20 %. Se mide en el test con la roya marcada por expertos.

| Nivel | Hojas en test | Precision | Recall | F1 | Meta informe (F1 ≥ 60 %) |
|---|---|---|---|---|---|
| 0 · Sin roya | 353 | 100.0 % | 97.5 % | 98.7 % | ✅ |
| 1 · Leve (≤ 5 %) | 58 | 76.6 % | 84.5 % | 80.3 % | ✅ |
| 2 · Moderada (5–10 %) | 16 | 40.0 % | 62.5 % | 48.8 % | ❌ |
| 3 · Severa (10–20 %) | 14 | 37.5 % | 21.4 % | 27.3 % | ❌ |
| 4 · Muy severa (≥ 20 %) | 0 | 0.0 % | 0.0 % | 0.0 % | sin fotos |

- Error absoluto medio del %: **0.36 puntos** (solo hojas con roya: 1.64)
- Nivel exacto: 92.1 % · nivel con error de a lo más 1: 98.9 %
- Limitación: hay pocas hojas de los niveles 2–3 y **ninguna de nivel 4** con máscara de experto. Esos niveles necesitan fotos de campo con el área marcada por una persona.

## Confusión con ojo de gallo (Saposoa)

| Clase real | Fotos | Marcadas como roya |
|---|---|---|
| roya | 499 | 97.2 % |
| sana | 499 | 0.0 % |
| ojo_de_gallo | 500 | 9.4 % |

"No concluyente": probabilidad de roya entre 0.22 y 0.86 (certeza 98%, calibrada en validación).

## Otras enfermedades (cabeza de enfermedades)

| Enfermedad | Fotos de prueba | Con la enfermedad | Precision | Recall | F1 | AUC |
|---|---|---|---|---|---|---|
| minador | 1696 | 225 | 93.5 % | 77.3 % | 84.7 % | 0.971 |
| phoma | 1350 | 149 | 56.0 % | 87.2 % | 68.2 % | 0.970 |
| ojo de gallo | 1696 | 252 | 95.5 % | 93.7 % | 94.6 % | 0.999 |

Ojo de gallo se entrenó y probó solo con fotos de Saposoa (mitades distintas); su desempeño puede bajar con fotos de campo.

## Comparación de candidatos (umbral de píxel 0,5 para todos)

| Candidato | F1 test | F1 Saposoa | Especificidad Saposoa | Ojo de gallo → roya | Error % |
|---|---|---|---|---|---|
| A_clf_efficientnet_b0 | 95.5 % | 90.4 % | 90.5 % | 19.0 % | no mide % |
| C1_unet_mobilenetv4 | 93.8 % | 94.1 % | 95.3 % | 9.4 % | 0.35 |
| C2_unet_efficientnet_b0 | 94.2 % | 88.5 % | 87.0 % | 26.0 % | 0.27 |

## Modelo para la app

- Archivo: `artifacts/export/roya_segmenter.tflite` (roya_float32.tflite)
- Contrato de entrada/salida, umbrales, escala y reglas: `artifacts/export/model_card.json`
- Tiempo en CPU de PC (LiteRT, 4 hilos): 701 ms por foto · tamaño 46.3 MB
- Diferencia con PyTorch: % medio 0.000 puntos · mismo nivel en 100.0 % de las fotos

## Límites de calidad de foto (estudio de robustez, notebook 05)

- nota: indicadores medidos SOBRE LA HOJA (máscara de hoja del modelo, prob > 0.5, erosión 7x7) en la imagen 640x640; límite = punto medio entre el último grado aceptable y el primero que falla
- nitidez_minima_hoja: 2.21
- brillo_minimo_hoja: 53.6
- max_pct_quemados_hoja: 0.27
- resolucion_minima_hoja_px: 112

Detalle completo, gráficos y ejemplos: notebooks 01 a 05.
