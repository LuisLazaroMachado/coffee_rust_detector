"""Entrena la cabeza de enfermedades (minador, phoma, ojo de gallo) sobre C1 congelado y la evalúa.
Registro: artifacts/logs/disease_head.log · Resultados: artifacts/checkpoints/D_cabeza_enfermedades/"""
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
from sklearn.metrics import f1_score, precision_score, recall_score, roc_auc_score  # noqa: E402

from rustcore import diseases as D  # noqa: E402
from rustcore.train import load_segmenter, splits  # noqa: E402

LOG = ROOT / "artifacts" / "logs" / "disease_head.log"


def log(m):
    line = f"{time.strftime('%H:%M:%S')} {m}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


if __name__ == "__main__":
    torch.cuda.set_per_process_memory_fraction(0.80)
    t0 = time.time()
    idx = pd.read_csv(ROOT / "artifacts" / "index" / "index.csv")
    tr, va, te, ex = splits(idx)
    ex = ex.copy(); ex["mitad"] = ex.path.apply(D.saposoa_half)
    sap_tr = ex[ex.mitad == "entrena"]
    rng = np.random.default_rng(0)
    is_val = rng.random(len(sap_tr)) < 0.2
    sap_va, sap_tr = sap_tr[is_val], sap_tr[~is_val]
    sap_te = ex[ex.mitad == "prueba"]
    TR, VA, TE = pd.concat([tr, sap_tr]), pd.concat([va, sap_va]), pd.concat([te, sap_te])
    log(f"Imágenes · entrenamiento {len(TR)} (Saposoa {len(sap_tr)}) · validación {len(VA)} · prueba {len(TE)} (Saposoa {len(sap_te)})")

    model, _ = load_segmenter("C1_unet_mobilenetv4")
    feats = {}
    for name, df, flip in (("tr", TR, False), ("tr_flip", TR, True), ("va", VA, False), ("te", TE, False)):
        feats[name] = D.extract_features(model, df, flip)
        log(f"características {name}: {feats[name].shape}")
    Ytr, Mtr = D.disease_labels(TR); Yva, Mva = D.disease_labels(VA); Yte, Mte = D.disease_labels(TE)
    for c, e in enumerate(D.ENFERMEDADES):
        log(f"positivos de {e}: entrenamiento {int((Ytr[:, c] * Mtr[:, c]).sum())} · validación {int((Yva[:, c] * Mva[:, c]).sum())} · prueba {int((Yte[:, c] * Mte[:, c]).sum())}")

    head = D.train_head(np.concatenate([feats["tr"], feats["tr_flip"]]), np.concatenate([Ytr, Ytr]), np.concatenate([Mtr, Mtr]),
                        feats["va"], Yva, Mva, log=log)
    head.eval()
    with torch.no_grad():
        Pva = torch.sigmoid(head(torch.tensor(feats["va"], device=D.DEV))).cpu().numpy()
        Pte = torch.sigmoid(head(torch.tensor(feats["te"], device=D.DEV))).cpu().numpy()

    res = {"enfermedades": D.ENFERMEDADES, "temperaturas": head.temperature.cpu().tolist(), "umbral": {}, "prueba": {}}
    for c, e in enumerate(D.ENFERMEDADES):
        mv, mt = Mva[:, c] > 0, Mte[:, c] > 0
        ts = np.linspace(0.05, 0.95, 91)
        t = float(ts[int(np.argmax([f1_score(Yva[mv, c], Pva[mv, c] >= u, zero_division=0) for u in ts]))])
        y, p = Yte[mt, c], Pte[mt, c]
        res["umbral"][e] = t
        res["prueba"][e] = dict(n=int(mt.sum()), positivos=int(y.sum()), auc=float(roc_auc_score(y, p)) if 0 < y.sum() < len(y) else None,
                                f1=float(f1_score(y, p >= t, zero_division=0)), precision=float(precision_score(y, p >= t, zero_division=0)),
                                recall=float(recall_score(y, p >= t, zero_division=0)))
        log(f"PRUEBA {e}: {res['prueba'][e]}")
    # Saposoa (mitad de prueba): ¿qué fracción de cada clase marca como ojo de gallo?
    st = TE.source.values == "Saposoa"
    clases = TE.clase.values
    oj = Pte[:, 2] >= res["umbral"]["ojo_de_gallo"]
    res["saposoa_prueba_ojo_de_gallo"] = {k: float(oj[st & (clases == k)].mean()) for k in ("roya", "sana", "ojo_de_gallo")}
    log(f"Saposoa (mitad de prueba) marcadas como ojo de gallo: {res['saposoa_prueba_ojo_de_gallo']}")
    D.OUT.mkdir(parents=True, exist_ok=True)
    torch.save({"state": head.state_dict(), "dim": feats["tr"].shape[1]}, D.OUT / "head.pt")
    (D.OUT / "metrics.json").write_text(json.dumps(res, indent=1))
    pd.DataFrame(Pte, columns=D.ENFERMEDADES).assign(key=TE.key.values, source=TE.source.values, clase=TE.clase.values).to_csv(D.OUT / "predicciones_prueba.csv", index=False)
    log(f"FIN en {(time.time() - t0) / 60:.1f} min")
