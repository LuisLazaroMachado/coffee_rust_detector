import 'dart:convert';

import 'package:flutter/services.dart';

/// Contrato modelo ↔ app, leído de `assets/model/model_card.json` (generado por el notebook 04)
/// y de `assets/model/quality_gates.json` (generado por el notebook 05).
/// Así la app usa exactamente los mismos umbrales que se validaron en los notebooks.
class ModelConfig {
  ModelConfig._(this.card, this.gates);

  final Map<String, dynamic> card;
  final Map<String, dynamic> gates;

  static late ModelConfig instance;

  static Future<ModelConfig> load() async {
    final card = jsonDecode(
      await rootBundle.loadString('assets/model/model_card.json'),
    ) as Map<String, dynamic>;
    Map<String, dynamic> gates = {};
    try {
      gates = jsonDecode(
        await rootBundle.loadString('assets/model/quality_gates.json'),
      ) as Map<String, dynamic>;
    } catch (_) {}
    instance = ModelConfig._(card, gates);
    return instance;
  }

  Map<String, dynamic> get _dec =>
      card['decision_roya'] as Map<String, dynamic>;

  double get pixelLeaf => (_dec['umbral_pixel_hoja'] as num).toDouble();
  double get pixelRust => (_dec['umbral_pixel_roya'] as num).toDouble();
  double get bandLow =>
      ((_dec['no_concluyente_entre'] as List)[0] as num).toDouble();
  double get bandHigh =>
      ((_dec['no_concluyente_entre'] as List)[1] as num).toDouble();

  List<String> get diseases =>
      ((card['salidas'] as Map)['enfermedad_prob']['orden'] as List)
          .cast<String>();

  Map<String, double> get diseaseThresholds =>
      ((card['enfermedades'] as Map)['umbrales'] as Map).map(
        (k, v) => MapEntry(k as String, (v as num).toDouble()),
      );

  String get modelVersion => (card['modelo'] ?? 'desconocido').toString();

  // Límites de calidad medidos SOBRE LA HOJA (notebook 05, estudio de robustez)
  double get minLeafSharpness =>
      (gates['nitidez_minima_hoja'] as num?)?.toDouble() ?? 0;
  double get minLeafBrightness =>
      (gates['brillo_minimo_hoja'] as num?)?.toDouble() ?? 0;
  double get maxLeafBurntPct =>
      (gates['max_pct_quemados_hoja'] as num?)?.toDouble() ?? 100;
  double get minLeafSidePx =>
      (gates['resolucion_minima_hoja_px'] as num?)?.toDouble() ?? 0;
}
