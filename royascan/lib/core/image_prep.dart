import 'dart:isolate';
import 'dart:math' as math;
import 'dart:typed_data';
import 'dart:ui' as ui;

const int kSize = 640;
const List<double> _mean = [0.485, 0.456, 0.406];
const List<double> _std = [0.229, 0.224, 0.225];

/// Foto preparada para el modelo: 640×640 con letterbox (igual que `rustcore.data.letterbox`).
class PreparedImage {
  PreparedImage(this.rgba, this.padX, this.padY, this.contentW, this.contentH);

  final Uint8List rgba; // 640*640*4, relleno negro opaco
  final int padX, padY, contentW, contentH;
}

class QualityReport {
  QualityReport(this.sharpness, this.darkPct, this.brightPct);

  final double sharpness, darkPct, brightPct;
}

/// Decodifica la foto con el decodificador nativo (rápido) reduciéndola directamente a lado mayor 640,
/// y la centra en un lienzo negro de 640×640.
Future<PreparedImage> prepareImage(Uint8List encoded) async {
  final buffer = await ui.ImmutableBuffer.fromUint8List(encoded);
  final desc = await ui.ImageDescriptor.encoded(buffer);
  final s = kSize / math.max(desc.width, desc.height);
  final nw = math.max(1, (desc.width * s).round());
  final nh = math.max(1, (desc.height * s).round());
  final codec = await desc.instantiateCodec(targetWidth: nw, targetHeight: nh);
  final frame = await codec.getNextFrame();
  final bd = await frame.image.toByteData(format: ui.ImageByteFormat.rawRgba);
  frame.image.dispose();
  codec.dispose();
  desc.dispose();
  buffer.dispose();
  final src = bd!.buffer.asUint8List();
  final padX = (kSize - nw) ~/ 2, padY = (kSize - nh) ~/ 2;
  final out = Uint8List(kSize * kSize * 4);
  for (var i = 3; i < out.length; i += 4) {
    out[i] = 255;
  }
  for (var y = 0; y < nh; y++) {
    final so = y * nw * 4, dO = ((y + padY) * kSize + padX) * 4;
    out.setRange(dO, dO + nw * 4, src, so);
  }
  return PreparedImage(out, padX, padY, nw, nh);
}

/// Entrada del modelo: NHWC float32 normalizado como ImageNet (pixel/255, luego (x-media)/desv).
Float32List toModelInput(Uint8List rgba) {
  final out = Float32List(kSize * kSize * 3);
  for (var i = 0, j = 0; i < rgba.length; i += 4, j += 3) {
    out[j] = (rgba[i] / 255.0 - _mean[0]) / _std[0];
    out[j + 1] = (rgba[i + 1] / 255.0 - _mean[1]) / _std[1];
    out[j + 2] = (rgba[i + 2] / 255.0 - _mean[2]) / _std[2];
  }
  return out;
}

/// Indicadores de calidad sobre la foto real (sin el relleno), igual que el notebook 05:
/// varianza del Laplaciano (nitidez), % de píxeles oscuros (<20) y quemados (>245).
QualityReport measureQuality(PreparedImage p) {
  const e = 3; // erosión 7×7 → 3 px por lado
  final x0 = p.padX + e, x1 = p.padX + p.contentW - e;
  final y0 = p.padY + e, y1 = p.padY + p.contentH - e;
  final g = Float64List(kSize * kSize);
  for (var y = p.padY; y < p.padY + p.contentH; y++) {
    for (var x = p.padX; x < p.padX + p.contentW; x++) {
      final i = (y * kSize + x) * 4;
      // Gris con la misma fórmula que OpenCV (0.299 R + 0.587 G + 0.114 B), redondeado a entero
      g[y * kSize + x] =
          (0.299 * p.rgba[i] + 0.587 * p.rgba[i + 1] + 0.114 * p.rgba[i + 2])
              .roundToDouble();
    }
  }
  var n = 0, dark = 0, bright = 0;
  double sum = 0, sum2 = 0;
  for (var y = y0; y < y1; y++) {
    for (var x = x0; x < x1; x++) {
      final k = y * kSize + x;
      final v = g[k];
      final lap = g[k - 1] + g[k + 1] + g[k - kSize] + g[k + kSize] - 4 * v;
      sum += lap;
      sum2 += lap * lap;
      if (v < 20) dark++;
      if (v > 245) bright++;
      n++;
    }
  }
  if (n == 0) return QualityReport(0, 100, 0);
  final mean = sum / n;
  return QualityReport(
    sum2 / n - mean * mean,
    100 * dark / n,
    100 * bright / n,
  );
}

Future<QualityReport> measureQualityAsync(PreparedImage p) =>
    Isolate.run(() => measureQuality(p));
Future<Float32List> toModelInputAsync(Uint8List rgba) =>
    Isolate.run(() => toModelInput(rgba));
