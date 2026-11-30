"""Exportación del segmentador a LiteRT (.tflite) para la app Flutter.

Ruta: PyTorch → ONNX (opset 17) → onnx2tf → .tflite (float16 y float32).
La app recibe:
    entrada  : imagen RGB 640×640, letterbox, normalizada ImageNet, formato NHWC float32 [1,640,640,3]
    salida 1 : probabilidades por píxel [1,640,640,3] (canales hoja, roya, otra), ya con sigmoide
    salida 2 : probabilidad de roya de la imagen [1,1]
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

from . import ART, IMG_SIZE

EXPORT = ART / "export"


class AppWrapper(nn.Module):
    """Añade la sigmoide dentro del modelo: la app recibe probabilidades directamente."""

    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, x):
        seg, cls = self.model(x)
        return torch.sigmoid(seg), torch.sigmoid(cls).unsqueeze(1)


def to_onnx(model, out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    # El envoltorio debe estar en modo evaluación: torch.onnx.export restaura al terminar el modo del
    # módulo exportado y, si el envoltorio estaba en "train", deja el modelo en train (BatchNorm/Dropout
    # cambian los resultados). Se fuerza eval antes y después.
    from .final_model import FullModel
    full = isinstance(model, FullModel)                               # modelo final: ya incluye sigmoides
    w = (model.cpu().eval() if full else AppWrapper(model.cpu().eval())).eval()
    names = ["seg_prob", "roya_prob", "enfermedad_prob"] if full else ["seg_prob", "roya_prob"]
    x = torch.randn(1, 3, IMG_SIZE, IMG_SIZE)
    torch.onnx.export(w, x, str(out), input_names=["image"], output_names=names, opset_version=17, dynamo=False)
    # Pliega constantes: los Resize del decoder calculan su tamaño con Shape/Slice/Concat y onnx2tf
    # los traduce mal (forma 3×3 en vez de 42×42). Con el grafo simplificado los tamaños quedan fijos.
    import onnx
    import onnxsim
    simp, ok = onnxsim.simplify(onnx.load(str(out)))
    if not ok:
        raise RuntimeError("onnxsim no pudo validar el grafo simplificado")
    onnx.save(simp, str(out))
    model.eval()
    return out


def onnx_to_tflite(onnx_path: Path, out_dir: Path) -> dict:
    """Ejecuta onnx2tf en un proceso aparte (usa TensorFlow en CPU)."""
    if out_dir.exists():
        shutil.rmtree(out_dir)
    cmd = [sys.executable, "-m", "onnx2tf", "-i", str(onnx_path), "-o", str(out_dir), "-odrqt", "-coion"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    files = {p.name: p for p in out_dir.glob("*.tflite")}
    if not files:
        raise RuntimeError("onnx2tf no generó .tflite:\n" + r.stdout[-3000:] + r.stderr[-3000:])
    return files


def run_tflite(path: Path, x_nchw: np.ndarray, threads: int = 4):
    from ai_edge_litert.interpreter import Interpreter
    it = Interpreter(model_path=str(path), num_threads=threads)
    it.allocate_tensors()
    inp = it.get_input_details()[0]
    x = x_nchw.transpose(0, 2, 3, 1).astype(np.float32)          # NCHW → NHWC
    it.set_tensor(inp["index"], x)
    it.invoke()
    outs = {}
    for o in it.get_output_details():
        outs[o["name"]] = it.get_tensor(o["index"])
    return outs, it


def split_outputs(outs: dict):
    """Identifica las salidas por su forma (no por el nombre, que onnx2tf puede cambiar):
    segmentación 4D, roya [1,1] y, si existe, enfermedades [1,3]. Devuelve (seg NHWC, roya, enf | None)."""
    seg = next(v for v in outs.values() if v.ndim == 4)
    roya = next(v for v in outs.values() if v.ndim == 2 and v.shape[-1] == 1)
    enf = next((v for v in outs.values() if v.ndim == 2 and v.shape[-1] == 3), None)
    if seg.shape[1] == 3 and seg.shape[-1] != 3:                    # por si quedó NCHW
        seg = seg.transpose(0, 2, 3, 1)
    return seg, roya, enf


def write_manifest(out_dir: Path, info: dict):
    (out_dir / "model_card.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
