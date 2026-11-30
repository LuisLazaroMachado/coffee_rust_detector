"""Genera notebooks/01_auditoria_datasets_y_decisiones.ipynb (luego se ejecuta con nbclient)."""
import nbformat as nbf
from pathlib import Path

nb = nbf.v4.new_notebook()
md = lambda s: nbf.v4.new_markdown_cell(s.strip())
code = lambda s: nbf.v4.new_code_cell(s.strip())

nb.cells = [
md(r"""
# 01 · Auditoría de datasets y decisiones de diseño

**Proyecto:** Aplicación móvil de detección temprana y evaluación de severidad de la roya del café (*Hemileia vastatrix*) — Los Cafetientíficos, UPC.

**Objetivo de este notebook:** antes de entrenar, revisar con evidencia cada dataset disponible y justificar:

1. qué problema de visión resolvemos (clasificación, detección o segmentación);
2. qué datos usamos, cuáles descartamos y por qué;
3. cómo se calcula el **porcentaje de roya** y el **grado de severidad (0–4)**;
4. cómo evitamos métricas infladas (duplicados y fuga de datos entre train y test).

Cada decisión indica la alternativa descartada. Los notebooks siguientes (02 en adelante) entrenan y comparan modelos.
"""),
md(r"""
## 1. Requisitos que el modelo debe cumplir

Tomados del informe *Trabajo_Final_Grupo01_Luis-Lazaro* y de lo acordado con el equipo:

| Requisito | Qué implica para el modelo |
|---|---|
| Detectar si la hoja tiene roya (RF-03) | Una decisión sí/no con una confianza |
| "No concluyente" si no hay evidencia (RF-04) | La confianza debe ser calibrable con un umbral |
| Mostrar **dónde** está la roya (mapa de calor o recuadros) | El modelo debe localizar, no solo clasificar |
| Grado 0–4 **y porcentaje** de área afectada (RF-05) | Hay que medir el área de lesión frente al área de hoja |
| Offline en Android, < 2 s (RNF-01 a RNF-03) | Modelo ligero, exportable a LiteRT (TFLite) |
| Otras enfermedades: opcional | Si se detectan, nunca se confunden con roya |
"""),
code(r"""
import os, glob, csv, hashlib, collections
from pathlib import Path
import numpy as np, pandas as pd
from PIL import Image
import matplotlib.pyplot as plt

ROOT = Path('..').resolve()          # carpeta coffee_rust_detector/
print('Raíz del proyecto:', ROOT)
"""),
md(r"""
## 2. Inventario de los cuatro datasets
"""),
code(r"""
def count_imgs(p):
    return sum(1 for f in Path(p).rglob('*') if f.suffix.lower() in ('.jpg', '.jpeg', '.png') and 'masks' not in f.parts)

inv = pd.DataFrame([
    ['Coffee_leaf_diseases', count_imgs(ROOT/'Coffee_leaf_diseases'/'coffee-leaf-diseases'), 'miner, rust, phoma, sana (CSV multietiqueta) + máscaras por píxel', 'Brasil (derivado de BRACOL)', 'Imagen + máscara PNG'],
    ['CoffeeLeaf-CO-v2', count_imgs(ROOT/'CoffeeLeaf-CO-v2'), 'roya, coco, minador + fondos sanos', 'Colombia (Socorro) + Brasil (Silva et al.)', 'YOLO (recuadros)'],
    ['BRACOL Original', count_imgs(ROOT/'BRACOL_for_YOLO_Detection'/'BRACOL-ORIGINAL-ANNOTATIONS'), 'Cercospora, Miner, Phoma, Rust', 'Brasil', 'YOLO (recuadros)'],
    ['BRACOL Reviewed', count_imgs(ROOT/'BRACOL_for_YOLO_Detection'/'BRACOL_REVIEWED_ANNOTATIONS'), 'Cercospora, Miner, Phoma, Rust', 'Brasil', 'YOLO (recuadros)'],
    ['Saposoa (Perú)', count_imgs(ROOT/'Coffee_leaf_dataset_by_phytosanitary_class'), 'Sanas, Roya, Ojo de gallo', 'Perú (San Martín)', 'Carpetas por clase'],
], columns=['Dataset', 'Imágenes', 'Clases', 'Origen', 'Formato'])
inv
"""),
md(r"""
## 3. ¿Las máscaras de Coffee_leaf_diseases sirven para medir el porcentaje de roya?

El grado de severidad SENASA se define por **% de superficie foliar afectada**. Medir ese porcentaje exige saber, píxel por píxel, qué es hoja y qué es lesión. Solo un dataset trae esa información: las máscaras de Coffee_leaf_diseases, con colores definidos en `mask_colors.csv`.

Verificamos tres cosas:
- que cada píxel de la máscara tenga uno de los 5 colores definidos (máscara limpia);
- que las hojas etiquetadas "con roya" tengan píxeles de roya, y las "sin roya" no;
- que la máscara tenga el mismo tamaño que la imagen.
"""),
code(r"""
CLD = ROOT/'Coffee_leaf_diseases'
colors = pd.read_csv(CLD/'mask_colors.csv', index_col=0, encoding='utf-8-sig')
COL = {k: tuple(int(colors.loc[c, k]) for c in ('red', 'green', 'blue')) for k in colors.columns}
print(COL)

labels = {}
for split in ('train', 'test'):
    for r in pd.read_csv(CLD/f'{split}_classes.csv').itertuples():
        labels[(split, str(r.id))] = dict(miner=r.miner, rust=r.rust, phoma=r.phoma)

rows = []
for split in ('train', 'test'):
    for mp in sorted((CLD/'coffee-leaf-diseases'/split/'masks').glob('*.png')):
        i = mp.stem
        m = np.asarray(Image.open(mp).convert('RGB')).reshape(-1, 3)
        cnt = {k: int(np.all(m == c, axis=1).sum()) for k, c in COL.items()}
        hoja = cnt['leaf'] + cnt['rust'] + cnt['miner'] + cnt['phoma']
        img = CLD/'coffee-leaf-diseases'/split/'images'/f'{i}.jpg'
        rows.append(dict(split=split, id=i, **{f'lbl_{k}': v for k, v in labels[(split, i)].items()},
                         pct_roya=100*cnt['rust']/hoja if hoja else 0.0,
                         pct_otras=100*(cnt['miner']+cnt['phoma'])/hoja if hoja else 0.0,
                         sin_color=1 - sum(cnt.values())/len(m),
                         mismo_tamano=Image.open(img).size == Image.open(mp).size))
masks = pd.DataFrame(rows)
print('Píxeles con color no definido (máx.):', f"{masks.sin_color.max():.5f}")
print('Máscara del mismo tamaño que la imagen:', masks.mismo_tamano.all())
print('Hojas "con roya" sin píxeles de roya:', ((masks.lbl_rust == 1) & (masks.pct_roya == 0)).sum())
print('Hojas "sin roya" con >0.1 % de roya:', ((masks.lbl_rust == 0) & (masks.pct_roya > 0.1)).sum())
masks.groupby(['split', 'lbl_rust']).pct_roya.describe().round(2)
"""),
md(r"""
**Resultado:** las máscaras son limpias y coherentes con las etiquetas del CSV. Esto permite **entrenar un modelo de segmentación** que aprenda a pintar los píxeles de roya y de hoja. Con eso, el porcentaje de roya se *mide* y no se adivina.
"""),
md(r"""
## 4. Escala de severidad del equipo

**Punto de partida, SENASA (2012):** Grado 0 = sin síntomas, 1 = 1–5 %, 2 = 6–20 %, 3 = 21–50 %, 4 = > 50 %.

**Escala adoptada por el equipo** (5 niveles):

| Nivel | % de hoja con roya | Semáforo | Estado de la hoja para el agricultor |
|---|---|---|---|
| 0 | sin roya (< 0,1 %) | ⚪ | Hoja sana |
| 1 | ≤ 5 % | 🟢 | Recuperable: la hoja sigue funcionando |
| 2 | 5 – 10 % | 🟡 | Atención: conviene actuar pronto |
| 3 | 10 – 20 % | 🟠 | En riesgo |
| 4 | ≥ 20 % | 🔴 | Crítico: la hoja probablemente se perderá |

**Por qué esta escala y no la original de SENASA:**
1. Conserva los **dos cortes oficiales de SENASA (5 % y 20 %)**.
2. Divide el tramo 5–20 % en dos (5–10 y 10–20) para dar más detalle donde está la mayoría de los casos reales (ver el histograma).
3. Agrupa todo lo que supera 20 % en un solo nivel máximo, por dos razones: (a) desde ahí la hoja está en riesgo de perderse (Cenicafé, Avance Técnico 498: con más de 30 % de la hoja afectada "puede ocurrir su caída"); (b) **no hay datos** para distinguir 21–50 % de > 50 %: ninguna hoja de los datasets con máscara supera el 31 %.

El **nivel se calcula a partir del porcentaje**; el modelo no lo predice por separado. Así, nivel y porcentaje nunca se contradicen.

**Regla de presentación en la app:** si el modelo confirma roya en la hoja, se muestra como mínimo **nivel 1 (leve)**, aunque el área medida sea muy pequeña. Mostrar "ROYA" junto a "nivel 0 = sin roya" sería contradictorio.
"""),
code(r"""
def grado(p):
    return 0 if p < 0.1 else 1 if p <= 5 else 2 if p <= 10 else 3 if p < 20 else 4

masks['nivel'] = masks.pct_roya.apply(grado)
dist = pd.crosstab(masks.nivel, masks.split)
display(dist)
ax = masks[masks.lbl_rust == 1].pct_roya.plot.hist(bins=40, figsize=(7, 3), title='% de roya en hojas con roya (máscaras)')
for b in (5, 10, 20): ax.axvline(b, color='k', ls='--', lw=.8)
ax.set_xlabel('% de la hoja con roya'); plt.show()
"""),
md(r"""
**Limitación honesta:** casi todas las hojas con roya están en los niveles 1–2. Hay pocas en el nivel 3 y muy pocas en el nivel 4. Consecuencias:

- El porcentaje se mide bien en el rango con datos (0–20 %). Por encima, el modelo extrapola.
- El F1 de los niveles 3–4 se reporta con su número real de fotos (pocas). Si no hay fotos, se dice "sin muestra suficiente"; no se inventa.
- Para completarlos se necesitan hojas muy afectadas con el área marcada por una persona: fotos de campo en Villa Rica o corrección manual de fotos de Saposoa.
"""),
md(r"""
## 5. Duplicados entre datasets (fuga de datos)

Si una misma foto está en *train* de un dataset y en *test* de otro, el modelo "ya la vio". Las métricas saldrían falsamente altas. Revisamos:
- **duplicados exactos**: mismo archivo byte a byte (MD5);
- **casi duplicados**: misma foto redimensionada o recomprimida (hash perceptual pHash, distancia ≤ 4).
"""),
code(r"""
import imagehash

def fuente(p):
    rel = p.relative_to(ROOT).parts
    if rel[0] == 'BRACOL_for_YOLO_Detection':
        return 'BRACOL Original' if 'ORIGINAL' in rel[1] else 'BRACOL Reviewed'
    return {'Coffee_leaf_diseases': 'Coffee_leaf_diseases', 'CoffeeLeaf-CO-v2': 'CoffeeLeaf-CO-v2',
            'Coffee_leaf_dataset_by_phytosanitary_class': 'Saposoa'}[rel[0]]

def split_de(p):
    for s in ('train', 'valid', 'val', 'test'):
        if s in p.parts: return 'val' if s == 'valid' else s
    return '-'

DATASETS = ['Coffee_leaf_diseases', 'CoffeeLeaf-CO-v2', 'BRACOL_for_YOLO_Detection', 'Coffee_leaf_dataset_by_phytosanitary_class']
files = [f for d in DATASETS for f in (ROOT/d).rglob('*') if f.suffix.lower() in ('.jpg', '.jpeg', '.png') and 'masks' not in f.parts]
recs, corruptas = [], []
for f in files:
    try:
        im = Image.open(f); im.draft('RGB', (256, 256)); im.load()
    except Exception as e:
        corruptas.append((str(f.relative_to(ROOT)), str(e))); continue
    recs.append(dict(path=str(f.relative_to(ROOT)), fuente=fuente(f), split=split_de(f),
                     md5=hashlib.md5(f.read_bytes()).hexdigest(), phash=imagehash.phash(im.convert('RGB'))))
H = pd.DataFrame(recs)
print('Imágenes revisadas:', len(H))
print('Imágenes dañadas (se excluyen de todo el proyecto):', corruptas)
print('Saposoa por clase:', H[H.fuente == 'Saposoa'].path.str.split(os.sep).str[1].value_counts().to_dict())

ex = H[H.duplicated('md5', keep=False)]
grupos = ex.groupby('md5').agg(fuentes=('fuente', lambda s: ' + '.join(sorted(set(s)))),
                              splits=('split', lambda s: ','.join(sorted(set(s)))))
print('Grupos con duplicados exactos:', len(grupos))
grupos.value_counts().head(10)
"""),
code(r"""
# Casi duplicados entre fuentes distintas (pHash, distancia de Hamming <= 4)
bits = np.array([np.asarray(h.hash, dtype=bool).ravel() for h in H.phash])
fuentes = H.fuente.values
pares = collections.Counter()
for i in range(len(H)):
    d = (bits[i+1:] != bits[i]).sum(1)
    for j in np.nonzero(d <= 4)[0] + i + 1:
        if fuentes[i] != fuentes[j]:
            pares[tuple(sorted((fuentes[i], fuentes[j])))] += 1
pd.Series(pares, name='pares casi duplicados').sort_values(ascending=False)
"""),
md(r"""
**Resultado:**
- *BRACOL Original* está prácticamente contenido en *BRACOL Reviewed* (la versión revisada del mismo dataset).
- *Coffee_leaf_diseases* comparte cientos de imágenes con BRACOL. Es el mismo origen brasileño (BRACOL) y algunas fotos caen en *test* de uno y en *train* del otro.
- *CoffeeLeaf-CO-v2* y *Saposoa* no comparten imágenes con nadie.

**Ajuste para Saposoa:** con distancia pHash ≤ 4 aparecen "duplicados" dentro de Saposoa que en realidad son hojas distintas (p. ej. `Roya 1270` y `Sana 114`). Sus fotos tienen la misma composición: una hoja centrada sobre fondo uniforme. Por eso en Saposoa solo cuentan los duplicados exactos (MD5). Como Saposoa no se usa para entrenar, esto no introduce fuga. El único par cruzado CLD–Saposoa que muestra la tabla anterior es de ese mismo tipo (falsa coincidencia).

**Regla aplicada:** desde el notebook 02, toda imagen se identifica por su hash. Una foto y sus duplicados siempre caen en el mismo split, y **el conjunto de test nunca contiene una imagen vista en entrenamiento**.
"""),
md(r"""
## 6. Decisión 1 · Tipo de problema de visión

| Opción | ¿Da presencia? | ¿Da ubicación? | ¿Da % medido? | Veredicto |
|---|---|---|---|---|
| **A. Clasificador + Grad-CAM** (p. ej. EfficientNet) | Sí | Aproximada (mapa de atención) | No: Grad-CAM muestra *dónde mira* el modelo, no cuánta lesión hay | Se entrena como **línea base**; descartado para el % |
| **B. Detección de objetos** (recuadros tipo YOLO) | Sí | Sí, recuadros | Mal: un recuadro incluye tejido sano, así que sobreestima el área | Descartado como modelo principal |
| **C. Segmentación semántica** (hoja + roya por píxel) | Sí (hay píxeles de roya o no) | Sí: el mapa de probabilidad es el **mapa de calor**, y los recuadros salen de las manchas | **Sí**: % = píxeles de roya / píxeles de hoja | **Elegida como modelo principal** |

Con la opción C, un solo modelo da en la app el mapa de calor, los recuadros alrededor de cada mancha, el porcentaje y el grado. El notebook 02 compara A, B y C con métricas reales y confirma o corrige esta elección (el informe pide comparar al menos 3 arquitecturas, OE1-I2).
"""),
md(r"""
## 7. Decisión 2 · Uso de cada dataset

| Dataset | Uso | Motivo |
|---|---|---|
| **Coffee_leaf_diseases** | **Entrenamiento y prueba del segmentador** (hoja, roya y "otra afección" = minador + phoma) | Es el único con máscaras por píxel, que permiten medir el % |
| **BRACOL Reviewed** | Entrenamiento del clasificador base y prueba de presencia, **quitando los duplicados** de Coffee_leaf_diseases | Más fotos de roya y de otras enfermedades (Cercospora, minador, phoma) |
| **BRACOL Original** | **Descartado** | Es una versión anterior y peor anotada del mismo dataset. Usar ambos duplicaría imágenes |
| **CoffeeLeaf-CO-v2** | **Entrenamiento** con su split *train* (presencia y ubicación de roya); **prueba** con su split *test*. Coco y minador se agrupan como "otra afección" | Fotos de campo reales de otro país (Colombia): dan diversidad de luz, fondo y cámara. Solo trae recuadros, así que no enseña el %, pero sí a encontrar roya |
| **Saposoa (Perú)** | **Prueba externa principal**, nunca usada para entrenar: sana vs roya vs ojo de gallo | Lo más parecido a Villa Rica. Ojo de gallo es la confusión que el informe teme (R_Tec_007) |

**Por qué Saposoa no se usa para entrenar:** si se entrena con todo, no queda ningún dato independiente para demostrar que el modelo funciona fuera de sus fuentes de entrenamiento. Saposoa es de otro país, otra cámara y otro protocolo, por eso es la prueba más honesta. Si el desempeño en Perú resultara bajo, se documentaría y se evaluaría incorporarlo con un split separado, como decisión explícita.

**Por qué CoffeeLeaf-CO-v2 sí se usa para entrenar:** en la primera versión de este análisis se pensó solo como prueba externa. Se cambió porque ya trae una partición train/val/test estratificada (semilla 42), así que se puede entrenar con su *train* y medir en su *test* sin fuga, y porque es el único con fotos de campo reales de roya fuera de Brasil.

**Archivos excluidos:** las imágenes dañadas detectadas en la sección 5 (p. ej. `Roya 752.jpg` de Saposoa) se excluyen de todo el proyecto.
"""),
md(r"""
## 8. Decisión 3 · Tecnología (con lo que se descartó)

| Tema | Elegido | Descartado y por qué |
|---|---|---|
| Framework de entrenamiento | **PyTorch** (con CUDA) | TensorFlow 2.21: en Windows nativo no usa la GPU desde la versión 2.11 (se verificó en este equipo: `GPUs: []`). Entrenar en CPU sería mucho más lento |
| Modelos | **segmentation-models-pytorch + timm** (encoders preentrenados modernos) | Escribir arquitecturas a mano: más errores y nada que ganar |
| Ejecución en el teléfono | **LiteRT** (nuevo nombre de TensorFlow Lite), modelo `.tflite` cuantizado | Inferencia en la nube: incumple el modo offline (RNF-01) |
| Ruta de exportación | PyTorch → ONNX → LiteRT (`.tflite`), validando que las salidas coincidan | Se documenta en el notebook de exportación |
| Hardware | RTX 3070 (8 GB) local | Colab/Kaggle: solo si falta memoria |

Las versiones exactas instaladas quedan registradas en la celda siguiente.
"""),
code(r"""
import importlib, sys
print('Python', sys.version.split()[0])
for pkg in ('torch', 'torchvision', 'timm', 'segmentation_models_pytorch', 'albumentations', 'cv2', 'sklearn', 'onnx'):
    try:
        m = importlib.import_module(pkg); print(f'{pkg:28s}', getattr(m, '__version__', '?'))
    except Exception as e:
        print(f'{pkg:28s} no instalado ({e.__class__.__name__})')
import torch
print('GPU:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'no disponible')
"""),
md(r"""
## 9. Resumen

- El modelo principal será un **segmentador semántico** (hoja / roya / otra afección). Da presencia, mapa de calor, recuadros, porcentaje y grado.
- El grado se **calcula** desde el porcentaje con la escala del equipo (sección 4).
- Datos: se entrena con Coffee_leaf_diseases (máscaras), BRACOL Reviewed deduplicado y el *train* de CoffeeLeaf-CO-v2. Se descarta BRACOL Original. Saposoa se reserva como **prueba externa** que el modelo nunca ve.
- Toda partición se hace por hash para que el test nunca contenga fotos vistas en entrenamiento.
- Limitación conocida: faltan hojas de grado 3–4 con máscara. Se reportará así.

**Siguiente:** `02_entrenamiento_y_comparacion.ipynb`.
"""),
]
nb.metadata['kernelspec'] = {'name': 'python3', 'display_name': 'Python 3 (.venv)', 'language': 'python'}
out = Path(__file__).with_name('01_auditoria_datasets_y_decisiones.ipynb')
nbf.write(nb, out)
print('escrito', out)
