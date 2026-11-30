# Detector de roya del café: modelo de IA

Parte de IA de la app móvil de *Los Cafetientíficos* (UPC, Gerencia de Proyectos en Computación). Detecta roya (*Hemileia vastatrix*) en una foto de hoja de café, mide el **% de hoja afectada**, asigna el **grado de severidad 0–4** y muestra **dónde** está la roya (mapa de calor y recuadros). Funciona sin internet en el celular.

## Cómo leer este proyecto (en orden)

| Notebook | Qué responde |
|---|---|
| `notebooks/01_auditoria_datasets_y_decisiones.ipynb` | Qué datos hay, cuáles sirven, duplicados y fuga de datos, escala de severidad, tipo de modelo y tecnologías (con lo descartado) |
| `notebooks/02_entrenamiento_y_comparacion.ipynb` | Cómo se entrenó, comparación de 3 candidatos y elección con un criterio fijado de antemano |
| `notebooks/03_evaluacion_modelo_final_y_ejemplos.ipynb` | Métricas del modelo elegido frente a las metas del informe, % y grado, confusión con ojo de gallo, ejemplos (aciertos y errores) |
| `notebooks/04_exportacion_litert_y_prueba_final.ipynb` | Conversión al celular (LiteRT), verificación de que da lo mismo, tiempos y prueba de punta a punta con fotos originales |

El resumen de resultados está en `RESULTADOS.md`.

## Estructura

```
src/rustcore/        código reutilizable
  data.py            índice unificado, duplicados (MD5 + pHash), splits sin fuga, caché 640 px
  dataset.py         Dataset de PyTorch y aumentos de datos
  models.py          U-Net (segmentación + presencia) y clasificador
  train.py           pérdidas (BCE enmascarada, Dice, MIL), entrenamiento, Grad-CAM
  evaluate.py        métricas (por imagen y por píxel)
  report.py          evaluación completa con caché de resultados
  postprocess.py     % → grado, recuadros, mapa de calor (lo mismo que hará la app)
  export.py          PyTorch → ONNX → LiteRT (.tflite)
  severity.py        escala de severidad del equipo (SENASA 2012)
scripts/run_training.py   entrena los candidatos (proceso independiente, reanudable)
notebooks/build_nbXX.py   generan los notebooks; nbtools.py los ejecuta
artifacts/
  index/             índice de imágenes y splits (CSV)
  checkpoints/       pesos entrenados (no versionados)
  results/           métricas y predicciones por candidato
  export/            roya_segmenter.tflite + model_card.json  ← lo que usa la app
```

## Reproducir

```
python -m venv .venv
.venv/Scripts/python.exe -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
.venv/Scripts/python.exe -m pip install segmentation-models-pytorch timm opencv-python albumentations scikit-learn pandas matplotlib nbformat nbclient ipykernel imagehash onnx onnxsim onnx2tf onnxruntime tensorflow ai-edge-litert tf_keras sng4onnx onnx_graphsurgeon psutil
.venv/Scripts/python.exe -c "import sys; sys.path.insert(0,'src'); from rustcore.data import build_all; build_all(force=True)"
.venv/Scripts/python.exe scripts/run_training.py
cd notebooks && ../.venv/Scripts/python.exe nbtools.py 02_entrenamiento_y_comparacion.ipynb   (igual para 03 y 04)
```

Equipo usado: Windows 10, RTX 3070 (8 GB), Python 3.13, PyTorch 2.11 + CUDA 12.8. En Windows, TensorFlow no usa la GPU (desde la versión 2.11); por eso se entrena con PyTorch y TensorFlow solo se usa para convertir al formato del celular.

## Datasets y licencias

- Coffee_leaf_diseases (derivado de BRACOL, Brasil): máscaras por píxel.
- BRACOL Reviewed (Roboflow, CC BY 4.0). BRACOL Original se descartó por ser una versión anterior y duplicada.
- CoffeeLeaf-CO-v2 (Colombia + Silva et al., CC BY 4.0).
- Coffee leaf dataset by phytosanitary class (Saposoa, Perú): **solo prueba externa**.

Las imágenes no se versionan en Git (ver `.gitignore`).
