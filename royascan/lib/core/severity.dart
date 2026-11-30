import 'package:flutter/painting.dart';

/// Escala de severidad del equipo (adaptada de SENASA 2012; ver notebook 01).
/// Debe coincidir exactamente con `src/rustcore/severity.py`.
const double kMinPct = 0.1;

int levelFromPct(double pct) {
  if (pct < kMinPct) return 0;
  if (pct <= 5) return 1;
  if (pct <= 10) return 2;
  if (pct < 20) return 3;
  return 4;
}

/// Rango de % de cada nivel (para la confianza del nivel).
const Map<int, List<double>> kLevelRange = {
  0: [0, 0.1],
  1: [0.1, 5],
  2: [5, 10],
  3: [10, 20],
  4: [20, 100],
};

const Map<int, Color> kLevelColor = {
  0: Color(0xFF9E9E9E), // sana
  1: Color(0xFF2E7D32), // verde
  2: Color(0xFFF9A825), // amarillo
  3: Color(0xFFEF6C00), // naranja
  4: Color(0xFFC62828), // rojo
};

const Map<int, String> kLevelEmoji = {
  0: '⚪',
  1: '🟢',
  2: '🟡',
  3: '🟠',
  4: '🔴',
};
