"""Entrena todos los candidatos en secuencia. Se lanza como proceso independiente (sobrevive a la sesión).

Uso:  .venv/Scripts/python.exe scripts/run_training.py
Registro: artifacts/logs/training.log   ·   Checkpoints: artifacts/checkpoints/<nombre>/
Si un candidato ya tiene best.pt + history.json, se salta (permite reanudar).
"""
import os
import sys
import time
import traceback
from pathlib import Path

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd  # noqa: E402
import torch  # noqa: E402

from rustcore import train as T  # noqa: E402

LOG = ROOT / "artifacts" / "logs" / "training.log"
LOG.parent.mkdir(parents=True, exist_ok=True)


def log(msg):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


PLAN = [
    # (tipo, nombre, encoder/backbone, épocas)
    ("seg", "C1_unet_mobilenetv4", "tu-mobilenetv4_conv_medium", 25),
    ("seg", "C2_unet_efficientnet_b0", "tu-efficientnet_b0", 20),
    ("cls", "A_clf_efficientnet_b0", "efficientnet_b0", 15),
]

if __name__ == "__main__":
    # Tope de memoria de GPU: evita que Windows desborde la VRAM hacia la RAM del sistema
    # (eso agotó la memoria virtual la noche del 29/11 y cerró la sesión).
    torch.cuda.set_per_process_memory_fraction(0.80)
    idx = pd.read_csv(ROOT / "artifacts" / "index" / "index.csv")
    log(f"== inicio · GPU: {torch.cuda.get_device_name(0)} · candidatos: {[p[1] for p in PLAN]}")
    for kind, name, enc, ep in PLAN:
        t0 = time.time()
        try:
            if kind == "seg":
                T.train_segmenter(name, idx, enc, epochs=ep, batch=8, epoch_len=2000, log=log)
            else:
                T.train_classifier(name, idx, enc, epochs=ep, batch=16, log=log)
            log(f"== {name} terminado en {(time.time() - t0) / 60:.1f} min")
        except torch.OutOfMemoryError:
            log(f"!! {name}: sin memoria de GPU con lote normal; reintento con lote 4")
            torch.cuda.empty_cache()
            try:
                if kind == "seg":
                    T.train_segmenter(name, idx, enc, epochs=ep, batch=4, log=log)
                else:
                    T.train_classifier(name, idx, enc, epochs=ep, batch=8, log=log)
            except Exception:
                log(f"!! {name} falló:\n{traceback.format_exc()}")
        except Exception:
            log(f"!! {name} falló:\n{traceback.format_exc()}")
    log("== FIN de todos los entrenamientos")
