"""Cabeza de enfermedades (minador, phoma, ojo de gallo) sobre el modelo C1 congelado.

Por qué así:
- El segmentador C1 ya aprendió a "ver" hojas de café. Sus características internas sirven para reconocer
  otras enfermedades sin volver a entrenarlo (se evita perder lo ya validado para la roya y se entrena en minutos).
- La roya NO se predice aquí: se sigue usando la cabeza de roya original de C1, ya validada en test y Saposoa.
- Cada enfermedad tiene su propia probabilidad (multi-etiqueta, sigmoide): una hoja puede tener dos a la vez.
- Etiquetas desconocidas no se penalizan (máscara). Ej.: CoffeeLeaf-CO-v2 no anota phoma.
- Ojo de gallo solo existe en Saposoa: se usa la MITAD de cada clase de Saposoa (roya, sana, ojo de gallo) para
  entrenar y la otra mitad para probar. Usar las tres clases evita que la cabeza aprenda "fondo de Saposoa = ojo
  de gallo".
- Las probabilidades se calibran (escalado de temperatura en validación) para que "80 %" signifique ~80 % de aciertos.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F

from . import ART
from .data import BRACOL_DIR, CLD_DIR, read_yolo
from .train import DEV, make_loader

ENFERMEDADES = ["minador", "phoma", "ojo_de_gallo"]
OUT = ART / "checkpoints" / "D_cabeza_enfermedades"


# ----------------------------------------------------------------------------- etiquetas
def disease_labels(df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Devuelve Y (N,3) y M (N,3): M=1 si la etiqueta es conocida."""
    cld = {}
    for split in ("train", "test"):
        for r in pd.read_csv(CLD_DIR / f"{split}_classes.csv").itertuples():
            cld[str(CLD_DIR / "coffee-leaf-diseases" / split / "images" / f"{r.id}.jpg")] = (r.miner, r.phoma)
    Y = np.zeros((len(df), 3), np.float32)
    M = np.ones((len(df), 3), np.float32)
    for i, r in enumerate(df.itertuples()):
        if r.source == "CLD":
            Y[i, 0], Y[i, 1] = cld[r.path]
        elif r.source == "BRACOL":
            _, minor = read_yolo(Path(r.labels), set(), {1})
            _, pho = read_yolo(Path(r.labels), set(), {2})
            Y[i, 0], Y[i, 1] = bool(minor), bool(pho)
        elif r.source == "CoffeeLeaf":
            _, minor = read_yolo(Path(r.labels), set(), {2})
            Y[i, 0] = bool(minor)
            M[i, 1] = 0                                      # CoffeeLeaf no anota phoma
        elif r.source == "Saposoa":
            Y[i, 2] = float(r.clase == "ojo_de_gallo")
    return Y, M


def saposoa_half(path: str) -> str:
    """Partición estable de Saposoa: 'entrena' o 'prueba' (mitad y mitad por hash del nombre)."""
    return "entrena" if int(hashlib.md5(Path(path).name.encode()).hexdigest(), 16) % 2 == 0 else "prueba"


# ----------------------------------------------------------------------------- características
class Pool(nn.Module):
    def forward(self, f):
        return torch.cat([f.mean((2, 3)), f.amax((2, 3))], 1)


@torch.no_grad()
def extract_features(seg_model, df, flip=False):
    feats = []
    for b in make_loader(df.reset_index(drop=True), False, batch=16, workers=0):
        x = b["image"].to(DEV)
        if flip:
            x = torch.flip(x, [3])
        with torch.autocast("cuda", dtype=torch.float16):
            f = seg_model.net.encoder(x)[-1]
        feats.append(Pool()(f.float()).cpu())
    return torch.cat(feats).numpy()


class DiseaseHead(nn.Module):
    def __init__(self, d, n=3):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(d, 256), nn.ReLU(), nn.Dropout(0.3), nn.Linear(256, n))
        self.register_buffer("temperature", torch.ones(n))

    def forward(self, v):
        return self.net(v) / self.temperature


def train_head(Xtr, Ytr, Mtr, Xva, Yva, Mva, epochs=150, log=print):
    torch.manual_seed(0)
    head = DiseaseHead(Xtr.shape[1]).to(DEV)
    opt = torch.optim.AdamW(head.parameters(), lr=1e-3, weight_decay=1e-3)
    Xtr_t, Ytr_t, Mtr_t = (torch.tensor(a, device=DEV) for a in (Xtr, Ytr, Mtr))
    Xva_t, Yva_t, Mva_t = (torch.tensor(a, device=DEV) for a in (Xva, Yva, Mva))
    pos = (Ytr * Mtr).sum(0) / np.maximum(Mtr.sum(0), 1)
    pw = torch.tensor(np.clip((1 - pos) / np.maximum(pos, 1e-3), 1, 20), device=DEV)
    best, best_state = 1e9, None
    for ep in range(epochs):
        head.train()
        perm = torch.randperm(len(Xtr_t), device=DEV)
        for k in range(0, len(perm), 256):
            j = perm[k:k + 256]
            loss = (F.binary_cross_entropy_with_logits(head(Xtr_t[j]), Ytr_t[j], pos_weight=pw, reduction="none") * Mtr_t[j]).sum() / Mtr_t[j].sum()
            opt.zero_grad(); loss.backward(); opt.step()
        head.eval()
        with torch.no_grad():
            vl = (F.binary_cross_entropy_with_logits(head(Xva_t), Yva_t, reduction="none") * Mva_t).sum() / Mva_t.sum()
        if vl.item() < best:
            best, best_state = vl.item(), {k: v.clone() for k, v in head.state_dict().items()}
        if (ep + 1) % 25 == 0:
            log(f"[cabeza] época {ep+1}/{epochs} pérdida val {vl.item():.4f}")
    head.load_state_dict(best_state)
    # Escalado de temperatura por enfermedad (calibración en validación)
    with torch.no_grad():
        logits = head.net(Xva_t)
    for c in range(3):
        m = Mva_t[:, c] > 0
        ts = torch.linspace(0.5, 4.0, 71, device=DEV)
        nll = [F.binary_cross_entropy_with_logits(logits[m, c] / t, Yva_t[m, c]).item() for t in ts]
        head.temperature[c] = ts[int(np.argmin(nll))]
    return head
