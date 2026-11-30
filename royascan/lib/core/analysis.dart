import 'dart:isolate';
import 'dart:math' as math;
import 'dart:typed_data';

import 'image_prep.dart' show kSize;
import 'severity.dart';

/// Resultado del análisis de una hoja. Replica `rustcore.postprocess.analyze` (Python).
class Analysis {
  Analysis({
    required this.state,
    required this.pRust,
    required this.pct,
    required this.pctLow,
    required this.pctHigh,
    required this.level,
    required this.levelConfidence,
    required this.boxes,
    required this.heatRgba,
    required this.diseases,
    required this.visibleDiseases,
    required this.otherPct,
    required this.unknownSpots,
    required this.leafSharpness,
    required this.leafBrightness,
    required this.leafBurntPct,
    required this.leafPx,
  });

  final String state; // roya | sin_roya | no_concluyente
  final double pRust, pct, pctLow, pctHigh;
  final int level;
  final double? levelConfidence;
  final List<List<int>> boxes; // [x1, y1, x2, y2] en 640×640
  final Uint8List
  heatRgba; // capa del mapa de calor (transparente donde no hay roya)
  final Map<String, double> diseases, visibleDiseases;
  final double otherPct;
  final bool unknownSpots;
  // Calidad de la foto medida SOBRE LA HOJA (notebook 05): nitidez, brillo medio y % de píxeles quemados
  final double leafSharpness, leafBrightness, leafBurntPct;
  final int leafPx;

  bool get isRust => state == 'roya';
}

class AnalysisParams {
  AnalysisParams({
    required this.seg,
    required this.rgba,
    required this.pRust,
    required this.diseaseProbs,
    required this.diseaseNames,
    required this.diseaseThresholds,
    required this.leafT,
    required this.rustT,
    required this.bandLow,
    required this.bandHigh,
  });

  final Float32List seg; // NHWC 640×640×3: hoja, roya, otra
  final Uint8List
  rgba; // foto 640×640 RGBA (para medir la calidad sobre la hoja)
  final double pRust;
  final List<double> diseaseProbs;
  final List<String> diseaseNames;
  final Map<String, double> diseaseThresholds;
  final double leafT, rustT, bandLow, bandHigh;
}

const double _otherPctAlert = 1.0;
const int _minBoxArea = 6;
const int _n = kSize * kSize;

Uint8List _dilate5(Uint8List m) {
  // Dilatación 5×5 separable (máximo horizontal y luego vertical), como cv2.dilate con kernel de unos.
  final h = Uint8List(_n), out = Uint8List(_n);
  for (var y = 0; y < kSize; y++) {
    for (var x = 0; x < kSize; x++) {
      var v = 0;
      for (var d = -2; d <= 2 && v == 0; d++) {
        final xx = x + d;
        if (xx >= 0 && xx < kSize && m[y * kSize + xx] == 1) v = 1;
      }
      h[y * kSize + x] = v;
    }
  }
  for (var y = 0; y < kSize; y++) {
    for (var x = 0; x < kSize; x++) {
      var v = 0;
      for (var d = -2; d <= 2 && v == 0; d++) {
        final yy = y + d;
        if (yy >= 0 && yy < kSize && h[yy * kSize + x] == 1) v = 1;
      }
      out[y * kSize + x] = v;
    }
  }
  return out;
}

Analysis analyze(AnalysisParams p) {
  final leaf = Uint8List(_n);
  for (var i = 0; i < _n; i++) {
    leaf[i] = p.seg[i * 3] > p.leafT ? 1 : 0;
  }
  final leafDil = _dilate5(leaf);

  (double, Uint8List, int) pctAt(double t) {
    final rust = Uint8List(_n);
    var leafPx = 0, rustPx = 0;
    for (var i = 0; i < _n; i++) {
      final r = (p.seg[i * 3 + 1] > t && leafDil[i] == 1) ? 1 : 0;
      rust[i] = r;
      if (r == 1) rustPx++;
      if (r == 1 || leaf[i] == 1) leafPx++;
    }
    return (leafPx > 0 ? 100.0 * rustPx / leafPx : 0.0, rust, leafPx);
  }

  final (pct, rust, leafPx) = pctAt(p.rustT);
  final lo = math.min(pctAt(math.min(0.9, p.rustT + 0.25)).$1, pct);
  final hi = math.max(pctAt(math.max(0.05, p.rustT - 0.15)).$1, pct);

  final state = p.pRust >= p.bandHigh
      ? 'roya'
      : (p.pRust <= p.bandLow ? 'sin_roya' : 'no_concluyente');
  final isRust = state == 'roya';
  final level = isRust ? math.max(1, levelFromPct(pct)) : 0;

  double? conf;
  if (isRust) {
    final r = kLevelRange[level]!;
    conf = (hi - lo) < 1e-6
        ? 1.0
        : math.max(0.0, math.min(hi, r[1]) - math.max(lo, r[0])) / (hi - lo);
  }

  // Recuadros: componentes conexas (8 vecinos) de la máscara de roya con área ≥ 6 px
  final boxes = <List<int>>[];
  if (isRust) {
    final seen = Uint8List(_n);
    final stack = <int>[];
    for (var i = 0; i < _n; i++) {
      if (rust[i] == 0 || seen[i] == 1) continue;
      var x1 = kSize, y1 = kSize, x2 = 0, y2 = 0, area = 0;
      stack.add(i);
      seen[i] = 1;
      while (stack.isNotEmpty) {
        final k = stack.removeLast();
        final x = k % kSize, y = k ~/ kSize;
        area++;
        if (x < x1) x1 = x;
        if (y < y1) y1 = y;
        if (x > x2) x2 = x;
        if (y > y2) y2 = y;
        for (var dy = -1; dy <= 1; dy++) {
          for (var dx = -1; dx <= 1; dx++) {
            final xx = x + dx, yy = y + dy;
            if (xx < 0 || yy < 0 || xx >= kSize || yy >= kSize) continue;
            final kk = yy * kSize + xx;
            if (rust[kk] == 1 && seen[kk] == 0) {
              seen[kk] = 1;
              stack.add(kk);
            }
          }
        }
      }
      if (area >= _minBoxArea) boxes.add([x1, y1, x2 + 1, y2 + 1]);
    }
  }

  // Mapa de calor: probabilidad de roya dentro de la hoja, paleta tipo "jet", transparente si < 0,15
  final heat = Uint8List(_n * 4);
  if (isRust) {
    for (var i = 0; i < _n; i++) {
      if (leaf[i] == 0 && rust[i] == 0) continue;
      final v = p.seg[i * 3 + 1];
      if (v <= 0.15) continue;
      final r = (255 * (1.5 - (4 * v - 3).abs())).clamp(0, 255).toInt();
      final g = (255 * (1.5 - (4 * v - 2).abs())).clamp(0, 255).toInt();
      final b = (255 * (1.5 - (4 * v - 1).abs())).clamp(0, 255).toInt();
      heat[i * 4] = r;
      heat[i * 4 + 1] = g;
      heat[i * 4 + 2] = b;
      heat[i * 4 + 3] = 115; // ≈ 45 % de opacidad
    }
  }

  final diseases = <String, double>{};
  final visible = <String, double>{};
  for (var k = 0; k < p.diseaseNames.length; k++) {
    final name = p.diseaseNames[k];
    diseases[name] = p.diseaseProbs[k];
    if (p.diseaseProbs[k] >= (p.diseaseThresholds[name] ?? 0.5))
      visible[name] = p.diseaseProbs[k];
  }
  var otherPx = 0;
  for (var i = 0; i < _n; i++) {
    if (leaf[i] == 1 && p.seg[i * 3 + 2] > 0.5) otherPx++;
  }
  final otherPct = leafPx > 0 ? 100.0 * otherPx / leafPx : 0.0;

  // Calidad sobre la hoja: máscara de hoja erosionada 7×7 (3 px), igual que el notebook 05
  final inner = Uint8List(_n);
  for (var y = 3; y < kSize - 3; y++) {
    for (var x = 3; x < kSize - 3; x++) {
      var ok = 1;
      for (var dy = -3; dy <= 3 && ok == 1; dy++) {
        for (var dx = -3; dx <= 3; dx++) {
          if (leaf[(y + dy) * kSize + x + dx] == 0) {
            ok = 0;
            break;
          }
        }
      }
      inner[y * kSize + x] = ok;
    }
  }
  final gray = Float64List(_n);
  for (var i = 0; i < _n; i++) {
    gray[i] =
        (0.299 * p.rgba[i * 4] +
                0.587 * p.rgba[i * 4 + 1] +
                0.114 * p.rgba[i * 4 + 2])
            .roundToDouble();
  }
  var qn = 0, burnt = 0;
  double lsum = 0, lsum2 = 0, bsum = 0;
  for (var y = 1; y < kSize - 1; y++) {
    for (var x = 1; x < kSize - 1; x++) {
      final k = y * kSize + x;
      if (inner[k] == 0) continue;
      final v = gray[k];
      final lap =
          gray[k - 1] + gray[k + 1] + gray[k - kSize] + gray[k + kSize] - 4 * v;
      lsum += lap;
      lsum2 += lap * lap;
      bsum += v;
      if (v > 245) burnt++;
      qn++;
    }
  }
  final lmean = qn > 0 ? lsum / qn : 0.0;

  return Analysis(
    leafSharpness: qn > 0 ? lsum2 / qn - lmean * lmean : 0,
    leafBrightness: qn > 0 ? bsum / qn : 0,
    leafBurntPct: qn > 0 ? 100.0 * burnt / qn : 0,
    leafPx: qn,
    state: state,
    pRust: p.pRust,
    pct: pct,
    pctLow: lo,
    pctHigh: hi,
    level: level,
    levelConfidence: conf,
    boxes: boxes,
    heatRgba: heat,
    diseases: diseases,
    visibleDiseases: visible,
    otherPct: otherPct,
    unknownSpots: !isRust && visible.isEmpty && otherPct >= _otherPctAlert,
  );
}

Future<Analysis> analyzeAsync(AnalysisParams p) =>
    Isolate.run(() => analyze(p));
