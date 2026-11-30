"""De las salidas del modelo a lo que muestra la app: estado, %, nivel, confianza, semáforo, mapa de calor y recuadros."""
from __future__ import annotations

import cv2
import numpy as np

from .severity import ESTADO_HOJA, GRADOS, grado

LEAF_T, RUST_T = 0.5, 0.25          # umbral de píxel de roya calibrado en validación (scripts/finetune_severe.py)
OTRA_PCT = 1.0                      # % de hoja con "otra afección" para avisar de una mancha no reconocida
NIVEL_RANGO = {0: (0, 0.1), 1: (0.1, 5), 2: (5, 10), 3: (10, 20), 4: (20, 100)}


def _pct(p_hoja, p_roya, t):
    hoja = p_hoja > LEAF_T
    roya = (p_roya > t) & cv2.dilate(hoja.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    hp = int((hoja | roya).sum())
    return (100.0 * roya.sum() / hp if hp else 0.0), hoja, roya, hp


def confianza_nivel(lo: float, hi: float, nivel: int) -> float:
    """Fracción del rango plausible del % [lo, hi] que cae dentro del nivel asignado."""
    a, b = NIVEL_RANGO[nivel]
    if hi - lo < 1e-6:
        return 1.0
    return float(max(0.0, min(hi, b) - max(lo, a)) / (hi - lo))


def analyze(p_hoja: np.ndarray, p_roya: np.ndarray, p_presence: float, min_area_px: int = 6,
            t_low: float = 0.35, t_high: float = 0.65, rust_t: float = RUST_T,
            p_otra: np.ndarray | None = None, enfermedades: dict | None = None,
            umbrales_enf: dict | None = None) -> dict:
    """p_hoja, p_roya, p_otra: probabilidades por píxel (H, W). p_presence: prob. de roya de la hoja.
    enfermedades: {"minador": p, "phoma": p, "ojo_de_gallo": p} (opcional)."""
    pct, hoja, roya, hoja_px = _pct(p_hoja, p_roya, rust_t)
    # Rango plausible del %: umbral de píxel más estricto (lo) y más permisivo (hi)
    lo = _pct(p_hoja, p_roya, min(0.9, rust_t + 0.25))[0]
    hi = _pct(p_hoja, p_roya, max(0.05, rust_t - 0.15))[0]
    n, lab, stats, _ = cv2.connectedComponentsWithStats(roya.astype(np.uint8), 8)
    boxes = [(int(x), int(y), int(x + w), int(y + h), float(p_roya[lab == k].max()))
             for k, (x, y, w, h, a) in enumerate(stats) if k > 0 and a >= min_area_px]
    if p_presence >= t_high:
        estado = "roya"
    elif p_presence <= t_low:
        estado = "sin_roya"
    else:
        estado = "no_concluyente"
    # Reglas de presentación para la app:
    #  - Si se confirma roya, el nivel mínimo es 1 ("Leve"): decir "nivel 0 = sin roya" junto a "ROYA" se contradice.
    #  - El mapa de calor y los recuadros de roya solo se muestran cuando el diagnóstico es "roya".
    es_roya = estado == "roya"
    nivel = max(1, grado(pct)) if es_roya else 0
    # Otras enfermedades: se muestran solo si superan su umbral (calibrado en validación)
    enf_visibles = {}
    if enfermedades:
        u = umbrales_enf or {}
        enf_visibles = {k: float(v) for k, v in enfermedades.items() if v >= u.get(k, 0.5)}
    otra_pct = 0.0
    if p_otra is not None and hoja_px:
        otra_pct = 100.0 * ((p_otra > 0.5) & hoja).sum() / hoja_px
    aviso_otra = (not es_roya) and not enf_visibles and otra_pct >= OTRA_PCT
    return dict(estado=estado, p_roya=float(p_presence), pct_roya=float(pct),
                pct_rango=(float(min(lo, pct)), float(max(hi, pct))),
                nivel=nivel, nivel_nombre=GRADOS[nivel][0], semaforo=GRADOS[nivel][2], estado_hoja=ESTADO_HOJA[nivel],
                confianza_nivel=confianza_nivel(min(lo, pct), max(hi, pct), nivel) if es_roya else None,
                grado=nivel, boxes=boxes if es_roya else [],
                heatmap=p_roya * (hoja | roya) if es_roya else np.zeros_like(p_roya), hoja_px=hoja_px,
                enfermedades=enfermedades or {}, enfermedades_visibles=enf_visibles,
                otra_pct=float(otra_pct), aviso_otra_afeccion=bool(aviso_otra))


def overlay(img_rgb: np.ndarray, heat: np.ndarray, boxes=(), alpha: float = 0.45) -> np.ndarray:
    h = cv2.applyColorMap((np.clip(heat, 0, 1) * 255).astype(np.uint8), cv2.COLORMAP_JET)[:, :, ::-1]
    m = (heat > 0.15)[..., None]
    out = np.where(m, (img_rgb * (1 - alpha) + h * alpha).astype(np.uint8), img_rgb)
    for x1, y1, x2, y2, _ in boxes:
        cv2.rectangle(out, (x1, y1), (x2, y2), (255, 255, 0), 2)
    return out
