import 'dart:convert';

import 'package:path/path.dart' as p;
import 'package:sqflite/sqflite.dart';

/// Una evaluación guardada en el celular (y luego sincronizada con el servidor).
class Evaluation {
  Evaluation({
    required this.id,
    required this.createdAt,
    required this.farmer,
    this.lat,
    this.lon,
    this.gpsAccuracyM,
    required this.photoPath,
    required this.processedPath,
    required this.heatPath,
    required this.boxes,
    required this.state,
    required this.pRust,
    required this.pct,
    required this.pctLow,
    required this.pctHigh,
    required this.level,
    this.levelConfidence,
    required this.diseases,
    required this.unknownSpots,
    required this.attempt,
    required this.inferenceMs,
    required this.accelerator,
    required this.modelVersion,
    this.synced = false,
  });

  final String id;
  final DateTime createdAt;
  final String farmer;
  final double? lat, lon, gpsAccuracyM;
  final String photoPath, processedPath, heatPath;
  final List<List<int>> boxes;
  final String state;
  final double pRust, pct, pctLow, pctHigh;
  final int level;
  final double? levelConfidence;
  final Map<String, double> diseases;
  final bool unknownSpots;
  final int attempt, inferenceMs;
  final String accelerator, modelVersion;
  final bool synced;

  Map<String, Object?> toRow() => {
    'id': id,
    'creado': createdAt.toIso8601String(),
    'agricultor': farmer,
    'lat': lat,
    'lon': lon,
    'precision_gps_m': gpsAccuracyM,
    'foto': photoPath,
    'procesada': processedPath,
    'mapa_calor': heatPath,
    'cuadros': jsonEncode(boxes),
    'estado': state,
    'p_roya': pRust,
    'pct_roya': pct,
    'pct_bajo': pctLow,
    'pct_alto': pctHigh,
    'nivel': level,
    'confianza_nivel': levelConfidence,
    'enfermedades': jsonEncode(diseases),
    'otra_afeccion': unknownSpots ? 1 : 0,
    'intento': attempt,
    'ms_inferencia': inferenceMs,
    'acelerador': accelerator,
    'version_modelo': modelVersion,
    'sincronizado': synced ? 1 : 0,
  };

  static Evaluation fromRow(Map<String, Object?> r) => Evaluation(
    id: r['id'] as String,
    createdAt: DateTime.parse(r['creado'] as String),
    farmer: r['agricultor'] as String,
    lat: (r['lat'] as num?)?.toDouble(),
    lon: (r['lon'] as num?)?.toDouble(),
    gpsAccuracyM: (r['precision_gps_m'] as num?)?.toDouble(),
    photoPath: r['foto'] as String,
    processedPath: r['procesada'] as String,
    heatPath: r['mapa_calor'] as String,
    boxes: (jsonDecode(r['cuadros'] as String) as List)
        .map((b) => (b as List).cast<int>())
        .toList(),
    state: r['estado'] as String,
    pRust: (r['p_roya'] as num).toDouble(),
    pct: (r['pct_roya'] as num).toDouble(),
    pctLow: (r['pct_bajo'] as num).toDouble(),
    pctHigh: (r['pct_alto'] as num).toDouble(),
    level: r['nivel'] as int,
    levelConfidence: (r['confianza_nivel'] as num?)?.toDouble(),
    diseases: (jsonDecode(r['enfermedades'] as String) as Map).map(
      (k, v) => MapEntry(k as String, (v as num).toDouble()),
    ),
    unknownSpots: (r['otra_afeccion'] as int) == 1,
    attempt: r['intento'] as int,
    inferenceMs: r['ms_inferencia'] as int,
    accelerator: r['acelerador'] as String,
    modelVersion: r['version_modelo'] as String,
    synced: (r['sincronizado'] as int) == 1,
  );
}

/// Base de datos local SQLite: funciona sin internet. Las fotos se guardan como archivos y aquí solo su ruta.
class AppDb {
  static Database? _db;

  static Future<Database> get db async {
    if (_db != null) return _db!;
    final path = p.join(await getDatabasesPath(), 'royascan.db');
    _db = await openDatabase(
      path,
      version: 1,
      onCreate: (d, v) async {
        await d.execute('''
        CREATE TABLE evaluaciones (
          id TEXT PRIMARY KEY,
          creado TEXT NOT NULL,
          agricultor TEXT NOT NULL,
          lat REAL, lon REAL, precision_gps_m REAL,
          foto TEXT NOT NULL, procesada TEXT NOT NULL, mapa_calor TEXT NOT NULL, cuadros TEXT NOT NULL,
          estado TEXT NOT NULL, p_roya REAL NOT NULL,
          pct_roya REAL NOT NULL, pct_bajo REAL NOT NULL, pct_alto REAL NOT NULL,
          nivel INTEGER NOT NULL, confianza_nivel REAL,
          enfermedades TEXT NOT NULL, otra_afeccion INTEGER NOT NULL,
          intento INTEGER NOT NULL, ms_inferencia INTEGER NOT NULL, acelerador TEXT NOT NULL,
          version_modelo TEXT NOT NULL,
          sincronizado INTEGER NOT NULL DEFAULT 0
        )''');
        await d.execute(
          'CREATE INDEX idx_eval_creado ON evaluaciones(creado DESC)',
        );
        await d.execute(
          'CREATE INDEX idx_eval_sync ON evaluaciones(sincronizado)',
        );
      },
    );
    return _db!;
  }

  static Future<void> insert(Evaluation e) async =>
      (await db).insert('evaluaciones', e.toRow());

  static Future<List<Evaluation>> all() async => (await (await db).query(
    'evaluaciones',
    orderBy: 'creado DESC',
  )).map(Evaluation.fromRow).toList();

  static Future<List<Evaluation>> pendingSync() async =>
      (await (await db).query(
        'evaluaciones',
        where: 'sincronizado = 0',
        orderBy: 'creado ASC',
      )).map(Evaluation.fromRow).toList();

  static Future<void> markSynced(String id) async => (await db).update(
    'evaluaciones',
    {'sincronizado': 1},
    where: 'id = ?',
    whereArgs: [id],
  );
}
