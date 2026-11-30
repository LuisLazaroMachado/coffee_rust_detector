"""Mide una variante .tflite en un proceso aislado (si la librería nativa falla, no tumba al notebook).
Uso: python scripts/bench_tflite.py <archivo.tflite> <hilos> <repeticiones>  → imprime JSON."""
import json
import sys
import time

import numpy as np
from ai_edge_litert.interpreter import Interpreter

path, threads, reps = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
it = Interpreter(model_path=path, num_threads=threads)
it.allocate_tensors()
it.set_tensor(it.get_input_details()[0]["index"], np.random.default_rng(0).standard_normal((1, 640, 640, 3)).astype(np.float32))
it.invoke()
t = time.perf_counter()
for _ in range(reps):
    it.invoke()
print(json.dumps({"ms": (time.perf_counter() - t) / reps * 1000}))
