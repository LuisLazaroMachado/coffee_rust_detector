"""Evaluación completa de un modelo sobre todos los conjuntos de prueba (interno y Saposoa)."""
from __future__ import annotations

import time

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import (confusion_matrix, f1_score, precision_score, recall_score, roc_auc_score)

from .severity import grado
from .train import DEV, make_loader


def binary_report(y, score, t=0.5) -> dict:
    p = (score >= t).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, p, labels=[0, 1]).ravel()
    return dict(n=len(y), positivos=int(y.sum()), precision=precision_score(y, p, zero_division=0),
                recall=recall_score(y, p, zero_division=0), f1=f1_score(y, p, zero_division=0),
                especificidad=tn / max(tn + fp, 1), exactitud=(tp + tn) / len(y),
                auc=roc_auc_score(y, score) if 0 < y.sum() < len(y) else np.nan, tp=tp, fp=fp, fn=fn, tn=tn)


def choose_threshold(y, score):
    """Umbral que maximiza F1 en validación (se elige en val, nunca en test)."""
    ts = np.linspace(0.05, 0.95, 91)
    f1s = [f1_score(y, score >= t, zero_division=0) for t in ts]
    return float(ts[int(np.argmax(f1s))])


@torch.no_grad()
def seg_outputs(model, df, tta=True, rust_t=0.5):
    """Predicción por lotes SIN acumular mapas por píxel (cuidado de RAM).
    Devuelve: prob. de presencia (cabeza), % de roya segmentado y métricas por píxel de las imágenes CLD."""
    loader = make_loader(df, False, batch=8, workers=0)
    model.eval()
    C, PCT, rows = [], [], []
    for b in loader:
        x = b["image"].to(DEV)
        with torch.autocast("cuda", dtype=torch.float16):
            seg, cls = model(x)
            if tta:
                s2, c2 = model(torch.flip(x, [3]))
                seg = (seg + torch.flip(s2, [3])) / 2
                cls = (cls + c2) / 2
        P = torch.sigmoid(seg.float())
        hoja, roya = P[:, 0] > 0.5, P[:, 1] > rust_t
        leaf = (hoja | roya).flatten(1).sum(1).clamp(min=1)
        pct = 100 * roya.flatten(1).sum(1) / leaf
        C.append(torch.sigmoid(cls.float()).cpu()); PCT.append(pct.cpu())
        tgt = b["target"].to(DEV) > 0.5
        for j in range(x.shape[0]):
            if not bool(b["full"][j]):
                continue
            th, tr = tgt[j, 0], tgt[j, 1]
            ph, pr = hoja[j], roya[j]
            inter_r, uni_r = (pr & tr).sum().item(), (pr | tr).sum().item()
            den_r = pr.sum().item() + tr.sum().item()
            rows.append(dict(i=int(b["idx"][j]),
                             dice_hoja=2 * (ph & th).sum().item() / (ph.sum().item() + th.sum().item() + 1e-6),
                             dice_roya=2 * inter_r / den_r if den_r else np.nan,
                             iou_roya=inter_r / uni_r if uni_r else np.nan,
                             pct_pred=float(pct[j])))
    C, PCT = torch.cat(C).numpy(), torch.cat(PCT).numpy()
    pm = pd.DataFrame(rows)
    if len(pm):
        pm["pct_real"] = df.pct_roya.values[pm.i.values]
        pm["grado_real"] = pm.pct_real.apply(grado)
        pm["grado_pred"] = pm.pct_pred.apply(grado)
    return C, PCT, pm


def latency_ms(model, n=30, size=640, device="cpu"):
    m = model.to(device).eval()
    x = torch.randn(1, 3, size, size, device=device)
    with torch.no_grad():
        for _ in range(3):
            m(x)
        t = time.perf_counter()
        for _ in range(n):
            m(x)
    ms = (time.perf_counter() - t) / n * 1000
    model.to(DEV)
    return ms
