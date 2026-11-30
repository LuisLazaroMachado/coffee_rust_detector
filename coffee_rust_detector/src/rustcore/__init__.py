"""Núcleo del detector de roya: datos, modelos, entrenamiento, métricas e inferencia."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]          # carpeta coffee_rust_detector/
ART = ROOT / "artifacts"
CACHE = ART / "cache"
IMG_SIZE = 640                                       # lado de entrada del modelo (px)
