"""Arquitecturas candidatas.

C (principal): segmentador U-Net con encoder preentrenado (timm) + cabeza de clasificación de imagen.
    Salidas: logits por píxel [hoja, roya, otra] y logit de presencia de roya.
A (línea base): clasificador de imagen (timm) + Grad-CAM para el mapa de calor.
"""
from __future__ import annotations

import segmentation_models_pytorch as smp
import timm
import torch
import torch.nn as nn


class RustSegmenter(nn.Module):
    def __init__(self, encoder: str = "tu-mobilenetv4_conv_medium", pretrained: bool = True, arch: str = "Unet"):
        super().__init__()
        Arch = getattr(smp, arch)
        self.net = Arch(encoder_name=encoder, encoder_weights="imagenet" if pretrained else None,
                        classes=3, aux_params=dict(classes=1, dropout=0.2))

    def forward(self, x):
        seg, cls = self.net(x)
        return seg, cls.squeeze(1)


class RustClassifier(nn.Module):
    def __init__(self, backbone: str = "efficientnet_b0", pretrained: bool = True):
        super().__init__()
        self.net = timm.create_model(backbone, pretrained=pretrained, num_classes=1)

    def forward(self, x):
        return self.net(x).squeeze(1)


def count_params(m: nn.Module) -> float:
    return sum(p.numel() for p in m.parameters()) / 1e6
