"""Genera notebooks/05_estudio_de_robustez_calidad_de_foto.ipynb."""
from nbtools import SETUP, code, md, write

cells = [
md(r"""
# 05 · Estudio de robustez: ¿qué tan buena debe ser la foto?

**Pregunta (RF-02 y sección 8.1 del informe):** ¿desde qué punto una foto borrosa, oscura, quemada, con ruido, muy comprimida o de baja resolución hace fallar al modelo?

**Método:**
1. Se toman 240 fotos de prueba que el modelo nunca vio: 120 del test con máscara y 120 de Saposoa (Perú).
2. Cada foto se **arruina a propósito**, en 6 tipos de daño y varios grados.
3. Se mide cuánto cae el **F1 de detección de roya** y cuánto aumenta el **error del %**.
4. A la vez se miden, **sobre la hoja** (la máscara de hoja que dibuja el propio modelo), indicadores que la app calcula al instante: **nitidez** (varianza del Laplaciano), **brillo medio** y **% de píxeles quemados**. Se mide sobre la hoja y no sobre toda la foto porque el fondo (tierra, sombra, cielo) no dice nada sobre si la hoja se ve bien. Una primera versión midió toda la foto y daba límites que habrían rechazado casi cualquier foto de campo.
5. Un grado de daño se considera **aceptable** si **ni el F1 de detección ni el acierto del nivel** caen más de 5 puntos. El último grado aceptable se traduce a un **límite de calidad**. La app lo revisa justo después del modelo y avisa antes de mostrar el resultado (*"Foto borrosa, tómala de nuevo"*).

Así, los umbrales de calidad **salen de evidencia**, no de valores inventados.
"""),
SETUP,
code(r"""
import torch, cv2
from rustcore import CACHE
from rustcore.train import splits, DEV
from rustcore.final_model import load_final, final_config
from rustcore.report import evaluate_model
from rustcore.dataset import normalize
from rustcore.severity import grado
from sklearn.metrics import f1_score
cfg = final_config(); RT = cfg['umbral_pixel_roya']
R = evaluate_model(cfg['segmentador'], 'seg', rust_t=RT, out_name='FINAL'); T = R['umbral']
model, _ = load_final(DEV)
idx = pd.read_csv(ROOT/'artifacts'/'index'/'index.csv')
_, _, te, ex = splits(idx)
cld = te[te.source == 'CLD']
muestra = pd.concat([cld[cld.roya == 1].sample(60, random_state=0), cld[cld.roya == 0].sample(60, random_state=0),
                     ex[ex.clase == 'roya'].sample(60, random_state=0), ex[ex.clase != 'roya'].sample(60, random_state=0)]).reset_index(drop=True)
imgs = [cv2.cvtColor(cv2.imread(str(CACHE/f'{k}.jpg')), cv2.COLOR_BGR2RGB) for k in muestra.key]
print(len(imgs), 'fotos ·', muestra.groupby('source').size().to_dict())
"""),
md(r"""
## 1. Tipos de daño simulados
"""),
code(r"""
rng = np.random.default_rng(0)
def borroso(im, s): return im if s == 0 else cv2.GaussianBlur(im, (0, 0), s)
def ruido(im, s): return im if s == 0 else np.clip(im + rng.normal(0, s, im.shape), 0, 255).astype(np.uint8)
def oscuro(im, f): return (im * f).astype(np.uint8)
def quemado(im, g): return np.clip(im.astype(np.float32) * g + (g - 1) * 40, 0, 255).astype(np.uint8)
def jpeg(im, q):
    ok, b = cv2.imencode('.jpg', cv2.cvtColor(im, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, q])
    return cv2.cvtColor(cv2.imdecode(b, 1), cv2.COLOR_BGR2RGB)
def resolucion(im, px):
    if px >= 640: return im
    small = cv2.resize(im, (px, px), interpolation=cv2.INTER_AREA)
    return cv2.resize(small, (640, 640), interpolation=cv2.INTER_LINEAR)
DANOS = {
    'Desenfoque (sigma px)': (borroso, [0, 1, 2, 3, 5, 8]),
    'Ruido (desv. estándar)': (ruido, [0, 5, 10, 20, 35, 50]),
    'Oscuridad (factor de brillo)': (oscuro, [1.0, 0.7, 0.5, 0.35, 0.2, 0.1]),
    'Sobreexposición (ganancia)': (quemado, [1.0, 1.3, 1.6, 2.0, 2.5, 3.0]),
    'Compresión JPEG (calidad)': (jpeg, [95, 50, 25, 10, 5]),
    'Resolución efectiva (px del lado)': (resolucion, [640, 320, 224, 160, 112, 80]),
}
ej = imgs[0]
fig, ax = plt.subplots(len(DANOS), 6, figsize=(16, 2.8 * len(DANOS)))
for i, (nombre, (f, niveles)) in enumerate(DANOS.items()):
    for j in range(6):
        a = ax[i, j]; a.axis('off')
        if j < len(niveles):
            a.imshow(f(ej, niveles[j])); a.set_title(f'{nombre.split(" (")[0]}: {niveles[j]}', fontsize=8)
plt.tight_layout(); plt.show()
"""),
md(r"""
## 2. Indicadores de calidad que la app puede medir
"""),
code(r"""
# Los indicadores se miden SOLO sobre la hoja: máscara de hoja del modelo en la foto limpia, erosionada 7x7 para no
# tomar el borde hoja-fondo como "nitidez". La app hace lo mismo con la máscara que el modelo dibuja en cada foto.
@torch.no_grad()
def mascara_hoja(im):
    seg, _, _ = model(torch.from_numpy(normalize(im))[None].to(DEV))
    m = (seg[0, 0] > 0.5).cpu().numpy().astype(np.uint8)
    return cv2.erode(m, np.ones((7, 7), np.uint8)).astype(bool)
mascaras = [mascara_hoja(im) for im in imgs]
def calidad(im, m):
    if m.sum() < 50:
        return dict(nitidez=np.nan, brillo_hoja=np.nan, pct_quemados_hoja=np.nan)
    g = cv2.cvtColor(im, cv2.COLOR_RGB2GRAY)
    lap = cv2.Laplacian(g, cv2.CV_64F)
    return dict(nitidez=float(lap[m].var()), brillo_hoja=float(g[m].mean()), pct_quemados_hoja=float((g[m] > 245).mean() * 100))

@torch.no_grad()
def predecir(batch):
    x = torch.from_numpy(np.stack([normalize(b) for b in batch])).to(DEV)
    seg, roya, _ = model(x)
    hoja, ry = seg[:, 0] > 0.5, seg[:, 1] > RT
    pct = (100 * ry.flatten(1).sum(1) / (hoja | ry).flatten(1).sum(1).clamp(min=1)).cpu().numpy()
    return roya[:, 0].cpu().numpy(), pct
"""),
md(r"""
## 3. ¿Cuánto cae el modelo con cada daño?
"""),
code(r"""
y = muestra.roya.values
es_cld = (muestra.source == 'CLD').values
real_pct = muestra.pct_roya.values
filas = []
for nombre, (f, niveles) in DANOS.items():
    for nv in niveles:
        dan = [f(im, nv) for im in imgs]
        P, PCT = [], []
        for k in range(0, len(dan), 16):
            p, pc = predecir(dan[k:k+16]); P.append(p); PCT.append(pc)
        P, PCT = np.concatenate(P), np.concatenate(PCT)
        q = pd.DataFrame([calidad(d, m) for d, m in zip(dan, mascaras)]).median()
        filas.append(dict(dano=nombre, nivel=nv, f1=f1_score(y, P >= T), error_pct=float(np.abs(PCT - real_pct)[es_cld].mean()),
                          nivel_exacto=float(np.mean([grado(a) == grado(b) for a, b in zip(PCT[es_cld], real_pct[es_cld])])), **q))
rob = pd.DataFrame(filas)
base = rob.groupby('dano').f1.first()
rob['caida_f1'] = rob.apply(lambda r: base[r.dano] - r.f1, axis=1)
base_niv = rob.groupby('dano').nivel_exacto.first()
rob['caida_nivel'] = rob.apply(lambda r: base_niv[r.dano] - r.nivel_exacto, axis=1)
rob['aceptable'] = (rob.caida_f1 < 0.05) & (rob.caida_nivel < 0.05)
rob.round(3)
"""),
code(r"""
fig, ax = plt.subplots(2, 3, figsize=(16, 8)); ax = ax.ravel()
for i, (nombre, g) in enumerate(rob.groupby('dano', sort=False)):
    ax[i].plot(g.nivel.astype(str), g.f1, 'o-', label='F1 detección')
    ax[i].plot(g.nivel.astype(str), g.nivel_exacto, 's--', label='nivel exacto (CLD)')
    ax[i].axhline(base[nombre] - 0.05, color='r', lw=.8, ls=':', label='caída de 5 puntos')
    ax[i].set_title(nombre, fontsize=10); ax[i].set_ylim(0, 1.02); ax[i].grid(alpha=.3); ax[i].legend(fontsize=7)
plt.tight_layout(); plt.show()
"""),
md(r"""
## 4. De la evidencia a los límites de calidad de la app

Para cada daño se ubica la **frontera** entre el último grado aceptable (ni el F1 ni el acierto del nivel caen más de 5 puntos) y el primero que no lo es. El límite de la app es el **punto medio** del indicador de calidad (medido sobre la hoja) entre esos dos grados. Usar el valor del grado aceptable sería demasiado estricto: por ejemplo, exigiría 0 % de píxeles quemados, y cualquier brillo de sol rechazaría la foto.

Son límites iniciales: se recalibrarán con las fotos de campo de Villa Rica.
"""),
code(r"""
def frontera(nombre, col):
    g = rob[rob.dano == nombre].reset_index(drop=True)
    i = g[g.aceptable].index.max()
    ok, mal = g.iloc[i], g.iloc[min(i + 1, len(g) - 1)]
    print(f'{nombre}: aceptable hasta {ok.nivel} ({col}={ok[col]:.3f}); falla en {mal.nivel} ({col}={mal[col]:.3f})')
    return (ok[col] + mal[col]) / 2, ok
nit, _ = frontera('Desenfoque (sigma px)', 'nitidez')
bri, _ = frontera('Oscuridad (factor de brillo)', 'brillo_hoja')
que, _ = frontera('Sobreexposición (ganancia)', 'pct_quemados_hoja')
_, res = frontera('Resolución efectiva (px del lado)', 'nitidez')
limites = {
    'nota': 'indicadores medidos SOBRE LA HOJA (máscara de hoja del modelo, prob > 0.5, erosión 7x7) en la imagen 640x640; '
            'límite = punto medio entre el último grado aceptable y el primero que falla',
    'nitidez_minima_hoja': round(float(nit), 2),
    'brillo_minimo_hoja': round(float(bri), 1),
    'max_pct_quemados_hoja': round(float(que), 2),
    'resolucion_minima_hoja_px': int(res.nivel),
}
print(json.dumps(limites, indent=1))
print('\nRuido y compresión:')
print(rob[rob.dano.str.startswith(('Ruido', 'Compresión'))][['dano', 'nivel', 'f1', 'caida_f1', 'caida_nivel']].round(3).to_string(index=False))
(ROOT/'artifacts'/'export'/'quality_gates.json').write_text(json.dumps(limites, indent=1))
"""),
md(r"""
## 5. Recomendaciones para la foto y la cámara (para el agricultor y el documento final)

A partir de las tablas anteriores:

- **Cámara:** cualquier celular actual alcanza (8 MP o más). El modelo trabaja a 640 × 640 px, así que la cantidad de megapíxeles importa poco. Lo que importa es que **la hoja ocupe buena parte de la foto**: la tabla de resolución muestra hasta cuántos píxeles puede medir la hoja antes de que el modelo falle.
- **Enfoque:** la foto debe estar nítida. La app rechaza fotos por debajo del límite de nitidez calculado arriba.
- **Luz:** luz natural de día, sin sol directo que "queme" la hoja ni sombra fuerte. La app avisa si la hoja está muy oscura o tiene demasiadas zonas quemadas. El fondo no importa.
- **Ruido y compresión:** el modelo es robusto a ambos (ver la tabla). No hace falta pedir nada especial al agricultor.
- **En la app:** antes de tomar la foto se muestran ejemplos de foto correcta e incorrecta. Si la foto no pasa los límites, se pide repetirla con el consejo concreto (*"acércate"*, *"busca más luz"*, *"mantén el celular quieto"*).

Los límites quedan en `artifacts/export/quality_gates.json` para la app.
"""),
]
print(write(cells, "05_estudio_de_robustez_calidad_de_foto.ipynb"))
