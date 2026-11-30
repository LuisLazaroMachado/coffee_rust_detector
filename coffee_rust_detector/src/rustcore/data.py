"""Índice unificado de datasets, agrupación de duplicados, splits sin fuga y caché a IMG_SIZE.

Canales de segmentación (cada uno binario, 255 = sin supervisión en ese píxel):
    0 hoja   – todo el tejido foliar (sano + lesiones)
    1 roya   – pústulas de roya
    2 otra   – otras afecciones (minador, phoma, cercospora, coco, ojo de gallo)

Supervisión según la fuente:
    Coffee_leaf_diseases (CLD): máscara completa por píxel (los tres canales).
    BRACOL / CoffeeLeaf-CO-v2: solo recuadros. 'hoja' sin supervisión; 'roya' y 'otra' valen 0 fuera
        de sus recuadros y 255 (desconocido) dentro. Los recuadros de roya se usan además en una
        pérdida MIL: dentro de cada recuadro debe haber al menos un píxel con roya.
    Saposoa: sin máscara ni recuadros; solo etiqueta de hoja (prueba externa, no se entrena con ella).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
from PIL import Image

from . import ART, CACHE, IMG_SIZE, ROOT

CLD_DIR = ROOT / "Coffee_leaf_diseases"
BRACOL_DIR = ROOT / "BRACOL_for_YOLO_Detection" / "BRACOL_REVIEWED_ANNOTATIONS" / "BRACOL_REVIEWED"
COL_DIR = ROOT / "CoffeeLeaf-CO-v2"
SAP_DIR = ROOT / "Coffee_leaf_dataset_by_phytosanitary_class"

BRACOL_RUST, BRACOL_OTHER = {3}, {0, 1, 2}          # Cercospora, Miner, Phoma, Rust
COL_RUST, COL_OTHER = {0}, {1, 2}                    # roya, coco, minador
MASK_COLORS = {"background": (229, 226, 221), "leaf": (67, 101, 6), "miner": (102, 74, 0),
               "rust": (226, 200, 31), "phoma": (58, 31, 0)}
SOURCE_PRIORITY = {"CLD": 0, "CoffeeLeaf": 1, "BRACOL": 2, "Saposoa": 3}   # al deduplicar se conserva la más rica


# ----------------------------------------------------------------------------- lectura
def imread_rgb(path: Path, reduce: int = 1) -> np.ndarray:
    buf = np.fromfile(str(path), dtype=np.uint8)
    flag = {1: cv2.IMREAD_COLOR, 2: cv2.IMREAD_REDUCED_COLOR_2, 4: cv2.IMREAD_REDUCED_COLOR_4}[reduce]
    img = cv2.imdecode(buf, flag)
    if img is None:
        raise OSError(f"no se pudo decodificar {path}")
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


def read_yolo(label_path: Path, rust_ids: set, other_ids: set):
    """Devuelve recuadros normalizados (x1,y1,x2,y2) de roya y de otras afecciones. Acepta polígonos."""
    rust, other = [], []
    if not label_path.exists():
        return rust, other
    for line in label_path.read_text().split("\n"):
        p = line.split()
        if len(p) < 5:
            continue
        c, v = int(float(p[0])), list(map(float, p[1:]))
        if len(v) == 4:                                   # cx cy w h
            cx, cy, w, h = v
            box = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
        else:                                             # polígono x1 y1 x2 y2 ...
            xs, ys = v[0::2], v[1::2]
            box = (min(xs), min(ys), max(xs), max(ys))
        box = tuple(float(np.clip(b, 0, 1)) for b in box)
        if c in rust_ids:
            rust.append(box)
        elif c in other_ids:
            other.append(box)
    return rust, other


# ----------------------------------------------------------------------------- índice
def build_index() -> pd.DataFrame:
    rows = []
    # Coffee_leaf_diseases
    for split in ("train", "test"):
        lab = pd.read_csv(CLD_DIR / f"{split}_classes.csv")
        for r in lab.itertuples():
            rows.append(dict(source="CLD", orig_split=split, path=str(CLD_DIR / "coffee-leaf-diseases" / split / "images" / f"{r.id}.jpg"),
                             mask=str(CLD_DIR / "coffee-leaf-diseases" / split / "masks" / f"{r.id}.png"),
                             roya=int(r.rust), otra=int(r.miner or r.phoma), clase=None, labels=None))
    # BRACOL Reviewed
    for split in ("train", "valid", "test"):
        for img in sorted((BRACOL_DIR / split / "images").glob("*.jpg")):
            lbl = BRACOL_DIR / split / "labels" / (img.stem + ".txt")
            rb, ob = read_yolo(lbl, BRACOL_RUST, BRACOL_OTHER)
            rows.append(dict(source="BRACOL", orig_split="val" if split == "valid" else split, path=str(img), mask=None,
                             roya=int(bool(rb)), otra=int(bool(ob)), clase=None, labels=str(lbl)))
    # CoffeeLeaf-CO-v2
    for split in ("train", "val", "test"):
        for img in sorted((COL_DIR / "images" / split).glob("*.jpg")):
            lbl = COL_DIR / "labels" / split / (img.stem + ".txt")
            rb, ob = read_yolo(lbl, COL_RUST, COL_OTHER)
            rows.append(dict(source="CoffeeLeaf", orig_split=split, path=str(img), mask=None,
                             roya=int(bool(rb)), otra=int(bool(ob)), clase=None, labels=str(lbl)))
    # Saposoa (Perú) – prueba externa
    for folder, clase in (("Roya", "roya"), ("Sanas", "sana"), ("Ojo_Gallo", "ojo_de_gallo")):
        for img in sorted((SAP_DIR / folder).glob("*.jpg")):
            rows.append(dict(source="Saposoa", orig_split="external", path=str(img), mask=None,
                             roya=int(clase == "roya"), otra=int(clase == "ojo_de_gallo"), clase=clase, labels=None))
    return pd.DataFrame(rows)


def add_hashes(df: pd.DataFrame, cache_csv: Path = ART / "index" / "hashes.csv") -> pd.DataFrame:
    """MD5 + pHash por imagen (con caché en disco). Marca las imágenes dañadas."""
    import imagehash
    cache = pd.read_csv(cache_csv).set_index("path") if cache_csv.exists() else pd.DataFrame(columns=["md5", "phash", "ok"])
    out = []
    for p in df.path:
        if p in cache.index:
            out.append(cache.loc[p].to_dict()); continue
        try:
            im = Image.open(p); im.draft("RGB", (256, 256)); im.load()
            out.append(dict(md5=hashlib.md5(Path(p).read_bytes()).hexdigest(), phash=str(imagehash.phash(im.convert("RGB"))), ok=True))
        except Exception:
            out.append(dict(md5="", phash="", ok=False))
    h = pd.DataFrame(out, index=df.index)
    df = pd.concat([df, h], axis=1)
    cache_csv.parent.mkdir(parents=True, exist_ok=True)
    df[["path", "md5", "phash", "ok"]].to_csv(cache_csv, index=False)
    return df


def group_duplicates(df: pd.DataFrame, max_dist: int = 4) -> np.ndarray:
    """Une imágenes idénticas (MD5) o casi idénticas (pHash ≤ max_dist) en grupos (union-find)."""
    n = len(df)
    parent = np.arange(n)

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]; i = parent[i]
        return i

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for _, idx in df.groupby("md5").indices.items():
        for j in idx[1:]:
            union(idx[0], j)
    # pHash solo fuera de Saposoa: sus fotos tienen la misma composición (hoja centrada, fondo uniforme)
    # y el pHash junta hojas distintas (p. ej. "Roya 1270" con "Sana 114"). Saposoa no se usa para
    # entrenar, así que ahí basta con duplicados exactos (MD5).
    bits = np.array([np.unpackbits(np.frombuffer(bytes.fromhex(h), dtype=np.uint8)) for h in df.phash])
    sap = (df.source == "Saposoa").values
    for i in np.nonzero(~sap)[0]:
        d = (bits[i + 1:] != bits[i]).sum(1)
        for j in np.nonzero(d <= max_dist)[0] + i + 1:
            if not sap[j]:
                union(i, j)
    return np.array([find(i) for i in range(n)])


def assign_splits(df: pd.DataFrame, val_frac: float = 0.15, seed: int = 42) -> pd.DataFrame:
    """Split final por grupo de duplicados: test > val > train. Un representante por grupo."""
    df = df.copy()
    rng = np.random.default_rng(seed)
    final = {}
    for g, sub in df.groupby("group"):
        s = set(sub.orig_split)
        if "external" in s:
            final[g] = "external"
        elif "test" in s:
            final[g] = "test"
        elif "val" in s:
            final[g] = "val"
        elif set(sub.source) == {"CLD"} and rng.random() < val_frac:   # CLD no trae val: se crea
            final[g] = "val"
        else:
            final[g] = "train"
    df["split"] = df.group.map(final)
    df["prio"] = df.source.map(SOURCE_PRIORITY)
    rep = df.sort_values(["group", "prio"]).groupby("group").head(1).index
    df["keep"] = df.index.isin(rep)
    return df.drop(columns="prio")


# ----------------------------------------------------------------------------- caché
def letterbox_params(w: int, h: int, size: int = IMG_SIZE):
    s = size / max(w, h)
    nw, nh = round(w * s), round(h * s)
    return s, nw, nh, (size - nw) // 2, (size - nh) // 2


def letterbox(img: np.ndarray, size: int = IMG_SIZE, interp=cv2.INTER_AREA, fill=0):
    h, w = img.shape[:2]
    _, nw, nh, px, py = letterbox_params(w, h, size)
    r = cv2.resize(img, (nw, nh), interpolation=interp)
    out = np.full((size, size) + img.shape[2:], fill, dtype=img.dtype)
    out[py:py + nh, px:px + nw] = r
    return out, (px, py, nw, nh)


def cld_maps(mask_path: str):
    """Mapas binarios a resolución completa desde la máscara a color de CLD y % real de roya."""
    m = np.asarray(Image.open(mask_path).convert("RGB"))
    eq = {k: np.all(m == c, axis=-1) for k, c in MASK_COLORS.items()}
    hoja = eq["leaf"] | eq["rust"] | eq["miner"] | eq["phoma"]
    roya, otra = eq["rust"], eq["miner"] | eq["phoma"]
    pct = 100.0 * roya.sum() / max(hoja.sum(), 1)
    return hoja, roya, otra, pct


def cache_sample(row, size: int = IMG_SIZE) -> dict:
    """Guarda imagen letterbox (jpg) y objetivos (npz) en CACHE. Devuelve metadatos."""
    key = f"{row.source}_{row.orig_split}_{Path(row.path).stem}".replace(" ", "_")
    jpg, npz = CACHE / f"{key}.jpg", CACHE / f"{key}.npz"
    meta = dict(key=key, pct_roya=np.nan)
    if jpg.exists() and npz.exists():                       # ya en caché: solo se recalculan metadatos
        if row.source == "CLD":
            meta["pct_roya"] = cld_maps(row.mask)[3]
        z = np.load(npz)
        im = Image.open(row.path)
        meta.update(orig_w=im.size[0], orig_h=im.size[1], n_rust_boxes=len(z["rust_boxes"]))
        return meta
    reduce = 4 if row.source == "Saposoa" else 1
    img = imread_rgb(Path(row.path), reduce=reduce)
    h, w = img.shape[:2]
    lb, (px, py, nw, nh) = letterbox(img, size)
    targets = np.zeros((3, size, size), np.uint8)          # 0 = no; 1..254 suave; 255 = ignorar
    rust_boxes = []
    if row.source == "CLD":
        hoja, roya, otra, pct = cld_maps(row.mask)
        meta["pct_roya"] = pct
        for c, m in enumerate((hoja, roya, otra)):
            soft, _ = letterbox(m.astype(np.float32), size, interp=cv2.INTER_AREA, fill=0)
            targets[c] = np.round(soft * 254).astype(np.uint8)   # conserva el área de manchas pequeñas
    elif row.source in ("BRACOL", "CoffeeLeaf"):
        ids = (BRACOL_RUST, BRACOL_OTHER) if row.source == "BRACOL" else (COL_RUST, COL_OTHER)
        rb, ob = read_yolo(Path(row.labels), *ids)
        targets[0] = 255                                        # hoja: sin supervisión
        for c, boxes in ((1, rb), (2, ob)):
            for x1, y1, x2, y2 in boxes:
                X1, Y1 = int(px + x1 * nw), int(py + y1 * nh)
                X2, Y2 = int(np.ceil(px + x2 * nw)), int(np.ceil(py + y2 * nh))
                targets[c, Y1:Y2, X1:X2] = 255
        rust_boxes = [[px + x1 * nw, py + y1 * nh, px + x2 * nw, py + y2 * nh] for x1, y1, x2, y2 in rb]
    else:                                                       # Saposoa: sin supervisión espacial
        targets[:] = 255
    CACHE.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(jpg), cv2.cvtColor(lb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 95])
    np.savez_compressed(npz, targets=targets, rust_boxes=np.array(rust_boxes, np.float32).reshape(-1, 4))
    meta.update(orig_w=w * reduce, orig_h=h * reduce, n_rust_boxes=len(rust_boxes))
    return meta


def build_all(force: bool = False) -> pd.DataFrame:
    """Pipeline completo. Devuelve el índice final (también se guarda en artifacts/index/index.csv)."""
    out_csv = ART / "index" / "index.csv"
    if out_csv.exists() and not force:
        return pd.read_csv(out_csv)
    df = add_hashes(build_index())
    bad = df[~df.ok.astype(bool)]
    df = df[df.ok.astype(bool)].reset_index(drop=True)
    df["group"] = group_duplicates(df)
    df = assign_splits(df)
    metas = []
    for row in df.itertuples():
        metas.append(cache_sample(row) if row.keep else dict(key=None, pct_roya=np.nan))
    df = pd.concat([df, pd.DataFrame(metas, index=df.index)], axis=1)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_csv, index=False)
    bad.to_csv(ART / "index" / "excluidas_danadas.csv", index=False)
    return df
