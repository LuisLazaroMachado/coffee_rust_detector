"""Genera notebooks/04_exportacion_litert_y_prueba_final.ipynb."""
from nbtools import SETUP, code, md, write

cells = [
md(r"""
# 04 · Exportación al celular (LiteRT) y prueba final

**Objetivo:** convertir el modelo final en un archivo `.tflite` que la app RoyaScan ejecute **sin internet**, y demostrar con fotos reales que:
1. el `.tflite` da **los mismos resultados** que el modelo de PyTorch;
2. el flujo completo (foto → preparación → modelo → estado, %, nivel, confianza, enfermedades, mapa de calor, recuadros) funciona;
3. el tiempo cabe en la meta de **< 2 s** (RNF-03).

**Modelo final:** una sola red con tres salidas:
- **máscaras por píxel** (hoja, roya, otra afección);
- **probabilidad de roya** (cabeza original de C1, validada);
- **probabilidades de minador, phoma y ojo de gallo** (cabeza de enfermedades).

### Decisiones técnicas de la exportación

| Paso | Elegido | Descartado y por qué |
|---|---|---|
| Formato en el celular | **LiteRT (.tflite)**, el motor de Google para IA en el dispositivo (antes TensorFlow Lite) | ONNX Runtime Mobile: funciona, pero el soporte en Flutter está menos maduro |
| Conversión | PyTorch → **ONNX** → **onnxsim** (simplificación) → **onnx2tf** → `.tflite` | Conversión directa PyTorch→LiteRT (litert-torch): solo funciona en Linux, y el equipo trabaja en Windows |
| Simplificación ONNX | **Obligatoria** | Sin ella, los `Resize` del decoder U-Net calculan su tamaño en tiempo de ejecución y onnx2tf los traduce mal (*"shapes [1,3,3,C] and [1,42,42,C] are not broadcastable"*). Se reprodujo con los tres encoders: el problema está en el decoder |
| Precisión numérica | **float32** (resultado idéntico a PyTorch) | **int8 de rango dinámico** (11,6 MB): en el CPU de la PC tardó ~36 s por foto frente a ~0,6 s de float32, porque sus operaciones "híbridas" no usan el acelerador XNNPACK. **float16**: el intérprete de CPU rechaza sus entradas fp16; solo correría con delegado de GPU |

Las pruebas usan el intérprete oficial **LiteRT** (`ai_edge_litert`), el mismo motor que usa la app. Las mediciones de velocidad corren en un proceso aparte, para que un fallo de la librería nativa no detenga el notebook.
"""),
SETUP,
code(r"""
import time, torch, cv2, shutil, subprocess
from rustcore import export as E, CACHE, IMG_SIZE
from rustcore.train import splits, CKPT
from rustcore.final_model import load_final, final_config
from rustcore.report import evaluate_model
from rustcore.data import imread_rgb, letterbox
from rustcore.dataset import normalize
from rustcore.postprocess import analyze, overlay, OTRA_PCT
from rustcore.severity import grado, GRADOS, ESTADO_HOJA, INFO_PLANTA, MIN_PCT
from rustcore.diseases import ENFERMEDADES
OUT = ROOT/'artifacts'/'export'
cfg = final_config()
R = evaluate_model(cfg['segmentador'], 'seg', rust_t=cfg['umbral_pixel_roya'], out_name='FINAL')
H = json.loads((CKPT/'D_cabeza_enfermedades'/'metrics.json').read_text())
model, _ = load_final('cpu')
print('Modelo a exportar:', cfg['segmentador'], '+ cabeza de enfermedades · umbral de píxel de roya:', cfg['umbral_pixel_roya'])
"""),
md(r"""
## 1. Conversión
"""),
code(r"""
t0 = time.time()
onnx_path = E.to_onnx(model, OUT/'work'/'roya.onnx')
files = E.onnx_to_tflite(onnx_path, OUT/'work'/'tflite')
assert not model.training, 'el modelo de referencia debe quedar en modo evaluación'
print(f'Conversión en {time.time()-t0:.0f} s')
for n, f in sorted(files.items()): print(f'  {n:40s} {f.stat().st_size/1e6:6.1f} MB')
"""),
md(r"""
## 2. ¿El `.tflite` da lo mismo que PyTorch? (60 fotos reales)

Se comparan la probabilidad de roya, el % de roya, el nivel, el acuerdo píxel a píxel y las probabilidades de enfermedades.
"""),
code(r"""
from ai_edge_litert.interpreter import Interpreter
idx = pd.read_csv(ROOT/'artifacts'/'index'/'index.csv')
_, _, te, ex = splits(idx)
muestra = pd.concat([te.sample(30, random_state=1), ex.sample(30, random_state=1)])
RT = cfg['umbral_pixel_roya']
def pct_de(P):
    hoja, roya = P[..., 0] > 0.5, P[..., 1] > RT
    return 100 * roya.sum() / max((hoja | roya).sum(), 1)
elegido = next(n for n in files if 'float32' in n)
IT = Interpreter(model_path=str(files[elegido]), num_threads=4); IT.allocate_tensors()
def correr(x):
    IT.set_tensor(IT.get_input_details()[0]['index'], x.transpose(0, 2, 3, 1).astype(np.float32)); IT.invoke()
    return E.split_outputs({o['name']: IT.get_tensor(o['index']).copy() for o in IT.get_output_details()})
filas = []
for key in muestra.key:
    img = cv2.cvtColor(cv2.imread(str(CACHE/f'{key}.jpg')), cv2.COLOR_BGR2RGB)
    x = normalize(img)[None]
    with torch.no_grad():
        s, c, e = model(torch.from_numpy(x))
    Pt = s[0].numpy().transpose(1, 2, 0)
    seg, roya, enf = correr(x)
    filas.append(dict(dif_prob_roya=abs(float(roya[0, 0]) - float(c[0, 0])), dif_pct=abs(pct_de(seg[0]) - pct_de(Pt)),
                      acuerdo_pixeles_roya=((seg[0][..., 1] > RT) == (Pt[..., 1] > RT)).mean(),
                      mismo_nivel=grado(pct_de(seg[0])) == grado(pct_de(Pt)),
                      dif_prob_enfermedades=float(np.abs(enf[0] - e[0].numpy()).max())))
par = pd.DataFrame(filas).agg(['mean', 'max']).T
par
"""),
md(r"""
## 3. Velocidad

Medida en el CPU de la PC con 4 y 2 hilos, como referencia. La medición definitiva se hace en el celular de prueba (RNF-03). Como orientación, un celular de gama media-baja suele ser entre 2 y 4 veces más lento que el CPU de esta PC. Por eso la app activará el **delegado de GPU de LiteRT** cuando el celular lo soporte, y usará el CPU con 4 hilos como respaldo.
"""),
code(r"""
vel = []
for n, f in files.items():
    if 'float16' in n:
        continue
    for hilos in (4, 2):
        reps = 1 if 'dynamic' in n else 15
        r = subprocess.run([sys.executable, str(ROOT/'scripts'/'bench_tflite.py'), str(f), str(hilos), str(reps)],
                           capture_output=True, text=True, timeout=900)
        ms = json.loads(r.stdout.strip().splitlines()[-1])['ms'] if r.returncode == 0 else float('nan')
        vel.append(dict(variante=n, hilos=hilos, ms=ms, MB=f.stat().st_size / 1e6))
vel = pd.DataFrame(vel); vel
"""),
md(r"""
## 4. Archivo para la app y contrato modelo ↔ app

Se verifica que la float32 cumpla: diferencia media del % < 0,5 puntos, mismo nivel en ≥ 95 % de las fotos, acuerdo de píxeles ≥ 99 % y < 2 s por foto en CPU. La int8 dinámica queda descartada por velocidad (tabla anterior).
"""),
code(r"""
ms4 = vel[(vel.variante == elegido) & (vel.hilos == 4)].ms.iloc[0]
cumple = (par.loc['dif_pct', 'mean'] < 0.5) and (par.loc['mismo_nivel', 'mean'] >= 0.95) and (par.loc['acuerdo_pixeles_roya', 'mean'] >= 0.99) and (ms4 < 2000)
assert cumple, f'la variante {elegido} no cumple los criterios'
final = OUT/'roya_segmenter.tflite'
shutil.copy(files[elegido], final)
lo, hi = R['banda_no_concluyente']
card = {
  'app': 'RoyaScan', 'modelo': cfg['segmentador'] + ' + cabeza de enfermedades', 'variante_tflite': elegido,
  'entrada': {'forma': [1, IMG_SIZE, IMG_SIZE, 3], 'formato': 'NHWC float32, RGB',
              'preparacion': 'letterbox: escalar el lado mayor a 640 conservando proporción, centrar y rellenar con negro (0)',
              'normalizacion': {'media': [0.485, 0.456, 0.406], 'desv': [0.229, 0.224, 0.225], 'nota': 'pixel/255, luego (x-media)/desv'}},
  'salidas': {'seg_prob': {'forma': [1, IMG_SIZE, IMG_SIZE, 3], 'canales': ['hoja', 'roya', 'otra_afeccion']},
              'roya_prob': {'forma': [1, 1]},
              'enfermedad_prob': {'forma': [1, 3], 'orden': ENFERMEDADES},
              'nota': 'onnx2tf puede renombrar las salidas: identificarlas por su forma'},
  'decision_roya': {'umbral_presencia': R['umbral'], 'no_concluyente_entre': [lo, hi],
                    'umbral_pixel_hoja': 0.5, 'umbral_pixel_roya': RT, 'porcentaje': '100 * pixeles_roya / pixeles_hoja (roya cuenta como hoja)',
                    'rango_porcentaje': {'bajo': 'umbral de píxel roya + 0.25', 'alto': 'umbral de píxel roya - 0.15'},
                    'confianza_nivel': 'fracción del rango [bajo, alto] que cae dentro del nivel asignado'},
  'escala': {str(k): {'nombre': v[0], 'rango': v[1], 'semaforo': v[2], 'estado_hoja': ESTADO_HOJA[k]} for k, v in GRADOS.items()},
  'escala_cortes': {'sin_roya_si_pct_menor_a': MIN_PCT, 'nivel1_hasta': 5, 'nivel2_hasta': 10, 'nivel3_menor_a': 20},
  'enfermedades': {'umbrales': H['umbral'], 'temperaturas': H['temperaturas'],
                   'aviso_otra_afeccion': f'si no hay roya ni enfermedad sobre su umbral y el canal otra_afeccion cubre >= {OTRA_PCT} % de la hoja'},
  'info_planta': INFO_PLANTA,
  'reglas_presentacion': ['Si el estado es roya, nivel = max(1, nivel(%))',
                          'Mapa de calor y recuadros de roya solo si el estado es roya',
                          'Recuadros: componentes conexas de la máscara de roya con área >= 6 px (en 640x640)',
                          'No concluyente: 1er intento pedir otra foto; 2do intento mostrar resultado con aviso de confianza baja y número de soporte',
                          'Otras enfermedades: mostrar solo las que superan su umbral, con su probabilidad'],
  'metricas_resumen': {'test_f1': R['test_global']['f1'], 'saposoa_f1': R['external_global']['f1'],
                       'saposoa_especificidad': R['external_global']['especificidad'], 'error_pct_medio': R['pixel_test_CLD']['mae_pct'],
                       'f1_por_nivel': {k: v['f1'] for k, v in R['f1_por_nivel_test_CLD'].items()},
                       'enfermedades_f1': {k: v['f1'] for k, v in H['prueba'].items()}},
}
E.write_manifest(OUT, card)
(OUT/'parity.json').write_text(json.dumps({'variante': elegido, 'ms_cpu_4hilos': float(ms4), 'mb': float(final.stat().st_size / 1e6),
                                           'dif_pct_media': float(par.loc['dif_pct', 'mean']), 'mismo_grado': float(par.loc['mismo_nivel', 'mean'])}))
print('Archivo para la app:', final.name, f'({final.stat().st_size/1e6:.1f} MB) · {ms4:.0f} ms en CPU (4 hilos)')
"""),
md(r"""
## 5. Prueba final de punta a punta con fotos originales

Se simula exactamente lo que hará la app: se toma la **foto original** (JPEG de 3056×3056 de Saposoa, sin la caché de entrenamiento), se prepara, se ejecuta el `.tflite`, se calculan estado, %, rango, nivel, confianza, enfermedades, recuadros y mapa de calor, y se mide cada etapa.
"""),
code(r"""
UE = H['umbral']
def app_pipeline(path):
    t0 = time.perf_counter()
    img = imread_rgb(Path(path), reduce=4)
    lb, _ = letterbox(img, IMG_SIZE)
    x = normalize(lb)[None]
    t1 = time.perf_counter()
    seg, roya, enf = correr(x)
    t2 = time.perf_counter()
    r = analyze(seg[0][..., 0], seg[0][..., 1], float(roya[0, 0]), t_low=lo, t_high=hi, rust_t=RT, p_otra=seg[0][..., 2],
                enfermedades=dict(zip(ENFERMEDADES, enf[0].tolist())), umbrales_enf=UE)
    t3 = time.perf_counter()
    r['tiempos_ms'] = dict(preparacion=(t1-t0)*1000, modelo=(t2-t1)*1000, postproceso=(t3-t2)*1000, total=(t3-t0)*1000)
    return lb, r

def titulo(r):
    if r['estado'] == 'roya':
        t = f"ROYA {r['p_roya']:.0%} · {r['pct_roya']:.1f} %\nNivel {r['nivel']} {r['semaforo']} ({r['confianza_nivel']:.0%})"
    elif r['estado'] == 'sin_roya':
        t = f"SIN ROYA (roya {r['p_roya']:.0%})"
    else:
        t = f"NO CONCLUYENTE (roya {r['p_roya']:.0%})"
    if r['enfermedades_visibles']:
        t += '\n' + ' · '.join(f"{k.replace('_', ' ')} {v:.0%}" for k, v in r['enfermedades_visibles'].items())
    elif r['aviso_otra_afeccion']:
        t += '\nposible otra afección'
    return t + f"\n{r['tiempos_ms']['total']:.0f} ms"

SAP = ROOT/'Coffee_leaf_dataset_by_phytosanitary_class'
fotos = [sorted((SAP/c).glob('*.jpg'))[i] for c, i in (('Roya', 10), ('Roya', 200), ('Roya', 333), ('Sanas', 50), ('Ojo_Gallo', 77), ('Ojo_Gallo', 300))]
fig, ax = plt.subplots(2, len(fotos), figsize=(3.5*len(fotos), 8))
tiempos = []
for j, f in enumerate(fotos):
    lb, r = app_pipeline(f); tiempos.append(r['tiempos_ms'])
    ax[0, j].imshow(lb); ax[0, j].set_title(f'{f.parent.name}/{f.name}', fontsize=8)
    ax[1, j].imshow(overlay(lb, r['heatmap'], r['boxes'])); ax[1, j].set_title(titulo(r), fontsize=8)
    for a in ax[:, j]: a.axis('off')
plt.tight_layout(); plt.show()
pd.DataFrame(tiempos).describe().loc[['mean', 'max']]
"""),
md(r"""
## 6. Entregables para la app

- `artifacts/export/roya_segmenter.tflite`: el modelo que va dentro de la app (carpeta `assets/`).
- `artifacts/export/model_card.json`: contrato entre el modelo y la app (entrada, normalización, salidas, umbrales, banda "no concluyente", escala, enfermedades y reglas de presentación). La app debe seguirlo al pie de la letra para obtener los mismos resultados que este notebook.
"""),
]
print(write(cells, "04_exportacion_litert_y_prueba_final.ipynb"))
