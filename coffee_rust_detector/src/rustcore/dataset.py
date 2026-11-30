"""Dataset de PyTorch sobre la caché (artifacts/cache) con aumentos de datos."""
from __future__ import annotations

import albumentations as A
import cv2
import numpy as np
import pandas as pd
import torch
from torch.utils.data import Dataset

from . import CACHE, IMG_SIZE

MEAN = np.array([0.485, 0.456, 0.406], np.float32)
STD = np.array([0.229, 0.224, 0.225], np.float32)
MAX_BOXES = 96

# Solo fotométricos: los geométricos (flip/rot90) se aplican a mano para mover también recuadros y máscaras.
PHOTO = A.Compose([
    A.RandomBrightnessContrast(0.25, 0.25, p=0.7),
    A.HueSaturationValue(8, 20, 15, p=0.5),
    A.OneOf([A.GaussianBlur(blur_limit=(3, 5)), A.MotionBlur(blur_limit=5)], p=0.25),
    A.GaussNoise(p=0.2),
    A.ImageCompression(quality_range=(55, 95), p=0.3),
])


def normalize(img_rgb_uint8: np.ndarray) -> np.ndarray:
    return ((img_rgb_uint8.astype(np.float32) / 255.0 - MEAN) / STD).transpose(2, 0, 1)


def _geo(img, tgt, boxes, rng):
    S = img.shape[0]
    if rng.random() < 0.5:                                  # flip horizontal
        img, tgt = img[:, ::-1], tgt[:, :, ::-1]
        boxes = np.stack([S - boxes[:, 2], boxes[:, 1], S - boxes[:, 0], boxes[:, 3]], 1) if len(boxes) else boxes
    if rng.random() < 0.5:                                  # flip vertical
        img, tgt = img[::-1], tgt[:, ::-1]
        boxes = np.stack([boxes[:, 0], S - boxes[:, 3], boxes[:, 2], S - boxes[:, 1]], 1) if len(boxes) else boxes
    if rng.random() < 0.5:                                  # transponer (con los flips cubre las 8 orientaciones)
        img, tgt = img.transpose(1, 0, 2), tgt.transpose(0, 2, 1)
        boxes = boxes[:, [1, 0, 3, 2]] if len(boxes) else boxes
    return np.ascontiguousarray(img), np.ascontiguousarray(tgt), boxes


class RustDataset(Dataset):
    def __init__(self, df: pd.DataFrame, train: bool):
        self.df = df.reset_index(drop=True)
        self.train = train
        self.rng = np.random.default_rng()

    def __len__(self):
        return len(self.df)

    def __getitem__(self, i):
        r = self.df.iloc[i]
        img = cv2.cvtColor(cv2.imread(str(CACHE / f"{r.key}.jpg")), cv2.COLOR_BGR2RGB)
        z = np.load(CACHE / f"{r.key}.npz")
        tgt, boxes = z["targets"], z["rust_boxes"].copy()
        if self.train:
            img, tgt, boxes = _geo(img, tgt, boxes, self.rng)
            img = PHOTO(image=img)["image"]
        valid = (tgt != 255)
        soft = np.where(valid, tgt.astype(np.float32) / 254.0, 0.0)
        bx = np.zeros((MAX_BOXES, 4), np.float32)
        n = min(len(boxes), MAX_BOXES)
        if n:
            bx[:n] = np.clip(boxes[:n], 0, IMG_SIZE)
        return dict(
            image=torch.from_numpy(normalize(img)),
            target=torch.from_numpy(soft.astype(np.float32)),
            valid=torch.from_numpy(valid),
            boxes=torch.from_numpy(bx), n_boxes=torch.tensor(n),
            presence=torch.tensor(float(r.roya)),
            full=torch.tensor(r.source == "CLD"),
            idx=torch.tensor(i),
        )
