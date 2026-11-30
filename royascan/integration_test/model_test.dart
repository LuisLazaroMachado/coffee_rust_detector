import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:royascan/core/analysis.dart';
import 'package:royascan/core/config.dart';
import 'package:royascan/core/detector.dart';
import 'package:royascan/core/image_prep.dart';

/// Prueba en el dispositivo: corre el pipeline completo (decodificar → letterbox → LiteRT → análisis)
/// sobre fotos reales incluidas en la app, y mide los tiempos. Los resultados se comparan con Python.
void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('modelo LiteRT dentro de Android', (tester) async {
    await tester.runAsync(() async {
      final c = await ModelConfig.load();
      final det = await Detector.load();
      for (final name in ['bien', 'borrosa', 'oscura', 'lejos']) {
        final bytes = (await rootBundle.load('assets/guide/$name.jpg')).buffer.asUint8List();
        final sw = Stopwatch()..start();
        final prep = await prepareImage(bytes);
        final tPrep = sw.elapsedMilliseconds;
        final out = await det.run(toModelInput(prep.rgba));
        final tModel = sw.elapsedMilliseconds - tPrep;
        final a = analyze(AnalysisParams(
          seg: out.seg,
          rgba: prep.rgba,
          pRust: out.pRust,
          diseaseProbs: out.diseases,
          diseaseNames: c.diseases,
          diseaseThresholds: c.diseaseThresholds,
          leafT: c.pixelLeaf,
          rustT: c.pixelRust,
          bandLow: c.bandLow,
          bandHigh: c.bandHigh,
        ));
        final total = sw.elapsedMilliseconds;
        // ignore: avoid_print
        print('RESULTADO $name | acelerador=${det.accelerator} | estado=${a.state} p_roya=${a.pRust.toStringAsFixed(3)} '
            'pct=${a.pct.toStringAsFixed(2)} nivel=${a.level} conf=${a.levelConfidence?.toStringAsFixed(2)} '
            'enf=${a.diseases.map((k, v) => MapEntry(k, v.toStringAsFixed(2)))} cuadros=${a.boxes.length} '
            '| hoja: nitidez=${a.leafSharpness.toStringAsFixed(1)} brillo=${a.leafBrightness.toStringAsFixed(1)} quemados=${a.leafBurntPct.toStringAsFixed(1)}% '
            '| ms prep=$tPrep modelo=$tModel inferencia=${out.ms} total=$total');
        expect(out.seg.length, kSize * kSize * 3);
        expect(out.diseases.length, 3);
      }
    });
  });
}
