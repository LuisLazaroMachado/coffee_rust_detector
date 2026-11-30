import 'dart:async';
import 'dart:io';
import 'dart:isolate';
import 'dart:typed_data';

import 'package:image/image.dart' as img;
import 'package:supabase_flutter/supabase_flutter.dart';

import '../core/server_config.dart';
import '../data/db.dart';
import '../data/prefs.dart';
import 'device.dart';

/// Subida automática: el agricultor no hace nada. Cuando hay señal, cada evaluación pendiente se sube
/// (foto comprimida + imagen procesada + mapa de calor + datos) y se marca como sincronizada.
/// - Se intenta al abrir la app, al recuperar la conexión y después de cada análisis.
/// - Si se corta a medias, se reintenta la próxima vez; el id generado en el celular evita duplicados.
class SyncService {
  static bool _running = false;
  static StreamSubscription<bool>? _sub;

  static Future<void> init() async {
    if (!serverConfigured) return;
    await Supabase.initialize(url: kSupabaseUrl, publishableKey: kSupabaseKey);
    _sub ??= Net.online.listen((on) {
      if (on) syncPending();
    });
    syncPending();
  }

  static Future<int> syncPending() async {
    if (!serverConfigured || _running || !await Net.isOnline()) return 0;
    _running = true;
    var done = 0;
    try {
      final db = Supabase.instance.client;
      for (final e in await AppDb.pendingSync()) {
        try {
          final base = 'evaluaciones/${e.createdAt.year}/${e.id}';
          final photo = await _compress(File(e.photoPath));
          await _upload(db, '$base/foto.jpg', photo, 'image/jpeg');
          await _upload(
            db,
            '$base/procesada.jpg',
            await File(e.processedPath).readAsBytes(),
            'image/jpeg',
          );
          await _upload(
            db,
            '$base/mapa_calor.png',
            await File(e.heatPath).readAsBytes(),
            'image/png',
          );
          try {
            await db.from('evaluaciones').insert({
              'id': e.id,
              'creado': e.createdAt.toUtc().toIso8601String(),
              'agricultor': e.farmer,
              'dispositivo': Prefs.deviceId,
              'lat': e.lat,
              'lon': e.lon,
              'precision_gps_m': e.gpsAccuracyM,
              'estado': e.state,
              'p_roya': e.pRust,
              'pct_roya': e.pct,
              'pct_bajo': e.pctLow,
              'pct_alto': e.pctHigh,
              'nivel': e.level,
              'confianza_nivel': e.levelConfidence,
              'enfermedades': e.diseases,
              'otra_afeccion': e.unknownSpots,
              'cuadros': e.boxes,
              'intento': e.attempt,
              'ms_inferencia': e.inferenceMs,
              'acelerador': e.accelerator,
              'version_modelo': e.modelVersion,
              'version_app': kAppVersion,
              'ruta_foto': '$base/foto.jpg',
              'ruta_procesada': '$base/procesada.jpg',
              'ruta_mapa_calor': '$base/mapa_calor.png',
            });
          } on PostgrestException catch (x) {
            // Ya estaba subida (reintento después de un corte): no es un error.
            if (x.code != '23505') rethrow;
          }
          await AppDb.markSynced(e.id);
          done++;
        } catch (_) {
          // Sin señal estable o error del servidor: se reintenta en la próxima oportunidad.
          break;
        }
      }
    } finally {
      _running = false;
    }
    return done;
  }

  static Future<void> _upload(
    SupabaseClient db,
    String path,
    Uint8List data,
    String mime,
  ) async {
    try {
      await db.storage
          .from('hojas')
          .uploadBinary(
            path,
            data,
            fileOptions: FileOptions(contentType: mime, upsert: false),
          );
    } on StorageException catch (e) {
      // Ya existía (reintento después de un corte): no es un error.
      if (e.statusCode != '409' &&
          !(e.message.toLowerCase().contains('exists')))
        rethrow;
    }
  }

  /// Foto original reducida a lado mayor 1280 px y calidad 80 (~200–400 KB): ahorra datos móviles.
  static Future<Uint8List> _compress(File f) async {
    final bytes = await f.readAsBytes();
    return Isolate.run(() {
      final im = img.decodeImage(bytes);
      if (im == null) return bytes;
      final big = im.width > im.height ? im.width : im.height;
      final out = big > 1280
          ? img.copyResize(
              im,
              width: im.width >= im.height ? 1280 : null,
              height: im.height > im.width ? 1280 : null,
            )
          : im;
      return Uint8List.fromList(img.encodeJpg(out, quality: 80));
    });
  }
}
