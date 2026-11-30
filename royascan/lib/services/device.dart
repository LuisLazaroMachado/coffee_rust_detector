import 'dart:async';

import 'package:connectivity_plus/connectivity_plus.dart';
import 'package:flutter_tts/flutter_tts.dart';
import 'package:geolocator/geolocator.dart';

import '../core/i18n.dart';
import '../data/prefs.dart';

/// Ubicación: el GPS funciona sin internet. Si está apagado o se niega el permiso, se guarda sin ubicación.
class LocationService {
  static Future<Position?> current() async {
    try {
      if (!await Geolocator.isLocationServiceEnabled()) return null;
      var perm = await Geolocator.checkPermission();
      if (perm == LocationPermission.denied)
        perm = await Geolocator.requestPermission();
      if (perm == LocationPermission.denied ||
          perm == LocationPermission.deniedForever)
        return null;
      return await Geolocator.getCurrentPosition(
        locationSettings: const LocationSettings(
          accuracy: LocationAccuracy.high,
          timeLimit: Duration(seconds: 8),
        ),
      );
    } catch (_) {
      try {
        return await Geolocator.getLastKnownPosition();
      } catch (_) {
        return null;
      }
    }
  }
}

/// Voz del celular (funciona sin internet): Cafetoncio lee los resultados.
class Voice {
  static final FlutterTts _tts = FlutterTts();

  static Future<void> say(String text) async {
    await _tts.stop();
    final lang = I18n.lang.value;
    final chosen = Prefs.voiceFor(lang)?.split('|');
    if (chosen != null && chosen.length == 2) {
      await _tts.setVoice({'name': chosen[0], 'locale': chosen[1]});
    } else {
      await _tts.setLanguage(lang == 'en' ? 'en-US' : 'es-ES');
    }
    await _tts.setPitch(Prefs.voicePitch);
    await _tts.setSpeechRate(0.45);
    await _tts.speak(text.replaceAll(RegExp(r'[🌱😴😊⚪🟢🟡🟠🔴]'), ''));
  }

  static Future<void> stop() => _tts.stop();

  /// Voces instaladas en el celular para el idioma actual que funcionan SIN internet.
  static Future<List<({String name, String locale})>> offlineVoices() async {
    final lang = I18n.lang.value;
    final raw = (await _tts.getVoices as List?) ?? const [];
    final out = <({String name, String locale})>[];
    for (final v in raw) {
      if (v is! Map) continue;
      final name = '${v['name'] ?? ''}', locale = '${v['locale'] ?? ''}';
      final net =
          '${v['network_required'] ?? ''}' == '1' || name.contains('network');
      if (!net && locale.toLowerCase().startsWith(lang))
        out.add((name: name, locale: locale));
    }
    out.sort(
      (a, b) => '${a.locale}${a.name}'.compareTo('${b.locale}${b.name}'),
    );
    return out;
  }
}

/// Conectividad: Cafetoncio "duerme" cuando no hay internet.
class Net {
  static Stream<bool> get online => Connectivity().onConnectivityChanged.map(
    (r) => r.any((x) => x != ConnectivityResult.none),
  );

  static Future<bool> isOnline() async =>
      (await Connectivity().checkConnectivity()).any(
        (x) => x != ConnectivityResult.none,
      );
}
