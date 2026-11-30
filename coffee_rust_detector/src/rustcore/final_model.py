"""Modelo final para la app: segmentador elegido + cabeza de roya + cabeza de enfermedades, en una sola red.

Salidas (todas probabilidades 0–1):
    seg_prob        [1, 3, H, W]  hoja, roya, otra afección (por píxel)
    roya_prob       [1, 1]        probabilidad de roya en la hoja (cabeza validada de C1)
    enfermedad_prob [1, 3]        minador, phoma, ojo de gallo
"""
from __future__ import annotations

import json

import torch
import torch.nn as nn

from . import ART
from .diseases import OUT as HEAD_DIR, DiseaseHead, Pool
from .train import CKPT, load_segmenter


class FullModel(nn.Module):
    def __init__(self, seg_model, head):
        super().__init__()
        self.net = seg_model.net
        self.pool = Pool()
        self.head = head

    def forward(self, x):
        feats = self.net.encoder(x)
        seg = self.net.segmentation_head(self.net.decoder(feats))
        roya = self.net.classification_head(feats[-1])
        enf = self.head(self.pool(feats[-1]))
        return torch.sigmoid(seg), torch.sigmoid(roya), torch.sigmoid(enf)


def final_config() -> dict:
    dec = json.loads((CKPT / "C1b_ajuste_graves" / "decision.json").read_text())
    return {"segmentador": dec["elegido"], "umbral_pixel_roya": dec["calibracion"]["umbral_pixel_roya"]}


def load_final(device="cpu"):
    cfg = final_config()
    seg, _ = load_segmenter(cfg["segmentador"])
    ck = torch.load(HEAD_DIR / "head.pt", map_location="cpu", weights_only=False)
    head = DiseaseHead(ck["dim"]); head.load_state_dict(ck["state"])
    m = FullModel(seg.cpu(), head).to(device).eval()
    return m, cfg
