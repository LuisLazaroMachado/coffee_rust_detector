"""Genera notebooks/02_entrenamiento_y_comparacion.ipynb."""
from nbtools import SETUP, code, md, write

cells = [
md(r"""
# 02 · Entrenamiento y comparación de candidatos

En el notebook 01 se eligió como hipótesis principal la **segmentación semántica** (hoja / roya / otra afección). Aquí se **entrena y compara** con evidencia:

| Candidato | Arquitectura | Qué produce | Por qué se incluye |
|---|---|---|---|
| **C1** | U-Net + encoder **MobileNetV4-Conv-Medium** (Google, 2024, el más reciente de la familia MobileNet) | máscara de hoja, máscara de roya, presencia | Hipótesis principal: moderno y diseñado para celulares |
| **C2** | U-Net + encoder **EfficientNet-B0** | lo mismo que C1 | Encoder clásico muy probado en móviles: sirve para ver si MobileNetV4 realmente aporta |
| **A** | Clasificador **EfficientNet-B0** + **Grad-CAM** | presencia + mapa de atención | Línea base "clásica" (como en Ocaña-Zuñiga et al., 2024): muestra qué se pierde sin segmentación |

**Candidato B (detección con recuadros, tipo YOLO) — descartado por análisis, no entrenado:**
1. Un recuadro incluye tejido sano, así que el % de área saldría sobreestimado. Además no da el área de la hoja, por lo que no puede calcular el porcentaje que exige la escala SENASA.
2. Los recuadros que se muestran en la app se obtienen igual desde la máscara de C1/C2 (una caja por mancha), sin un segundo modelo.
3. Las implementaciones modernas más usadas (Ultralytics YOLO) tienen licencia AGPL-3.0, que obligaría a publicar el código de la app.
"""),
SETUP,
md(r"""
## 1. Datos de entrenamiento, validación y prueba

Construidos en `src/rustcore/data.py` (ver notebook 01): duplicados agrupados por hash; un grupo nunca se reparte entre splits.
"""),
code(r"""
from rustcore.train import splits
idx = pd.read_csv(ROOT/'artifacts'/'index'/'index.csv')
tr, va, te, ex = splits(idx)
resumen = pd.concat([tr, va, te, ex])
resumen.groupby(['split', 'source']).agg(imagenes=('roya', 'size'), con_roya=('roya', 'sum'))
"""),
md(r"""
## 2. Cómo se entrena (C1 y C2)

**Entrada:** imagen 640×640 (letterbox: se conserva la proporción y se rellena), normalizada como ImageNet.

**Salidas:** 3 mapas por píxel (hoja, roya, otra afección) y 1 probabilidad de roya para toda la imagen.

**Supervisión mixta.** Es la clave para usar *todos* los datasets:

| Fuente | Qué se le exige al modelo |
|---|---|
| Coffee_leaf_diseases (máscara por píxel) | Pintar exactamente hoja, roya y otra afección (BCE + Dice) |
| BRACOL / CoffeeLeaf-CO-v2 (solo recuadros) | Fuera de los recuadros de roya: *no hay roya*. Dentro de cada recuadro: *al menos un píxel es roya* (pérdida MIL, *Multiple Instance Learning*) |
| Todas | Probabilidad de roya de la imagen (BCE) |

Los píxeles sin información (p. ej. el interior de un recuadro) no se penalizan: valor 255 = *ignorar*.

**Pérdida total** = BCE enmascarada + Dice (hoja y roya) + 0,5·MIL + 0,3·BCE de presencia.

**Balance:** cada fuente aporta la misma cantidad de imágenes por época (`WeightedRandomSampler`), para que el dataset con máscara no quede diluido.

**Aumentos de datos:** volteos y transposición (las 8 orientaciones; la hoja no tiene "arriba"), brillo, contraste, tono, desenfoque, ruido y compresión JPEG. Simulan las fotos de celular en campo.

**Optimización:** AdamW, OneCycle (lr máx. 3e-4), precisión mixta FP16, lote 8, 2 000 imágenes por época.

**Selección del modelo:** se guarda la época con mejor promedio de *Dice de roya* y *F1 de presencia* en **validación**. El test no se usa para elegir nada.

El entrenamiento se ejecutó con `scripts/run_training.py` como proceso independiente (registro en `artifacts/logs/training.log`). Para repetirlo:

```
.venv/Scripts/python.exe scripts/run_training.py
```
"""),
code(r"""
print(open(ROOT/'scripts'/'run_training.py', encoding='utf-8').read().split('PLAN = [')[1].split(']')[0])
log = (ROOT/'artifacts'/'logs'/'training.log').read_text(encoding='utf-8').splitlines()
print('\n'.join(l for l in log if '==' in l or '!!' in l))
"""),
md(r"""
## 3. Curvas de entrenamiento
"""),
code(r"""
CK = ROOT/'artifacts'/'checkpoints'
H = {n: pd.DataFrame(json.loads((CK/n/'history.json').read_text())) for n in ['C1_unet_mobilenetv4', 'C2_unet_efficientnet_b0', 'A_clf_efficientnet_b0'] if (CK/n/'history.json').exists()}
fig, ax = plt.subplots(1, 3, figsize=(16, 4))
for n, h in H.items():
    ax[0].plot(h.epoch, h.presence_f1, label=n)
    if 'rust_dice' in h:
        ax[1].plot(h.epoch, h.rust_dice, label=n); ax[2].plot(h.epoch, h.pct_mae, label=n)
ax[0].set_title('F1 de presencia de roya (validación)'); ax[1].set_title('Dice de roya por píxel (validación)'); ax[2].set_title('Error absoluto medio del % de roya (validación)')
for a in ax: a.set_xlabel('época'); a.grid(alpha=.3); a.legend(fontsize=8)
plt.tight_layout(); plt.show()
"""),
md(r"""
## 4. Evaluación en datos que ningún modelo vio

- **Umbral de decisión:** se elige en validación (el que maximiza F1). Luego se aplica tal cual en test y Saposoa.
- En esta comparación todos los segmentadores usan el mismo umbral de píxel (0,5). El umbral final (0,25) se calibra después, solo para el modelo elegido (notebook 03).
- **Para C1/C2** se prueban dos reglas de presencia en validación: (a) la cabeza de clasificación y (b) el % segmentado. Se queda la mejor.
- **Test interno:** imágenes de las mismas fuentes que el entrenamiento, pero nunca vistas, deduplicadas.
- **Saposoa (Perú):** otro país, otra cámara y otro protocolo; **nunca usado en entrenamiento**. Es la prueba más dura y la más cercana a Villa Rica.
"""),
code(r"""
from rustcore.report import evaluate_model
from rustcore.models import RustSegmenter, RustClassifier, count_params
from rustcore.evaluate import latency_ms
cands = [('C1_unet_mobilenetv4', 'seg'), ('C2_unet_efficientnet_b0', 'seg'), ('A_clf_efficientnet_b0', 'cls')]
R = {n: evaluate_model(n, k) for n, k in cands if (CK/n/'best.pt').exists()}
rows = []
for n, r in R.items():
    rows.append({'candidato': n,
                 'umbral': r['umbral'], 'regla': r['regla_presencia'],
                 'test F1': r['test_global']['f1'], 'test Precision': r['test_global']['precision'],
                 'test Recall': r['test_global']['recall'], 'test Especificidad': r['test_global']['especificidad'],
                 'Saposoa F1': r['external_global']['f1'], 'Saposoa Precision': r['external_global']['precision'],
                 'Saposoa Recall': r['external_global']['recall'], 'Saposoa Especificidad': r['external_global']['especificidad'],
                 'Ojo de gallo marcado como roya': r['saposoa_por_clase']['ojo_de_gallo']['marcadas_como_roya'],
                 'Dice roya (CLD)': r.get('pixel_test_CLD', {}).get('dice_roya', np.nan),
                 'Error % (CLD)': r.get('pixel_test_CLD', {}).get('mae_pct', np.nan),
                 'Grado exacto (CLD)': r.get('pixel_test_CLD', {}).get('grado_exactitud', np.nan)})
comp = pd.DataFrame(rows).set_index('candidato')
comp.T
"""),
code(r"""
# Tamaño y velocidad en CPU (referencia de PC; la medición en el formato del celular está en el notebook 04)
import torch
from rustcore.train import load_segmenter, load_classifier
info = []
for n, k in cands:
    if n not in R: continue
    m = load_segmenter(n)[0] if k == 'seg' else load_classifier(n)
    info.append({'candidato': n, 'parámetros (M)': count_params(m), 'CPU ms/imagen (640px, PyTorch)': latency_ms(m, n=10)})
    del m; torch.cuda.empty_cache()
pd.DataFrame(info).set_index('candidato')
"""),
md(r"""
## 5. Decisión

**Criterio, definido antes de ver los resultados:**
1. Debe dar porcentaje y grado (descarta A para esa función).
2. Mayor F1 en **Saposoa**, porque es lo que más se parece al uso real.
3. A igualdad (diferencia < 0,02), mejor Dice de roya y menor error de %.
4. A igualdad, el más liviano.
"""),
code(r"""
seg = comp[comp.regla != 'clasificador'].copy()
best = seg['Saposoa F1'].max()
tied = seg[seg['Saposoa F1'] >= best - 0.02]
winner = tied.sort_values(['Dice roya (CLD)', 'Error % (CLD)'], ascending=[False, True]).index[0]
print('Modelo elegido:', winner)
print(comp.loc[winner, ['test F1', 'Saposoa F1', 'Saposoa Especificidad', 'Dice roya (CLD)', 'Error % (CLD)']])
(ROOT/'artifacts'/'results'/'winner.json').write_text(json.dumps({'winner': winner}))
"""),
md(r"""
La comparación con la línea base **A (clasificador + Grad-CAM)** y el análisis detallado del modelo elegido (por grado, por clase de Saposoa, ejemplos visuales) están en el **notebook 03**.
"""),
]
print(write(cells, "02_entrenamiento_y_comparacion.ipynb"))
