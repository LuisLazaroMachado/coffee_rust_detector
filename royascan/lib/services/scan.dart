import 'dart:io';
import 'dart:math' as math;
import 'dart:isolate';
import 'dart:typed_data';

import 'package:geolocator/geolocator.dart';
import 'package:image/image.dart' as img;
import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';
import 'package:uuid/uuid.dart';

import '../core/analysis.dart';
import '../core/config.dart';
import '../core/detector.dart';
import '../core/image_prep.dart';
import '../data/db.dart';
import '../data/prefs.dart';
import 'device.dart';

enum QualityIssue { noLeaf, far, blurry, dark, bright }

/// Diagnóstico recién calculado, todavía sin guardar (el agricultor puede repetir la foto si la calidad es mala).
class ScanDraft {
  ScanDraft(
    this.photo,
    this.prep,
    this.out,
    this.analysis,
    this.issues,
    this.position,
    this.accelerator,
  );

  final Uint8List photo;
  final PreparedImage prep;
  final ModelOutput out;
  final Analysis analysis;
  final List<QualityIssue> issues;
  final Position? position;
  final String accelerator;
}

/// Flujo completo de un diagnóstico, igual al de la prueba de punta a punta del notebook 04.
class ScanService {
  static int attemptsInconclusive = 0;

  /// Modelo → análisis → control de calidad sobre la hoja (límites del notebook 05). No guarda nada.
  static Future<ScanDraft> analyze(Uint8List photo) async {
    final c = ModelConfig.instance;
    final detector = await Detector.load();
    final positionF = LocationService.current();
    final prep = await prepareImage(photo);
    final input = await toModelInputAsync(prep.rgba);
    final out = await detector.run(input);
    final a = await analyzeAsync(
      AnalysisParams(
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
      ),
    );
    // Hoja muy pequeña en la foto: el estudio de robustez muestra que el modelo falla si la hoja mide
    // menos de ~112 px de lado en la imagen de 640 px. Se estima el lado como la raíz del área de hoja.
    final leafSide = math.sqrt(a.leafPx.toDouble());
    final issues = <QualityIssue>[
      if (a.leafPx < 200) QualityIssue.noLeaf,
      if (a.leafPx >= 200 && leafSide < c.minLeafSidePx) QualityIssue.far,
      if (a.leafPx > 0 && a.leafSharpness < c.minLeafSharpness)
        QualityIssue.blurry,
      if (a.leafPx > 0 && a.leafBrightness < c.minLeafBrightness)
        QualityIssue.dark,
      if (a.leafPx > 0 && a.leafBurntPct > c.maxLeafBurntPct)
        QualityIssue.bright,
    ];
    return ScanDraft(
      photo,
      prep,
      out,
      a,
      issues,
      await positionF,
      detector.accelerator,
    );
  }

  /// Guarda la foto, la imagen procesada, el mapa de calor y la evaluación en la base local.
  static Future<Evaluation> save(ScanDraft d) async {
    final a = d.analysis;
    attemptsInconclusive = a.state == 'no_concluyente'
        ? attemptsInconclusive + 1
        : 0;
    final id = const Uuid().v4();
    final dir = Directory(
      p.join((await getApplicationDocumentsDirectory()).path, 'hojas'),
    );
    await dir.create(recursive: true);
    final photoPath = p.join(dir.path, '$id.jpg');
    final procPath = p.join(dir.path, '${id}_640.jpg');
    final heatPath = p.join(dir.path, '${id}_calor.png');
    await File(photoPath).writeAsBytes(d.photo);
    final rgba = d.prep.rgba, heatRgba = a.heatRgba;
    await Isolate.run(() {
      final base = img.Image.fromBytes(
        width: kSize,
        height: kSize,
        bytes: rgba.buffer,
        numChannels: 4,
      );
      File(procPath).writeAsBytesSync(img.encodeJpg(base, quality: 85));
      final heat = img.Image.fromBytes(
        width: kSize,
        height: kSize,
        bytes: heatRgba.buffer,
        numChannels: 4,
      );
      File(heatPath).writeAsBytesSync(img.encodePng(heat, level: 3));
    });
    final e = Evaluation(
      id: id,
      createdAt: DateTime.now(),
      farmer: Prefs.farmerName,
      lat: d.position?.latitude,
      lon: d.position?.longitude,
      gpsAccuracyM: d.position?.accuracy,
      photoPath: photoPath,
      processedPath: procPath,
      heatPath: heatPath,
      boxes: a.boxes,
      state: a.state,
      pRust: a.pRust,
      pct: a.pct,
      pctLow: a.pctLow,
      pctHigh: a.pctHigh,
      level: a.level,
      levelConfidence: a.levelConfidence,
      diseases: a.diseases,
      unknownSpots: a.unknownSpots,
      attempt: attemptsInconclusive,
      inferenceMs: d.out.ms,
      accelerator: d.accelerator,
      modelVersion: ModelConfig.instance.modelVersion,
    );
    await AppDb.insert(e);
    return e;
  }
}
