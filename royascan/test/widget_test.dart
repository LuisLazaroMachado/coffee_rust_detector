import 'package:flutter_test/flutter_test.dart';
import 'package:royascan/core/severity.dart';

// La escala debe coincidir exactamente con src/rustcore/severity.py (notebooks).
void main() {
  test('nivel a partir del % de hoja con roya', () {
    expect(levelFromPct(0), 0);
    expect(levelFromPct(0.09), 0);
    expect(levelFromPct(0.1), 1);
    expect(levelFromPct(5), 1);
    expect(levelFromPct(5.01), 2);
    expect(levelFromPct(10), 2);
    expect(levelFromPct(19.9), 3);
    expect(levelFromPct(20), 4);
    expect(levelFromPct(80), 4);
  });
}
