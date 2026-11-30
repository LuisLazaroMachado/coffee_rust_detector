"""Experimento: ajuste corto de C1 dando más peso a las hojas con mucha roya + calibración del umbral de píxel.

Motivo: con la escala 0 / ≤5 / 5–10 / 10–20 / ≥20 %, el modelo subestima el % en hojas graves.
Procedimiento (todo se decide en VALIDACIÓN; el test solo se mira al final):
  1. Para C1 original y para C1 ajustado se busca el umbral de píxel de roya que maximiza el F1 macro de niveles 0–3.
  2. Se elige el modelo con mejor F1 macro de niveles, siempre que el F1 de presencia no baje más de 0,01.
Registro: artifacts/logs/finetune_severe.log
"""
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import torch  # noqa: E402
import torch.nn.functional as F  # noqa: E402
from sklearn.metrics import f1_score  # noqa: E402
from torch.utils.data import DataLoader, WeightedRandomSampler  # noqa: E402

from rustcore.dataset import RustDataset  # noqa: E402
from rustcore.severity import grado  # noqa: E402
from rustcore.train import CKPT, DEV, load_segmenter, make_loader, seg_losses, splits  # noqa: E402

LOG = ROOT / "artifacts" / "logs" / "finetune_severe.log"
TS = [0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5]


def log(m):
    line = f"{time.strftime('%H:%M:%S')} {m}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


@torch.no_grad()
def evaluar(model, df):
    """% de roya para varios umbrales de píxel (con TTA de volteo) + prob. de presencia."""
    model.eval(); pcts, cls = [], []
    for b in make_loader(df.reset_index(drop=True), False, 8, workers=0):
        x = b["image"].to(DEV)
        with torch.autocast("cuda", dtype=torch.float16):
            s, c = model(x); s2, c2 = model(torch.flip(x, [3]))
        P = torch.sigmoid(((s + torch.flip(s2, [3])) / 2).float()); h = P[:, 0] > 0.5
        pcts.append(torch.stack([100 * (P[:, 1] > t).flatten(1).sum(1) / (h | (P[:, 1] > t)).flatten(1).sum(1).clamp(min=1) for t in TS], 1).cpu())
        cls.append(torch.sigmoid(((c + c2) / 2).float()).cpu())
    return torch.cat(pcts).numpy(), torch.cat(cls).numpy()


def puntuar(model, va):
    cld = va[va.source == "CLD"]
    P, _ = evaluar(model, cld)
    y = cld.pct_roya.apply(grado).values
    f1s = [f1_score(y, [grado(v) for v in P[:, i]], labels=[0, 1, 2, 3], average="macro", zero_division=0) for i in range(len(TS))]
    i = int(np.argmax(f1s))
    _, C = evaluar(model, va)
    pres = f1_score(va.roya.values, C >= 0.38, zero_division=0)
    return dict(umbral_pixel_roya=TS[i], f1_macro_niveles_0_3=f1s[i], f1_por_umbral=dict(zip(map(str, TS), f1s)), f1_presencia_val=pres)


if __name__ == "__main__":
    torch.cuda.set_per_process_memory_fraction(0.80)
    t0 = time.time()
    idx = pd.read_csv(ROOT / "artifacts" / "index" / "index.csv")
    tr, va, _, _ = splits(idx)
    base, ck = load_segmenter("C1_unet_mobilenetv4")
    r_base = puntuar(base, va)
    log(f"C1 original (val): {r_base}")

    # Ajuste: hojas CLD con ≥5 % de roya pesan 6 veces más
    w = 1.0 / tr.source.map(tr.source.value_counts()).values
    severa = ((tr.source == "CLD") & (tr.pct_roya >= 5)).values
    w = np.where(severa, w * 6, w)
    log(f"hojas graves (CLD, ≥5 %) en entrenamiento: {int(severa.sum())}")
    ds = RustDataset(tr, train=True)
    dl = DataLoader(ds, 8, sampler=WeightedRandomSampler(torch.tensor(w, dtype=torch.double), 1200, replacement=True),
                    num_workers=2, pin_memory=True, drop_last=True, persistent_workers=True)
    model = base
    opt = torch.optim.AdamW(model.parameters(), lr=5e-5, weight_decay=1e-4)
    scaler = torch.amp.GradScaler()
    best, best_state, hist = -1, None, []
    for ep in range(8):
        model.train()
        for b in dl:
            b = {k: v.to(DEV, non_blocking=True) for k, v in b.items()}
            with torch.autocast("cuda", dtype=torch.float16):
                seg, c = model(b["image"])
            bce, dice, mil = seg_losses(seg.float(), b)
            loss = bce + dice + 0.5 * mil + 0.3 * F.binary_cross_entropy_with_logits(c.float(), b["presence"])
            opt.zero_grad(set_to_none=True); scaler.scale(loss).backward(); scaler.step(opt); scaler.update()
        r = puntuar(model, va); hist.append(r)
        log(f"ajuste época {ep+1}/8 (val): F1 macro niveles {r['f1_macro_niveles_0_3']:.3f} · umbral {r['umbral_pixel_roya']} · F1 presencia {r['f1_presencia_val']:.3f}")
        if r["f1_presencia_val"] >= r_base["f1_presencia_val"] - 0.01 and r["f1_macro_niveles_0_3"] > best:
            best, best_state, best_r = r["f1_macro_niveles_0_3"], {k: v.detach().clone() for k, v in model.state_dict().items()}, r
    decision = {"C1_original": r_base, "historial_ajuste": hist}
    out = CKPT / "C1b_ajuste_graves"
    out.mkdir(parents=True, exist_ok=True)
    if best_state is not None and best > r_base["f1_macro_niveles_0_3"] + 0.01:
        torch.save(dict(state=best_state, encoder=ck["encoder"], arch=ck.get("arch", "Unet"), epoch="ajuste", val=best_r), out / "best.pt")
        decision.update(elegido="C1b_ajuste_graves", calibracion=best_r)
        log(f"ELEGIDO C1b_ajuste_graves: mejora F1 macro de niveles {r_base['f1_macro_niveles_0_3']:.3f} → {best:.3f}")
    else:
        decision.update(elegido="C1_unet_mobilenetv4", calibracion=r_base)
        log("ELEGIDO C1 original: el ajuste no mejoró lo suficiente en validación (solo se calibra el umbral de píxel)")
    (out / "decision.json").write_text(json.dumps(decision, indent=1))
    log(f"FIN en {(time.time() - t0) / 60:.1f} min")
