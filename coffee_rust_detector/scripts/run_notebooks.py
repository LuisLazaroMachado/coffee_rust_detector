"""Genera y ejecuta los notebooks 01–04 en orden y luego RESULTADOS.md. Registro: artifacts/logs/notebooks.log"""
import subprocess
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NB = ROOT / "notebooks"
LOG = ROOT / "artifacts" / "logs" / "notebooks.log"
sys.path.insert(0, str(NB))


def log(m):
    line = f"{time.strftime('%H:%M:%S')} {m}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


STEPS = [("build_nb01.py", "01_auditoria_datasets_y_decisiones.ipynb"),
         ("build_nb02.py", "02_entrenamiento_y_comparacion.ipynb"),
         ("build_nb03.py", "03_evaluacion_modelo_final_y_ejemplos.ipynb"),
         ("build_nb04.py", "04_exportacion_litert_y_prueba_final.ipynb"),
         ("build_nb05.py", "05_estudio_de_robustez_calidad_de_foto.ipynb")]

if __name__ == "__main__":
    only = sys.argv[1:]
    from nbtools import execute
    for builder, nb in STEPS:
        if only and not any(o in nb for o in only):
            continue
        t = time.time()
        try:
            subprocess.run([sys.executable, builder], cwd=NB, check=True, capture_output=True)
            execute(nb)
            log(f"OK   {nb} ({(time.time() - t) / 60:.1f} min)")
        except Exception:
            log(f"FAIL {nb}\n{traceback.format_exc()[-4000:]}")
            sys.exit(1)
    try:
        subprocess.run([sys.executable, str(ROOT / "scripts" / "make_results_md.py")], check=True, capture_output=True)
        log("OK   RESULTADOS.md")
    except Exception:
        log(f"FAIL RESULTADOS.md\n{traceback.format_exc()[-2000:]}")
    log("FIN")
