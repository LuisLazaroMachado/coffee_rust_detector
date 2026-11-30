"""Entrenamiento y predicción de los candidatos A (clasificador) y C (segmentador)."""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from sklearn.metrics import f1_score
from torch.utils.data import DataLoader, WeightedRandomSampler

from . import ART
from .dataset import RustDataset
from .models import RustClassifier, RustSegmenter

DEV = "cuda" if torch.cuda.is_available() else "cpu"
CKPT = ART / "checkpoints"


def splits(index: pd.DataFrame):
    d = index[index.keep.astype(bool)]
    return d[d.split == "train"], d[d.split == "val"], d[d.split == "test"], d[d.split == "external"]


def make_loader(df, train, batch=8, epoch_len=None, workers=3):
    ds = RustDataset(df, train=train)
    if train:
        # Cada fuente pesa lo mismo por época: CLD (la única con máscara) no queda diluida.
        w = 1.0 / df.source.map(df.source.value_counts()).values
        sampler = WeightedRandomSampler(torch.tensor(w, dtype=torch.double), epoch_len or len(df), replacement=True)
        return DataLoader(ds, batch, sampler=sampler, num_workers=workers, pin_memory=True, drop_last=True,
                          persistent_workers=workers > 0)
    return DataLoader(ds, batch, shuffle=False, num_workers=workers, pin_memory=True, persistent_workers=workers > 0)


# ----------------------------------------------------------------------------- pérdidas
def seg_losses(seg, b, pos_w=(1.0, 3.0, 2.0)):
    tgt, val = b["target"], b["valid"].float()
    pw = torch.tensor(pos_w, device=seg.device).view(1, 3, 1, 1)
    bce = F.binary_cross_entropy_with_logits(seg, tgt, reduction="none", pos_weight=pw)
    bce = (bce * val).sum() / val.sum().clamp(min=1)
    # Dice de hoja y roya solo en imágenes con máscara completa.
    full = b["full"]
    dice = seg.new_tensor(0.0)
    if full.any():
        p = torch.sigmoid(seg[full][:, :2]); t = tgt[full][:, :2]
        inter = (p * t).sum((2, 3)); den = p.sum((2, 3)) + t.sum((2, 3))
        dice = (1 - (2 * inter + 1) / (den + 1)).mean()
    # MIL: dentro de cada recuadro de roya, al menos un píxel debe ser roya.
    mil, n_mil = seg.new_tensor(0.0), 0
    for i in range(seg.shape[0]):
        for k in range(int(b["n_boxes"][i])):
            x1, y1, x2, y2 = b["boxes"][i, k].round().int().tolist()
            if x2 - x1 < 2 or y2 - y1 < 2:
                continue
            m = seg[i, 1, y1:y2, x1:x2].max()
            mil = mil + F.binary_cross_entropy_with_logits(m, m.new_tensor(1.0)); n_mil += 1
    mil = mil / max(n_mil, 1)
    return bce, dice, mil


# ----------------------------------------------------------------------------- entrenamiento
def train_segmenter(name, index, encoder, epochs=30, lr=3e-4, batch=8, epoch_len=2400, arch="Unet", log=print):
    out = CKPT / name
    out.mkdir(parents=True, exist_ok=True)
    if (out / "best.pt").exists() and (out / "history.json").exists():
        log(f"[{name}] ya entrenado: se reutiliza {out/'best.pt'}")
        return json.loads((out / "history.json").read_text())
    tr, va, _, _ = splits(index)
    model = RustSegmenter(encoder, arch=arch).to(DEV)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    steps = epochs * (epoch_len // batch)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, lr, total_steps=steps, pct_start=max(0.05, 3 / steps))
    scaler = torch.amp.GradScaler()
    tl, vl = make_loader(tr, True, batch, epoch_len, workers=2), make_loader(va, False, batch, workers=0)
    hist, best = [], -1
    for ep in range(epochs):
        model.train(); t0 = time.time(); agg = np.zeros(4)
        for b in tl:
            b = {k: v.to(DEV, non_blocking=True) for k, v in b.items()}
            with torch.autocast("cuda", dtype=torch.float16):
                seg, cls = model(b["image"])
            seg, cls = seg.float(), cls.float()
            bce, dice, mil = seg_losses(seg, b)
            lcls = F.binary_cross_entropy_with_logits(cls, b["presence"])
            loss = bce + dice + 0.5 * mil + 0.3 * lcls
            opt.zero_grad(set_to_none=True)
            scaler.scale(loss).backward(); scaler.step(opt); scaler.update(); sched.step()
            agg += [bce.item(), dice.item(), mil.item(), lcls.item()]
        agg /= len(tl)
        m = evaluate_segmenter(model, vl, va)
        score = (m["rust_dice"] + m["presence_f1"]) / 2
        rec = dict(epoch=ep + 1, bce=agg[0], dice_loss=agg[1], mil=agg[2], cls=agg[3], **m, score=score, sec=time.time() - t0)
        hist.append(rec)
        log(f"[{name}] ep {ep+1:02d}/{epochs} loss bce={agg[0]:.3f} dice={agg[1]:.3f} mil={agg[2]:.3f} cls={agg[3]:.3f} | "
            f"val roya Dice={m['rust_dice']:.3f} hoja Dice={m['leaf_dice']:.3f} F1 pres={m['presence_f1']:.3f} "
            f"MAE%={m['pct_mae']:.2f} | {rec['sec']:.0f}s")
        if score > best:
            best = score
            torch.save(dict(state=model.state_dict(), encoder=encoder, arch=arch, epoch=ep + 1, val=m), out / "best.pt")
        (out / "history.json").write_text(json.dumps(hist, indent=1))
    return hist


def load_segmenter(name):
    ck = torch.load(CKPT / name / "best.pt", map_location=DEV, weights_only=False)
    model = RustSegmenter(ck["encoder"], pretrained=False, arch=ck.get("arch", "Unet")).to(DEV)
    model.load_state_dict(ck["state"]); model.eval()
    return model, ck


@torch.no_grad()
def predict_segmenter(model, loader, tta=False):
    """Devuelve probabilidades por píxel (N,3,H,W) en float16 y probabilidad de presencia (N,)."""
    model.eval(); P, C = [], []
    for b in loader:
        x = b["image"].to(DEV)
        with torch.autocast("cuda", dtype=torch.float16):
            seg, cls = model(x)
            if tta:
                s2, c2 = model(torch.flip(x, [3]))
                seg = (seg + torch.flip(s2, [3])) / 2; cls = (cls + c2) / 2
        P.append(torch.sigmoid(seg.float()).half().cpu()); C.append(torch.sigmoid(cls.float()).cpu())
    return torch.cat(P).numpy(), torch.cat(C).numpy()


def evaluate_segmenter(model, loader, df):
    P, C = predict_segmenter(model, loader)
    y = df.roya.values.astype(int)
    m = dict(presence_f1=f1_score(y, C > 0.5, zero_division=0))
    full = (df.source == "CLD").values
    if full.any():
        ds = loader.dataset
        dl, dr, errs = [], [], []
        for i in np.nonzero(full)[0]:
            t = ds[i]["target"].numpy() > 0.5
            ph, pr = P[i, 0] > 0.5, P[i, 1] > 0.5
            dl.append(2 * (ph & t[0]).sum() / (ph.sum() + t[0].sum() + 1e-6))
            if t[1].sum() > 0 or pr.sum() > 0:
                dr.append(2 * (pr & t[1]).sum() / (pr.sum() + t[1].sum() + 1e-6))
            pct_p = 100 * pr.sum() / max((ph | pr).sum(), 1)
            errs.append(abs(pct_p - df.pct_roya.values[i]))
        m.update(leaf_dice=float(np.mean(dl)), rust_dice=float(np.mean(dr)) if dr else 0.0, pct_mae=float(np.mean(errs)))
    else:
        m.update(leaf_dice=np.nan, rust_dice=np.nan, pct_mae=np.nan)
    return m


# ----------------------------------------------------------------------------- candidato A
def train_classifier(name, index, backbone="efficientnet_b0", epochs=20, lr=3e-4, batch=16, epoch_len=2400, log=print):
    out = CKPT / name
    out.mkdir(parents=True, exist_ok=True)
    if (out / "best.pt").exists() and (out / "history.json").exists():
        log(f"[{name}] ya entrenado: se reutiliza")
        return json.loads((out / "history.json").read_text())
    tr, va, _, _ = splits(index)
    model = RustClassifier(backbone).to(DEV)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, lr, total_steps=epochs * (epoch_len // batch), pct_start=max(0.05, 3 / (epochs * (epoch_len // batch))))
    scaler = torch.amp.GradScaler()
    tl, vl = make_loader(tr, True, batch, epoch_len, workers=2), make_loader(va, False, batch, workers=0)
    hist, best = [], -1
    for ep in range(epochs):
        model.train(); t0 = time.time(); tot = 0
        for b in tl:
            x, y = b["image"].to(DEV), b["presence"].to(DEV)
            with torch.autocast("cuda", dtype=torch.float16):
                loss = F.binary_cross_entropy_with_logits(model(x).float(), y)
            opt.zero_grad(set_to_none=True); scaler.scale(loss).backward(); scaler.step(opt); scaler.update(); sched.step()
            tot += loss.item()
        C = predict_classifier(model, vl)
        f1 = f1_score(va.roya.values.astype(int), C > 0.5, zero_division=0)
        hist.append(dict(epoch=ep + 1, loss=tot / len(tl), presence_f1=f1, sec=time.time() - t0))
        log(f"[{name}] ep {ep+1:02d}/{epochs} loss={tot/len(tl):.3f} val F1 pres={f1:.3f} | {time.time()-t0:.0f}s")
        if f1 > best:
            best = f1; torch.save(dict(state=model.state_dict(), backbone=backbone, epoch=ep + 1), out / "best.pt")
        (out / "history.json").write_text(json.dumps(hist, indent=1))
    return hist


def load_classifier(name):
    ck = torch.load(CKPT / name / "best.pt", map_location=DEV, weights_only=False)
    m = RustClassifier(ck["backbone"], pretrained=False).to(DEV); m.load_state_dict(ck["state"]); m.eval()
    return m


@torch.no_grad()
def predict_classifier(model, loader):
    model.eval(); C = []
    for b in loader:
        with torch.autocast("cuda", dtype=torch.float16):
            C.append(torch.sigmoid(model(b["image"].to(DEV)).float()).cpu())
    return torch.cat(C).numpy()


def gradcam(model: RustClassifier, x: torch.Tensor) -> np.ndarray:
    """Grad-CAM sobre la última capa convolucional del clasificador timm. x: (1,3,H,W)."""
    feats = {}
    layer = model.net.conv_head if hasattr(model.net, "conv_head") else list(model.net.children())[-3]
    h1 = layer.register_forward_hook(lambda m, i, o: feats.__setitem__("a", o))
    h2 = layer.register_full_backward_hook(lambda m, gi, go: feats.__setitem__("g", go[0]))
    model.zero_grad(); out = model(x.to(DEV)); out.sum().backward()
    h1.remove(); h2.remove()
    w = feats["g"].mean((2, 3), keepdim=True)
    cam = F.relu((w * feats["a"]).sum(1, keepdim=True))
    cam = F.interpolate(cam, size=x.shape[2:], mode="bilinear", align_corners=False)[0, 0]
    cam = cam / cam.max().clamp(min=1e-6)
    return cam.detach().cpu().numpy()
