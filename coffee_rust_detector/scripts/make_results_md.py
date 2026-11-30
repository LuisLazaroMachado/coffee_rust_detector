"""Genera RESULTADOS.md a partir de los resultados guardados (las cifras no se escriben a mano)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "artifacts" / "results"
CK = ROOT / "artifacts" / "checkpoints"
EXP = ROOT / "artifacts" / "export"
rd = lambda p: json.loads(p.read_text(encoding="utf-8")) if p.exists() else None

w = rd(RES / "FINAL" / "metrics.json")
H = rd(CK / "D_cabeza_enfermedades" / "metrics.json")
card, par, gates = rd(EXP / "model_card.json"), rd(EXP / "parity.json"), rd(EXP / "quality_gates.json")
M = {p.parent.name: rd(p) for p in RES.glob("*/metrics.json") if p.parent.name != "FINAL"}
pc = lambda v: f"{100 * v:.1f} %"
ok = lambda v, t: "✅" if v >= t else "❌"
g, e, px = w["test_global"], w["external_global"], w["pixel_test_CLD"]
NOM = {"0": "Sin roya", "1": "Leve (≤ 5 %)", "2": "Moderada (5–10 %)", "3": "Severa (10–20 %)", "4": "Muy severa (≥ 20 %)"}

L = ["# Resultados del modelo de RoyaScan\n",
     f"Modelo final: **U-Net + MobileNetV4** (C1), con umbral de píxel de roya **{w['umbral_pixel_roya']}** calibrado en validación, "
     "más una **cabeza de enfermedades** (minador, phoma, ojo de gallo).\n",
     "## Detección de roya: metas del informe (OE4-I1)\n",
     "| Métrica | Meta | Test interno | Saposoa (Perú, nunca visto) |", "|---|---|---|---|",
     f"| F1 | ≥ 70 % | {pc(g['f1'])} {ok(g['f1'], .7)} | {pc(e['f1'])} {ok(e['f1'], .7)} |",
     f"| Precision | ≥ 70 % | {pc(g['precision'])} {ok(g['precision'], .7)} | {pc(e['precision'])} {ok(e['precision'], .7)} |",
     f"| Especificidad | ≥ 75 % | {pc(g['especificidad'])} {ok(g['especificidad'], .75)} | {pc(e['especificidad'])} {ok(e['especificidad'], .75)} |",
     f"| Recall | — | {pc(g['recall'])} | {pc(e['recall'])} |",
     f"| AUC | — | {g['auc']:.3f} | {e['auc']:.3f} |\n",
     "## Nivel de severidad (escala del equipo)\n",
     "Escala: 0 sin roya · 1 ≤ 5 % · 2 5–10 % · 3 10–20 % · 4 ≥ 20 %. Se mide en el test con la roya marcada por expertos.\n",
     "| Nivel | Hojas en test | Precision | Recall | F1 | Meta informe (F1 ≥ 60 %) |", "|---|---|---|---|---|---|"]
for k, v in w["f1_por_nivel_test_CLD"].items():
    meta = "sin fotos" if v["n"] == 0 else ok(v["f1"], .6)
    L.append(f"| {k} · {NOM[k]} | {v['n']} | {pc(v['precision'])} | {pc(v['recall'])} | {pc(v['f1'])} | {meta} |")
L += ["",
      f"- Error absoluto medio del %: **{px['mae_pct']:.2f} puntos** (solo hojas con roya: {px['mae_pct_con_roya']:.2f})",
      f"- Nivel exacto: {pc(px['grado_exactitud'])} · nivel con error de a lo más 1: {pc(px['grado_dentro_de_1'])}",
      "- Limitación: hay pocas hojas de los niveles 2–3 y **ninguna de nivel 4** con máscara de experto. Esos niveles necesitan fotos de campo con el área marcada por una persona.\n",
      "## Confusión con ojo de gallo (Saposoa)\n", "| Clase real | Fotos | Marcadas como roya |", "|---|---|---|"]
for k, v in w["saposoa_por_clase"].items():
    L.append(f"| {k} | {v['n']} | {pc(v['marcadas_como_roya'])} |")
lo, hi = w["banda_no_concluyente"]
L += [f"\n\"No concluyente\": probabilidad de roya entre {lo:.2f} y {hi:.2f} (certeza {w['banda_criterio']['certeza']:.0%}, calibrada en validación).\n"]
if H:
    L += ["## Otras enfermedades (cabeza de enfermedades)\n", "| Enfermedad | Fotos de prueba | Con la enfermedad | Precision | Recall | F1 | AUC |", "|---|---|---|---|---|---|---|"]
    for k, v in H["prueba"].items():
        L.append(f"| {k.replace('_', ' ')} | {v['n']} | {v['positivos']} | {pc(v['precision'])} | {pc(v['recall'])} | {pc(v['f1'])} | {v['auc']:.3f} |")
    L.append("\nOjo de gallo se entrenó y probó solo con fotos de Saposoa (mitades distintas); su desempeño puede bajar con fotos de campo.\n")
L += ["## Comparación de candidatos (umbral de píxel 0,5 para todos)\n",
      "| Candidato | F1 test | F1 Saposoa | Especificidad Saposoa | Ojo de gallo → roya | Error % |", "|---|---|---|---|---|---|"]
for n, r in sorted(M.items()):
    err = r.get("pixel_test_CLD", {}).get("mae_pct")
    L.append(f"| {n} | {pc(r['test_global']['f1'])} | {pc(r['external_global']['f1'])} | {pc(r['external_global']['especificidad'])} | "
             f"{pc(r['saposoa_por_clase']['ojo_de_gallo']['marcadas_como_roya'])} | {f'{err:.2f}' if err is not None else 'no mide %'} |")
if card:
    L += ["\n## Modelo para la app\n", f"- Archivo: `artifacts/export/roya_segmenter.tflite` ({card['variante_tflite']})",
          "- Contrato de entrada/salida, umbrales, escala y reglas: `artifacts/export/model_card.json`"]
if par:
    L += [f"- Tiempo en CPU de PC (LiteRT, 4 hilos): {par['ms_cpu_4hilos']:.0f} ms por foto · tamaño {par['mb']:.1f} MB",
          f"- Diferencia con PyTorch: % medio {par['dif_pct_media']:.3f} puntos · mismo nivel en {pc(par['mismo_grado'])} de las fotos"]
if gates:
    L += ["\n## Límites de calidad de foto (estudio de robustez, notebook 05)\n"] + [f"- {k}: {v}" for k, v in gates.items()]
L += ["\nDetalle completo, gráficos y ejemplos: notebooks 01 a 05."]
(ROOT / "RESULTADOS.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("RESULTADOS.md escrito")
