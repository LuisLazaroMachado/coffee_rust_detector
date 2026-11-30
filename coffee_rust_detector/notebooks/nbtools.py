"""Utilidades para generar y ejecutar los notebooks del proyecto."""
import sys
from pathlib import Path

import nbformat as nbf

HERE = Path(__file__).resolve().parent


def md(s):
    return nbf.v4.new_markdown_cell(s.strip())


def code(s):
    return nbf.v4.new_code_cell(s.strip())


SETUP = code(r"""
import sys, os, json, warnings
from pathlib import Path
warnings.filterwarnings('ignore')
ROOT = Path('..').resolve()
sys.path.insert(0, str(ROOT / 'src'))
os.environ.setdefault('HF_HOME', str(ROOT / '.cache' / 'huggingface'))
import numpy as np, pandas as pd, matplotlib.pyplot as plt
pd.set_option('display.precision', 3); pd.set_option('display.width', 160)
""")


def write(cells, name):
    nb = nbf.v4.new_notebook()
    nb.cells = cells
    nb.metadata["kernelspec"] = {"name": "coffee-rust", "display_name": "Python 3 (coffee-rust .venv)", "language": "python"}
    out = HERE / name
    nbf.write(nb, out)
    return out


def execute(name, timeout=7200):
    from nbclient import NotebookClient
    path = HERE / name
    nb = nbf.read(path, as_version=4)
    NotebookClient(nb, timeout=timeout, kernel_name="coffee-rust", resources={"metadata": {"path": str(HERE)}}).execute()
    nbf.write(nb, path)
    return path


if __name__ == "__main__":
    # uso: python nbtools.py <notebook.ipynb>   → ejecuta y guarda con salidas
    print(execute(sys.argv[1]))
