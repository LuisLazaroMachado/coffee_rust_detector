import 'dart:typed_data';

import 'package:camera/camera.dart';
import 'package:image_picker/image_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../core/i18n.dart';
import '../services/scan.dart';
import '../services/sync.dart';
import 'cafetoncio.dart';
import 'result.dart';
import 'theme.dart';

/// Antes de la foto: ejemplos de foto correcta e incorrecta (RF-02) y consejos cortos.
class GuideScreen extends StatelessWidget {
  const GuideScreen({super.key});

  static Future<void> _fromGallery(BuildContext context) async {
    final bytes = await pickFromGallery(context);
    if (bytes != null && context.mounted) await runScan(context, bytes);
  }

  @override
  Widget build(BuildContext context) {
    final tt = Theme.of(context).textTheme;
    Widget example(String asset, bool good, String tip) => Expanded(
      child: Column(
        children: [
          ClipRRect(
            borderRadius: BorderRadius.circular(14),
            child: AspectRatio(
              aspectRatio: 1,
              child: Image.asset(asset, fit: BoxFit.cover),
            ),
          ),
          const SizedBox(height: 6),
          Icon(
            good ? Icons.check_circle : Icons.cancel,
            color: good ? AppColors.green : Colors.red,
            size: 34,
          ),
          Text(
            tip,
            textAlign: TextAlign.center,
            style: const TextStyle(fontSize: 14),
          ),
        ],
      ),
    );
    return Scaffold(
      appBar: AppBar(title: Text(I18n.t('guide_title'))),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                children: [
                  example('assets/guide/bien.jpg', true, I18n.t('guide_good')),
                  const SizedBox(width: 8),
                  example(
                    'assets/guide/borrosa.jpg',
                    false,
                    I18n.t('guide_tip_3'),
                  ),
                ],
              ),
              const SizedBox(height: 10),
              Row(
                children: [
                  example(
                    'assets/guide/oscura.jpg',
                    false,
                    I18n.t('guide_tip_2'),
                  ),
                  const SizedBox(width: 8),
                  example(
                    'assets/guide/lejos.jpg',
                    false,
                    I18n.t('guide_tip_1'),
                  ),
                ],
              ),
              const SizedBox(height: 16),
              for (final k in [
                'guide_tip_4',
                'guide_tip_1',
                'guide_tip_2',
                'guide_tip_3',
              ])
                Padding(
                  padding: const EdgeInsets.symmetric(vertical: 4),
                  child: Row(
                    children: [
                      const Icon(Icons.eco, color: AppColors.green),
                      const SizedBox(width: 10),
                      Expanded(child: Text(I18n.t(k), style: tt.bodyLarge)),
                    ],
                  ),
                ),
              const SizedBox(height: 20),
              FilledButton.icon(
                icon: const Icon(Icons.photo_camera, size: 30),
                label: Text(I18n.t('guide_take')),
                onPressed: () async {
                  final bytes = await Navigator.of(context).push<Uint8List>(
                    MaterialPageRoute(builder: (_) => const CameraScreen()),
                  );
                  if (bytes != null && context.mounted)
                    await runScan(context, bytes);
                },
              ),
              const SizedBox(height: 12),
              OutlinedButton.icon(
                icon: const Icon(Icons.photo_library),
                label: Text(I18n.t('guide_gallery')),
                onPressed: () => _fromGallery(context),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Foto de la galería, reducida a 2048 px como máximo (las fotos de 50 MP no caben en memoria en celulares baratos).
Future<Uint8List?> pickFromGallery(BuildContext context) async {
  try {
    final x = await ImagePicker().pickImage(
      source: ImageSource.gallery,
      maxWidth: 2048,
      maxHeight: 2048,
      imageQuality: 95,
    );
    return x == null ? null : await x.readAsBytes();
  } catch (_) {
    if (context.mounted) {
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text(I18n.t('gallery_error'))));
    }
    return null;
  }
}

/// Cámara con un marco en forma de hoja para guiar al agricultor.
class CameraScreen extends StatefulWidget {
  const CameraScreen({super.key});

  @override
  State<CameraScreen> createState() => _CameraScreenState();
}

class _CameraScreenState extends State<CameraScreen> {
  CameraController? _ctrl;
  bool _busy = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _init();
  }

  Future<void> _init() async {
    try {
      final cams = await availableCameras();
      final back = cams.firstWhere(
        (c) => c.lensDirection == CameraLensDirection.back,
        orElse: () => cams.first,
      );
      final c = CameraController(
        back,
        ResolutionPreset.high,
        enableAudio: false,
      );
      await c.initialize();
      if (!mounted) return;
      setState(() => _ctrl = c);
    } catch (e) {
      setState(() => _error = '$e');
    }
  }

  @override
  void dispose() {
    _ctrl?.dispose();
    super.dispose();
  }

  Future<void> _shoot() async {
    if (_ctrl == null || _busy) return;
    setState(() => _busy = true);
    try {
      final x = await _ctrl!.takePicture();
      final bytes = await x.readAsBytes();
      if (mounted) Navigator.of(context).pop(bytes);
    } catch (e) {
      setState(() {
        _busy = false;
        _error = '$e';
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.black,
      body: SafeArea(
        child: _error != null
            ? Center(
                child: Text(
                  _error!,
                  style: const TextStyle(color: Colors.white),
                ),
              )
            : _ctrl == null
            ? const Center(child: CircularProgressIndicator())
            : Stack(
                fit: StackFit.expand,
                children: [
                  Center(child: CameraPreview(_ctrl!)),
                  IgnorePointer(child: CustomPaint(painter: _LeafFrame())),
                  Positioned(
                    top: 16,
                    left: 16,
                    right: 16,
                    child: Container(
                      padding: const EdgeInsets.all(12),
                      decoration: BoxDecoration(
                        color: Colors.black54,
                        borderRadius: BorderRadius.circular(14),
                      ),
                      child: Text(
                        I18n.t('camera_hint'),
                        textAlign: TextAlign.center,
                        style: const TextStyle(
                          color: Colors.white,
                          fontSize: 20,
                        ),
                      ),
                    ),
                  ),
                  Positioned(
                    bottom: 28,
                    left: 0,
                    right: 0,
                    child: Center(
                      child: GestureDetector(
                        onTap: _shoot,
                        child: Container(
                          width: 92,
                          height: 92,
                          decoration: BoxDecoration(
                            shape: BoxShape.circle,
                            color: _busy ? Colors.grey : Colors.white,
                            border: Border.all(
                              color: AppColors.green,
                              width: 7,
                            ),
                          ),
                          child: const Icon(
                            Icons.eco,
                            color: AppColors.green,
                            size: 42,
                          ),
                        ),
                      ),
                    ),
                  ),
                  Positioned(
                    bottom: 40,
                    left: 28,
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        IconButton.filled(
                          iconSize: 34,
                          style: IconButton.styleFrom(
                            backgroundColor: Colors.black54,
                          ),
                          icon: const Icon(
                            Icons.photo_library,
                            color: Colors.white,
                          ),
                          onPressed: _busy
                              ? null
                              : () async {
                                  final bytes = await pickFromGallery(context);
                                  if (bytes != null && context.mounted)
                                    Navigator.of(context).pop(bytes);
                                },
                        ),
                        Text(
                          I18n.t('camera_gallery'),
                          style: const TextStyle(
                            color: Colors.white,
                            fontSize: 14,
                          ),
                        ),
                      ],
                    ),
                  ),
                  Positioned(
                    top: 90,
                    left: 8,
                    child: IconButton(
                      icon: const Icon(
                        Icons.close,
                        color: Colors.white,
                        size: 34,
                      ),
                      onPressed: () => Navigator.of(context).pop(),
                    ),
                  ),
                ],
              ),
      ),
    );
  }
}

class _LeafFrame extends CustomPainter {
  @override
  void paint(Canvas canvas, Size s) {
    final w = s.width * 0.62, h = s.height * 0.55;
    final c = Offset(s.width / 2, s.height * 0.47);
    final leaf = Path()
      ..moveTo(c.dx, c.dy - h / 2)
      ..quadraticBezierTo(c.dx + w * 0.75, c.dy - h * 0.1, c.dx, c.dy + h / 2)
      ..quadraticBezierTo(c.dx - w * 0.75, c.dy - h * 0.1, c.dx, c.dy - h / 2);
    canvas.drawPath(
      leaf,
      Paint()
        ..color = Colors.white.withValues(alpha: 0.85)
        ..style = PaintingStyle.stroke
        ..strokeWidth = 4,
    );
    canvas.drawLine(
      Offset(c.dx, c.dy - h / 2),
      Offset(c.dx, c.dy + h / 2),
      Paint()
        ..color = Colors.white.withValues(alpha: 0.4)
        ..strokeWidth = 2,
    );
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

/// Análisis → control de calidad sobre la hoja → resultado.
Future<void> runScan(BuildContext context, Uint8List photo) async {
  final nav = Navigator.of(context);
  final draft = await nav.push<ScanDraft>(
    MaterialPageRoute(builder: (_) => AnalyzingScreen(photo: photo)),
  );
  if (draft == null || !context.mounted) return;
  if (draft.issues.isNotEmpty) {
    final msg = draft.issues
        .map(
          (i) => I18n.t(switch (i) {
            QualityIssue.noLeaf => 'q_no_leaf',
            QualityIssue.far => 'q_far',
            QualityIssue.blurry => 'q_blurry',
            QualityIssue.dark => 'q_dark',
            QualityIssue.bright => 'q_bright',
          }),
        )
        .join('\n\n');
    final go = await showDialog<bool>(
      context: context,
      barrierDismissible: false,
      builder: (ctx) => AlertDialog(
        content: CafeSays(msg, mood: CafeMood.worried, size: 80),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx, false),
            child: Text(I18n.t('q_retry')),
          ),
          TextButton(
            onPressed: () => Navigator.pop(ctx, true),
            child: Text(I18n.t('q_use_anyway')),
          ),
        ],
      ),
    );
    if (go != true) return;
  }
  final e = await ScanService.save(draft);
  SyncService.syncPending(); // si hay señal, se sube de inmediato
  nav.push(
    MaterialPageRoute(builder: (_) => ResultScreen(evaluation: e, fresh: true)),
  );
}

class AnalyzingScreen extends StatefulWidget {
  const AnalyzingScreen({super.key, required this.photo});

  final Uint8List photo;

  @override
  State<AnalyzingScreen> createState() => _AnalyzingScreenState();
}

class _AnalyzingScreenState extends State<AnalyzingScreen> {
  String? _error;

  @override
  void initState() {
    super.initState();
    ScanService.analyze(widget.photo)
        .then((r) {
          if (mounted) Navigator.of(context).pop(r);
        })
        .catchError((e) {
          if (mounted) setState(() => _error = '$e');
        });
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              ClipRRect(
                borderRadius: BorderRadius.circular(18),
                child: SizedBox(
                  width: 200,
                  height: 200,
                  child: Image.memory(widget.photo, fit: BoxFit.cover),
                ),
              ),
              const SizedBox(height: 24),
              Cafetoncio(
                size: 130,
                mood: _error == null ? CafeMood.talking : CafeMood.worried,
              ),
              const SizedBox(height: 16),
              SpeechBubble(_error ?? I18n.t('analyzing')),
              if (_error == null) ...[
                const SizedBox(height: 20),
                const LinearProgressIndicator(minHeight: 8),
              ],
            ],
          ),
        ),
      ),
    );
  }
}
