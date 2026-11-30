import 'dart:async';
import 'dart:isolate';
import 'dart:typed_data';

import 'package:flutter/services.dart';
import 'package:tflite_flutter/tflite_flutter.dart';

/// Salidas del modelo (`model_card.json`): máscaras por píxel, probabilidad de roya y de otras enfermedades.
class ModelOutput {
  ModelOutput(this.seg, this.pRust, this.diseases, this.ms);

  final Float32List seg; // NHWC 640×640×3
  final double pRust;
  final List<double> diseases;
  final int ms;
}

/// El intérprete LiteRT vive en un isolate (hilo) propio durante toda la sesión:
/// - la pantalla no se congela mientras el modelo trabaja;
/// - el delegado de GPU necesita que el intérprete se cree y se use en el mismo hilo.
class Detector {
  Detector._(this._toWorker, this.accelerator);

  final SendPort _toWorker;
  final String accelerator; // 'GPU' o 'CPU'
  static final _pending = <int, Completer<ModelOutput>>{};
  static var _nextId = 0;
  static Detector? _instance;

  static Future<Detector> load() async {
    if (_instance != null) return _instance!;
    final bytes = (await rootBundle.load('assets/model/roya_segmenter.tflite'))
        .buffer
        .asUint8List();
    final rp = ReceivePort();
    await Isolate.spawn(_worker, rp.sendPort);
    final ready = Completer<(SendPort, String)>();
    SendPort? worker;
    rp.listen((msg) {
      final m = msg as List;
      switch (m[0]) {
        case 'port':
          worker = m[1] as SendPort;
          worker!.send([
            'load',
            TransferableTypedData.fromList([bytes]),
          ]);
        case 'loaded':
          ready.complete((worker!, m[1] as String));
        case 'out':
          final seg = (m[2] as TransferableTypedData)
              .materialize()
              .asFloat32List();
          _pending
              .remove(m[1] as int)
              ?.complete(
                ModelOutput(
                  seg,
                  m[3] as double,
                  (m[4] as List).cast<double>(),
                  m[5] as int,
                ),
              );
        case 'error':
          final id = m[1] as int;
          if (id < 0 && !ready.isCompleted) {
            ready.completeError(StateError(m[2] as String));
          } else {
            _pending.remove(id)?.completeError(StateError(m[2] as String));
          }
      }
    });
    final (port, acc) = await ready.future;
    return _instance = Detector._(port, acc);
  }

  Future<ModelOutput> run(Float32List input) {
    final id = _nextId++;
    final c = Completer<ModelOutput>();
    _pending[id] = c;
    _toWorker.send([
      'run',
      id,
      TransferableTypedData.fromList([input.buffer.asUint8List()]),
    ]);
    return c.future;
  }
}

Interpreter _create(Uint8List bytes, {required bool gpu}) {
  final opts = InterpreterOptions()..threads = 4;
  if (gpu) opts.addDelegate(GpuDelegateV2());
  final it = Interpreter.fromBuffer(bytes, options: opts);
  it.allocateTensors();
  return it;
}

void _worker(SendPort main) {
  final port = ReceivePort();
  main.send(['port', port.sendPort]);
  Interpreter? it;
  port.listen((msg) {
    final m = msg as List;
    if (m[0] == 'load') {
      final bytes = (m[1] as TransferableTypedData).materialize().asUint8List();
      String acc = 'GPU';
      try {
        it = _create(bytes, gpu: true);
        it!.invoke(); // prueba: si la GPU no soporta alguna operación, se usa el CPU
      } catch (_) {
        try {
          it?.close();
        } catch (_) {}
        try {
          it = _create(bytes, gpu: false);
          acc = 'CPU';
        } catch (e) {
          main.send(['error', -1, 'No se pudo cargar el modelo: $e']);
          return;
        }
      }
      main.send(['loaded', acc]);
    } else if (m[0] == 'run') {
      final id = m[1] as int;
      try {
        final input = (m[2] as TransferableTypedData)
            .materialize()
            .asUint8List();
        final sw = Stopwatch()..start();
        it!.getInputTensors()[0].data = input;
        it!.invoke();
        sw.stop();
        Float32List? seg;
        double pRust = 0;
        List<double> dis = const [];
        for (final t in it!.getOutputTensors()) {
          final v = Uint8List.fromList(t.data).buffer.asFloat32List();
          final s = t.shape;
          if (s.length == 4) {
            seg = v;
          } else if (s.last == 1) {
            pRust = v[0];
          } else if (s.last == 3) {
            dis = v.toList();
          }
        }
        main.send([
          'out',
          id,
          TransferableTypedData.fromList([seg!.buffer.asUint8List()]),
          pRust,
          dis,
          sw.elapsedMilliseconds,
        ]);
      } catch (e) {
        main.send(['error', id, '$e']);
      }
    }
  });
}
