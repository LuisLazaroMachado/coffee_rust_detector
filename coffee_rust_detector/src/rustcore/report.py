"""Evaluación de cada candidato con resultados en caché (artifacts/results/<nombre>/)."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import ART
from .evaluate import binary_report, seg_outputs
from .train import (load_classifier, load_segmenter, make_loader, predict_classifier, splits)

RES = ART / "results"


def _band(y, s, t, target=0.99, min_width=0.2):
    """Banda 'no concluyente' alrededor del umbral t, calibrada en validación.
    t_alto: menor valor desde el cual la precisión de "roya" es ≥ target.
    t_bajo: mayor valor bajo el cual el VPN de "sin roya" es ≥ target.
    Si la validación es tan limpia que la banda queda más angosta que min_width, se ensancha alrededor de t
    hasta min_width: en campo las fotos serán más difíciles que en validación (decisión conservadora)."""
    ts = np.linspace(0.01, 0.99, 99)
    hi = next((u for u in ts if (s >= u).sum() > 0 and y[s >= u].mean() >= target), 0.99)
    lo = next((u for u in ts[::-1] if (s <= u).sum() > 0 and (1 - y[s <= u]).mean() >= target), 0.01)
    lo, hi = min(lo, t), max(hi, t)
    if hi - lo < min_width:
        lo, hi = max(0.01, t - min_width / 2), min(0.99, t + min_width / 2)
    return float(lo), float(hi)


def choose_band(y, s, t, max_nc=0.10):
    """Elige el criterio de certeza más alto (99 %, 98 %, 97 %, 95 %) cuya banda deja como máximo max_nc
    de las fotos de VALIDACIÓN como 'no concluyente'. Equilibra seguridad del diagnóstico y no pedir
    otra foto demasiadas veces al agricultor."""
    for target in (0.99, 0.98, 0.97, 0.95):
        lo, hi = _band(y, s, t, target=target)
        if ((s > lo) & (s < hi)).mean() <= max_nc:
            return (lo, hi), dict(certeza=target, no_concluyente_val=float(((s > lo) & (s < hi)).mean()))
    lo, hi = _band(y, s, t, target=0.95)
    return (lo, hi), dict(certeza=0.95, no_concluyente_val=float(((s > lo) & (s < hi)).mean()))


def sap_breakdown(df, score, t):
    out = {}
    for clase in ("roya", "sana", "ojo_de_gallo"):
        m = (df.clase == clase).values
        out[clase] = dict(n=int(m.sum()), marcadas_como_roya=float((score[m] >= t).mean()))
    return out


def evaluate_model(name: str, kind: str, force: bool = False, rust_t: float = 0.5, out_name: str | None = None) -> dict:
    out = RES / (out_name or name)
    if (out / "metrics.json").exists() and not force:
        return json.loads((out / "metrics.json").read_text())
    out.mkdir(parents=True, exist_ok=True)
    idx = pd.read_csv(ART / "index" / "index.csv")
    _, va, te, ex = splits(idx)
    res = dict(name=name, kind=kind)
    preds = []
    if kind == "seg":
        model, ck = load_segmenter(name)
        res["best_epoch"] = ck["epoch"]
        outs = {s: seg_outputs(model, d, rust_t=rust_t) for s, d in (("val", va), ("test", te), ("external", ex))}
        res["umbral_pixel_roya"] = rust_t
        # Dos reglas de presencia: cabeza de clasificación vs. % segmentado. Se elige en validación.
        y_va = va.roya.values
        C, pct, _ = outs["val"]
        from .evaluate import choose_threshold
        cand = {"cabeza_clasificacion": (C, choose_threshold(y_va, C)),
                "pct_segmentado": (pct / 100, choose_threshold(y_va, pct / 100))}
        f1s = {k: binary_report(y_va, s, t)["f1"] for k, (s, t) in cand.items()}
        rule = max(f1s, key=f1s.get)
        t = cand[rule][1]
        res.update(regla_presencia=rule, umbral=t, f1_val_por_regla=f1s)
        score = lambda split: outs[split][0] if rule == "cabeza_clasificacion" else outs[split][1] / 100
        res["banda_no_concluyente"], res["banda_criterio"] = choose_band(y_va, score("val"), t)
        for split, d in (("test", te), ("external", ex)):
            s = score(split)
            res[f"{split}_global"] = binary_report(d.roya.values, s, t)
            if split == "test":
                res["test_por_fuente"] = {src: binary_report(d.roya.values[m], s[m], t)
                                          for src in d.source.unique() for m in [(d.source == src).values]}
                pm = outs["test"][2]
                pm.to_csv(out / "pixel_metrics_test_CLD.csv", index=False)
                res["pixel_test_CLD"] = dict(dice_hoja=pm.dice_hoja.mean(), dice_roya=pm.dice_roya.mean(),
                                             iou_roya=pm.iou_roya.mean(),
                                             mae_pct=(pm.pct_real - pm.pct_pred).abs().mean(),
                                             mae_pct_con_roya=(pm.pct_real - pm.pct_pred).abs()[pm.pct_real > 0].mean(),
                                             grado_exactitud=(pm.grado_real == pm.grado_pred).mean(),
                                             grado_dentro_de_1=((pm.grado_real - pm.grado_pred).abs() <= 1).mean())
                from sklearn.metrics import precision_recall_fscore_support as _prf
                P_, R_, F_, S_ = _prf(pm.grado_real, pm.grado_pred, labels=[0, 1, 2, 3, 4], zero_division=0)
                res["f1_por_nivel_test_CLD"] = {str(l): dict(precision=float(P_[l]), recall=float(R_[l]), f1=float(F_[l]), n=int(S_[l]))
                                                for l in range(5)}
            else:
                res["saposoa_por_clase"] = sap_breakdown(d, s, t)
            preds.append(pd.DataFrame(dict(key=d.key.values, split=split, source=d.source.values, roya=d.roya.values,
                                           clase=d.clase.values, score=s, pct_pred=outs[split][1],
                                           p_cls=outs[split][0])))
    else:
        model = load_classifier(name)
        from .evaluate import choose_threshold
        C_va = predict_classifier(model, make_loader(va, False, 16, workers=0))
        t = choose_threshold(va.roya.values, C_va)
        res.update(regla_presencia="clasificador", umbral=t, banda_no_concluyente=choose_band(va.roya.values, C_va, t)[0])
        for split, d in (("test", te), ("external", ex)):
            s = predict_classifier(model, make_loader(d, False, 16, workers=0))
            res[f"{split}_global"] = binary_report(d.roya.values, s, t)
            if split == "test":
                res["test_por_fuente"] = {src: binary_report(d.roya.values[m], s[m], t)
                                          for src in d.source.unique() for m in [(d.source == src).values]}
            else:
                res["saposoa_por_clase"] = sap_breakdown(d, s, t)
            preds.append(pd.DataFrame(dict(key=d.key.values, split=split, source=d.source.values, roya=d.roya.values,
                                           clase=d.clase.values, score=s)))
    pd.concat(preds).to_csv(out / "predictions.csv", index=False)
    (out / "metrics.json").write_text(json.dumps(res, indent=1, default=float))
    return res
