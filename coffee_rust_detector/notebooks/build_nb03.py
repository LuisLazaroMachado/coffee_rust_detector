"""Genera notebooks/03_evaluacion_modelo_final_y_ejemplos.ipynb."""
from nbtools import SETUP, code, md, write

cells = [
md(r"""
# 03 · Evaluación del modelo final y ejemplos

Este notebook responde, con datos que el modelo **nunca vio**:
1. ¿Cumple las metas del informe (OE4-I1: F1 ≥ 70 %, Precision ≥ 70 %, especificidad ≥ 75 %)?
2. ¿Qué tan bien mide el **porcentaje** y asigna el **nivel 0–4**? (**F1 por nivel**, sección 8.1 del informe)
3. ¿Confunde la roya con el **ojo de gallo** (riesgo R_Tec_007)?
4. ¿Reconoce **otras enfermedades** (minador, phoma, ojo de gallo) y con qué confianza?
5. ¿Cómo se ve lo que mostrará la app, incluidos los errores?
6. ¿Qué se pierde con la línea base clasificador + Grad-CAM?
"""),
SETUP,
code(r"""
import torch, cv2
from rustcore.report import evaluate_model
from rustcore.train import load_classifier, splits, gradcam, DEV, CKPT
from rustcore.final_model import load_final, final_config
from rustcore.dataset import normalize
from rustcore.postprocess import analyze, overlay
from rustcore.severity import grado, GRADOS, ESTADO_HOJA
from rustcore.diseases import ENFERMEDADES
from rustcore import CACHE
RES = ROOT/'artifacts'/'results'
cfg = final_config()
dec = json.loads((CKPT/'C1b_ajuste_graves'/'decision.json').read_text())
print('Segmentador elegido en el notebook 02:', cfg['segmentador'])
"""),
md(r"""
## 1. Ajustes finales decididos en validación

Después de elegir C1 (notebook 02), se probaron dos mejoras para los niveles altos, donde el modelo **subestima el %**. Todo se decidió en **validación**:

| Mejora probada | Resultado en validación | Decisión |
|---|---|---|
| **Umbral de píxel de roya** (0,20 a 0,50): con qué probabilidad un píxel cuenta como roya | Con 0,25 el F1 macro de niveles 0–3 sube frente a 0,50 | ✅ Se adopta 0,25 |
| **Ajuste corto del modelo** dando 6 veces más peso a las hojas con ≥ 5 % de roya (8 épocas) | Empeoró en todas las épocas | ❌ Descartado; se mantiene C1 original |
"""),
code(r"""
r0 = dec['C1_original']
print('C1 original · F1 macro de niveles 0–3 en validación por umbral de píxel:')
print(pd.Series(r0['f1_por_umbral']).round(3).to_string())
print('\nAjuste para hojas graves · F1 macro por época:', [round(h['f1_macro_niveles_0_3'], 3) for h in dec['historial_ajuste']])
print('\nElegido:', dec['elegido'], '· umbral de píxel:', cfg['umbral_pixel_roya'])
"""),
code(r"""
R = evaluate_model(cfg['segmentador'], 'seg', rust_t=cfg['umbral_pixel_roya'], out_name='FINAL')
print('Regla de presencia:', R['regla_presencia'], '| umbral de presencia:', round(R['umbral'], 2))
"""),
md(r"""
## 2. Metas del informe vs. resultados (detección de roya)
"""),
code(r"""
metas = [('F1 (detección de roya)', 'f1', 0.70), ('Precision', 'precision', 0.70), ('Especificidad', 'especificidad', 0.75), ('Recall', 'recall', None), ('AUC', 'auc', None)]
rows = []
for nombre, k, meta in metas:
    rows.append({'métrica': nombre, 'meta del informe': meta if meta else '—',
                 'test interno': R['test_global'][k], 'Saposoa (Perú, externo)': R['external_global'][k],
                 'cumple en test': (R['test_global'][k] >= meta) if meta else '—',
                 'cumple en Saposoa': (R['external_global'][k] >= meta) if meta else '—'})
pd.DataFrame(rows).set_index('métrica')
"""),
code(r"""
print('Test interno por fuente:')
display(pd.DataFrame(R['test_por_fuente']).T[['n', 'positivos', 'precision', 'recall', 'f1', 'especificidad', 'auc']])
print('Saposoa: fracción de cada clase que el modelo marca como "roya"')
display(pd.DataFrame(R['saposoa_por_clase']).T)
"""),
md(r"""
En la fila *roya*, la fracción es el **recall** (hojas con roya detectadas). En *sana* y *ojo de gallo*, la fracción son **falsos positivos**.
"""),
code(r"""
from sklearn.metrics import confusion_matrix, ConfusionMatrixDisplay
pred = pd.read_csv(RES/'FINAL'/'predictions.csv')
t = R['umbral']
fig, ax = plt.subplots(1, 2, figsize=(11, 4))
for a, split, titulo in ((ax[0], 'test', 'Test interno'), (ax[1], 'external', 'Saposoa (Perú)')):
    d = pred[pred.split == split]
    ConfusionMatrixDisplay(confusion_matrix(d.roya, d.score >= t), display_labels=['sin roya', 'roya']).plot(ax=a, colorbar=False)
    a.set_title(titulo)
plt.tight_layout(); plt.show()
"""),
md(r"""
## 3. Porcentaje de roya y F1 por nivel de severidad

Se mide en el test de Coffee_leaf_diseases, el único con la roya marcada píxel a píxel por expertos. Cada hoja tiene un **nivel real** (de la máscara del experto) y un **nivel del modelo** (de su % medido). Se calcula Precision, Recall y F1 de cada nivel, como pide la sección 8.1 del informe.
"""),
code(r"""
p = R['pixel_test_CLD']
print(f"Dice hoja = {p['dice_hoja']:.3f} | Dice roya = {p['dice_roya']:.3f} | IoU roya = {p['iou_roya']:.3f}")
print(f"Error absoluto medio del % = {p['mae_pct']:.2f} puntos (solo hojas con roya: {p['mae_pct_con_roya']:.2f})")
print(f"Nivel exacto = {p['grado_exactitud']:.1%} | Nivel con error ≤ 1 = {p['grado_dentro_de_1']:.1%}")
niv = pd.DataFrame(R['f1_por_nivel_test_CLD']).T
niv.index = [f"{i} · {GRADOS[int(i)][0]} ({GRADOS[int(i)][1]})" for i in niv.index]
niv['meta informe (F1 ≥ 0,60)'] = np.where(niv.n == 0, 'sin fotos', np.where(niv.f1 >= 0.6, 'cumple', 'no cumple'))
niv
"""),
code(r"""
pm = pd.read_csv(RES/'FINAL'/'pixel_metrics_test_CLD.csv')
fig, ax = plt.subplots(1, 2, figsize=(12, 4.5))
ax[0].scatter(pm.pct_real, pm.pct_pred, s=10, alpha=.6); lim = max(pm.pct_real.max(), pm.pct_pred.max()) + 1
ax[0].plot([0, lim], [0, lim], 'k--', lw=1); ax[0].set_xlabel('% real (experto)'); ax[0].set_ylabel('% medido por el modelo'); ax[0].set_title('Porcentaje de roya')
for b in (5, 10, 20): ax[0].axvline(b, color='gray', lw=.5); ax[0].axhline(b, color='gray', lw=.5)
labels = [0, 1, 2, 3, 4]
ConfusionMatrixDisplay(confusion_matrix(pm.grado_real, pm.grado_pred, labels=labels), display_labels=labels).plot(ax=ax[1], colorbar=False)
ax[1].set_title('Nivel real (filas) vs. nivel del modelo'); plt.tight_layout(); plt.show()
"""),
md(r"""
**Lectura honesta:**
- Los niveles 0 y 1 (la gran mayoría de casos reales) se clasifican bien.
- En los niveles 2 y 3 el F1 baja: hay **pocas hojas** para medir y el modelo tiende a **subestimar** el % de las hojas muy dañadas (puntos bajo la diagonal).
- El nivel 4 (≥ 20 %) **no tiene ninguna hoja** en el test con máscara, así que no se puede medir.
- Para completar los niveles 2–4 se necesitan hojas muy afectadas con el área marcada por una persona (campo en Villa Rica o corrección de fotos de Saposoa).
"""),
md(r"""
## 4. Otras enfermedades: minador, phoma y ojo de gallo

Se agregó una **cabeza de enfermedades** sobre el modelo C1 sin reentrenarlo (`scripts/train_disease_head.py`, 7 min). La roya sigue usando su cabeza original, ya validada.

- **Ojo de gallo** solo existe en Saposoa: se entrenó con la mitad de cada clase de Saposoa y se prueba con la otra mitad.
- Las probabilidades se calibraron (escalado de temperatura) en validación.
"""),
code(r"""
H = json.loads((CKPT/'D_cabeza_enfermedades'/'metrics.json').read_text())
display(pd.DataFrame(H['prueba']).T[['n', 'positivos', 'precision', 'recall', 'f1', 'auc']])
print('Umbral de cada enfermedad (validación):', {k: round(v, 2) for k, v in H['umbral'].items()})
print('Saposoa (mitad de prueba), fracción marcada como ojo de gallo por clase real:', {k: round(v, 3) for k, v in H['saposoa_prueba_ojo_de_gallo'].items()})
"""),
md(r"""
**Advertencias:**
- **Ojo de gallo** se entrenó solo con fotos de Saposoa (fondo claro, misma cámara). Su F1 alto puede bajar con fotos de campo.
- **Phoma** tiene precisión moderada: la app solo lo muestra si su probabilidad supera el umbral.
- Enfermedades que el modelo no conoce (p. ej. cercospora): si aparecen manchas que no son roya ni las tres conocidas, la app dice *"Posible otra afección, consulta a un especialista"*.
"""),
md(r"""
## 5. "No concluyente" (RF-04)

La banda se calibra **solo con validación**: por encima de `t_alto` la precisión de "roya" alcanza el nivel de certeza elegido; por debajo de `t_bajo`, la de "sin roya" también. Se toma la certeza más alta (99 %, 98 %, 97 % o 95 %) que deje como máximo **10 %** de las fotos de validación como "no concluyente".

En la app: primer intento → *"Toma otra foto"* con consejos; segundo intento → resultado con aviso *"La confianza es baja, te recomendamos llamar a un especialista"*.
"""),
code(r"""
lo, hi = R['banda_no_concluyente']
print(f"Certeza elegida en validación: {R['banda_criterio']['certeza']:.0%} → banda [{lo:.2f}, {hi:.2f}], no concluyentes en validación: {R['banda_criterio']['no_concluyente_val']:.1%}")
for split, nombre in (('test', 'Test interno'), ('external', 'Saposoa')):
    d = pred[pred.split == split]
    seguro = (d.score <= lo) | (d.score >= hi)
    acierto = ((d.score >= hi) & (d.roya == 1)) | ((d.score <= lo) & (d.roya == 0))
    print(f'{nombre}: {1-seguro.mean():.1%} no concluyentes; en el resto, exactitud = {acierto[seguro].mean():.1%}')
"""),
md(r"""
## 6. Ejemplos: lo que verá el agricultor en la app

Cada ejemplo muestra la foto, el mapa de calor de roya con recuadros, el estado, el %, su rango, el nivel con su confianza y las otras enfermedades detectadas. Se incluyen **aciertos y errores**.
"""),
code(r"""
model, _ = load_final(DEV)
UE = H['umbral']

def diagnosticar(key):
    img = cv2.cvtColor(cv2.imread(str(CACHE/f'{key}.jpg')), cv2.COLOR_BGR2RGB)
    x = torch.from_numpy(normalize(img))[None].to(DEV)
    with torch.no_grad():
        seg, roya, enf = model(x)
    P = seg[0].cpu().numpy()
    r = analyze(P[0], P[1], float(roya[0, 0]), t_low=lo, t_high=hi, rust_t=cfg['umbral_pixel_roya'], p_otra=P[2],
                enfermedades=dict(zip(ENFERMEDADES, enf[0].cpu().numpy().tolist())), umbrales_enf=UE)
    return img, r

def titulo(r):
    if r['estado'] == 'roya':
        a, b = r['pct_rango']
        t = f"ROYA {r['p_roya']:.0%} · {r['pct_roya']:.1f} % ({a:.1f}–{b:.1f})\nNivel {r['nivel']} {r['semaforo']} · confianza {r['confianza_nivel']:.0%}"
    elif r['estado'] == 'sin_roya':
        t = f"SIN ROYA (roya {r['p_roya']:.0%})"
    else:
        t = f"NO CONCLUYENTE (roya {r['p_roya']:.0%})"
    if r['enfermedades_visibles']:
        t += '\n' + ' · '.join(f"{k.replace('_', ' ')} {v:.0%}" for k, v in r['enfermedades_visibles'].items())
    elif r['aviso_otra_afeccion']:
        t += '\nposible otra afección'
    return t

def mostrar(keys, tit):
    if not keys: return
    fig, ax = plt.subplots(2, len(keys), figsize=(3.8 * len(keys), 7.8), squeeze=False)
    for j, k in enumerate(keys):
        img, r = diagnosticar(k)
        ax[0, j].imshow(img); ax[0, j].set_title(k.split('_', 2)[-1][:22], fontsize=8)
        ax[1, j].imshow(overlay(img, r['heatmap'], r['boxes'])); ax[1, j].set_title(titulo(r), fontsize=8)
        for a in ax[:, j]: a.axis('off')
    fig.suptitle(tit); plt.tight_layout(); plt.show()

d = pred[pred.split == 'external']
pick = lambda q, n=4: list(d.query(q).sample(min(n, len(d.query(q))), random_state=0).key)
mostrar(pick('clase == "roya" and score >= @t'), 'Saposoa · ROYA detectada correctamente')
mostrar(pick('clase == "sana" and score < @t'), 'Saposoa · Hojas SANAS sin roya')
mostrar(pick('clase == "ojo_de_gallo" and score < @t'), 'Saposoa · OJO DE GALLO no confundido con roya')
"""),
code(r"""
mostrar(pick('clase == "roya" and score < @t'), 'Saposoa · ERRORES: roya NO detectada (falsos negativos)')
mostrar(pick('clase != "roya" and score >= @t'), 'Saposoa · ERRORES: marcadas como roya sin tenerla (falsos positivos)')
"""),
code(r"""
_, _, te, _ = splits(pd.read_csv(ROOT/'artifacts'/'index'/'index.csv'))
te = te.reset_index(drop=True)
orden = pm.sort_values('pct_real', ascending=False)
keys = [te.key[i] for i in orden.i.values[[0, 3, 10, 25]]]
fig, ax = plt.subplots(3, 4, figsize=(15, 11))
for j, k in enumerate(keys):
    img, r = diagnosticar(k)
    real = np.load(CACHE/f'{k}.npz')['targets'][1] / 254.0
    fila = orden[orden.i == te.index[te.key == k][0]].iloc[0]
    ax[0, j].imshow(img); ax[1, j].imshow(overlay(img, real)); ax[2, j].imshow(overlay(img, r['heatmap'], r['boxes']))
    ax[1, j].set_title(f"Experto: {fila.pct_real:.1f} % (nivel {int(fila.grado_real)})", fontsize=9)
    ax[2, j].set_title(f"Modelo: {r['pct_roya']:.1f} % (nivel {r['nivel']})", fontsize=9)
    for a in ax[:, j]: a.axis('off')
fig.suptitle('Test con máscara: experto vs. modelo'); plt.tight_layout(); plt.show()
"""),
md(r"""
## 7. Línea base: clasificador + Grad-CAM (candidato A)

Grad-CAM muestra *dónde mira* el clasificador, no mide lesiones. Si se intenta sacar un % del Grad-CAM (píxeles con activación > 0,5 dentro de la hoja), el error es muy grande.
"""),
code(r"""
RA = evaluate_model('A_clf_efficientnet_b0', 'cls')
print(f"Clasificador A — F1 test = {RA['test_global']['f1']:.3f} · F1 Saposoa = {RA['external_global']['f1']:.3f} · "
      f"ojo de gallo marcado como roya = {RA['saposoa_por_clase']['ojo_de_gallo']['marcadas_como_roya']:.1%}")
clf = load_classifier('A_clf_efficientnet_b0')
errs = []
for i in orden.i.values[:120]:
    k = te.key[i]
    img = cv2.cvtColor(cv2.imread(str(CACHE/f'{k}.jpg')), cv2.COLOR_BGR2RGB)
    cam = gradcam(clf, torch.from_numpy(normalize(img))[None])
    hoja = np.load(CACHE/f'{k}.npz')['targets'][0] > 127
    errs.append(abs(100 * ((cam > 0.5) & hoja).sum() / max(hoja.sum(), 1) - orden[orden.i == i].pct_real.iloc[0]))
print(f'Error medio del % usando Grad-CAM: {np.mean(errs):.1f} puntos  vs. segmentador: {R["pixel_test_CLD"]["mae_pct"]:.2f} puntos')
fig, ax = plt.subplots(1, 4, figsize=(15, 4))
for j, k in enumerate(keys):
    img = cv2.cvtColor(cv2.imread(str(CACHE/f'{k}.jpg')), cv2.COLOR_BGR2RGB)
    ax[j].imshow(overlay(img, gradcam(clf, torch.from_numpy(normalize(img))[None]))); ax[j].axis('off'); ax[j].set_title('Grad-CAM (clasificador A)', fontsize=9)
plt.tight_layout(); plt.show()
"""),
md(r"""
## 8. Conclusión

El resumen de cifras está en `RESULTADOS.md`. El modelo final (segmentador + cabeza de roya + cabeza de enfermedades) se exporta al formato del celular en el **notebook 04**.
"""),
]
print(write(cells, "03_evaluacion_modelo_final_y_ejemplos.ipynb"))
