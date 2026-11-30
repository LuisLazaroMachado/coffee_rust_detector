import 'package:shared_preferences/shared_preferences.dart';
import 'package:uuid/uuid.dart';

/// Preferencias del agricultor (perfil local, sin cuenta).
class Prefs {
  static late SharedPreferences _p;

  static Future<void> init() async =>
      _p = await SharedPreferences.getInstance();

  static String? get language => _p.getString('idioma');
  static set language(String? v) =>
      v == null ? _p.remove('idioma') : _p.setString('idioma', v);

  static bool get privacyAccepted => _p.getBool('privacidad') ?? false;
  static set privacyAccepted(bool v) => _p.setBool('privacidad', v);

  static String get farmerName => _p.getString('nombre') ?? '';
  static set farmerName(String v) => _p.setString('nombre', v.trim());

  static bool get tutorialSeen => _p.getBool('tutorial') ?? false;
  static set tutorialSeen(bool v) => _p.setBool('tutorial', v);

  /// Voz elegida para Cafetoncio por idioma ("nombre|locale"); null = voz por defecto del celular.
  static String? voiceFor(String lang) => _p.getString('voz_$lang');
  static void setVoiceFor(String lang, String? v) =>
      v == null ? _p.remove('voz_$lang') : _p.setString('voz_$lang', v);

  /// Tono de la voz (1.0 normal; más alto = voz más aguda, de personaje).
  static double get voicePitch => _p.getDouble('tono') ?? 1.0;
  static set voicePitch(double v) => _p.setDouble('tono', v);

  /// Identificador anónimo de esta instalación (no contiene datos personales).
  static String get deviceId {
    var id = _p.getString('dispositivo');
    if (id == null) {
      id = const Uuid().v4();
      _p.setString('dispositivo', id);
    }
    return id;
  }

  static bool get onboardingDone =>
      language != null && privacyAccepted && farmerName.isNotEmpty;
}
