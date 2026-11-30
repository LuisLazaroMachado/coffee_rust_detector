import 'dart:io';
import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../core/i18n.dart';
import '../core/severity.dart';
import '../data/db.dart';
import '../services/device.dart';
import '../services/scan.dart';
import 'cafetoncio.dart';
import 'theme.dart';

String _pct(double v) => v < 10 ? v.toStringAsFixed(1) : v.round().toString();

/// Resultado de una hoja (recién analizada o desde el historial).
class ResultScreen extends StatefulWidget {
  const ResultScreen({super.key, required this.evaluation, this.fresh = false});

  final Evaluation evaluation;
  final bool fresh;

  @override
  State<ResultScreen> createState() => _ResultScreenState();
}

class _ResultScreenState extends State<ResultScreen> {
  bool showHeat = true, showBoxes = true;

  Evaluation get e => widget.evaluation;

  String get _stateText => switch (e.state) {
    'roya' => I18n.t('res_rust'),
    'sin_roya' => I18n.t('res_no_rust'),
    _ => I18n.t('res_inconclusive'),
  };

  Color get _stateColor => switch (e.state) {
    'roya' => kLevelColor[e.level]!,
    'sin_roya' => AppColors.green,
    _ => Colors.blueGrey,
  };

  /// Seguridad del resultado de presencia: qué tan lejos está la probabilidad de la duda (50 %).
  int get _certainty => (100 * math.max(e.pRust, 1 - e.pRust)).round();

  String _spoken() {
    final parts = <String>[
      _stateText,
      I18n.t('res_prob_rust', {'p': (e.pRust * 100).round().toString()}),
    ];
    if (e.state == 'roya') {
      parts.add(I18n.t('res_area', {'p': _pct(e.pct)}));
      parts.add(
        I18n.t('res_level', {
          'n': '${e.level}',
          'name': I18n.t('lvl_${e.level}'),
        }),
      );
      parts.add(I18n.t('leaf_${e.level}'));
    }
    final vis = e.diseases.entries.where((d) => d.value >= 0.5);
    for (final d in vis) {
      parts.add('${I18n.t('dis_${d.key}')}: ${(d.value * 100).round()} %');
    }
    return parts.join('. ');
  }

  void _whatToDo() {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: AppColors.cream,
      builder: (_) => Padding(
        padding: const EdgeInsets.fromLTRB(22, 22, 22, 32),
        child: SingleChildScrollView(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(
                I18n.t('rec_title'),
                style: Theme.of(context).textTheme.titleLarge,
              ),
              const SizedBox(height: 12),
              CafeSays(
                I18n.t('rec_${e.state == 'roya' ? e.level : 0}'),
                mood: CafeMood.talking,
                size: 90,
              ),
              const SizedBox(height: 16),
              Text(
                I18n.t('res_plant_info'),
                style: Theme.of(context).textTheme.titleLarge,
              ),
              const SizedBox(height: 6),
              Text(
                I18n.t('plant_info'),
                style: Theme.of(context).textTheme.bodyLarge,
              ),
              const SizedBox(height: 14),
              Text(
                I18n.t('rec_disclaimer'),
                style: const TextStyle(
                  fontSize: 14,
                  fontStyle: FontStyle.italic,
                ),
              ),
              const SizedBox(height: 14),
              OutlinedButton.icon(
                icon: const Icon(Icons.volume_up),
                label: Text(I18n.t('res_listen')),
                onPressed: () => Voice.say(
                  '${I18n.t('rec_${e.state == 'roya' ? e.level : 0}')} ${I18n.t('plant_info')}',
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  @override
  void dispose() {
    Voice.stop();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final tt = Theme.of(context).textTheme;
    final inconclusive = e.state == 'no_concluyente';
    final secondTry = inconclusive && e.attempt >= 2;
    final visible = e.diseases.entries.toList()
      ..sort((a, b) => b.value.compareTo(a.value));
    return Scaffold(
      appBar: AppBar(title: Text(I18n.t('app_name'))),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(18),
          children: [
            // Estado principal
            Container(
              padding: const EdgeInsets.all(18),
              decoration: BoxDecoration(
                color: _stateColor,
                borderRadius: BorderRadius.circular(22),
              ),
              child: Column(
                children: [
                  Text(
                    _stateText,
                    style: const TextStyle(
                      color: Colors.white,
                      fontSize: 34,
                      fontWeight: FontWeight.w900,
                    ),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    I18n.t('res_prob_rust', {
                      'p': (e.pRust * 100).round().toString(),
                    }),
                    style: const TextStyle(
                      color: Colors.white,
                      fontSize: 19,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 14),

            if (inconclusive)
              CafeSays(
                secondTry
                    ? I18n.t('res_low_conf', {'p': '$_certainty'})
                    : I18n.t('res_retry_photo'),
                mood: CafeMood.worried,
                size: 90,
              ),
            if (secondTry) ...[
              const SizedBox(height: 10),
              FilledButton.icon(
                icon: const Icon(Icons.call),
                label: Text(I18n.t('res_call')),
                onPressed: () => launchUrl(Uri.parse('tel:$kSupportPhone')),
              ),
            ],

            // Severidad
            if (e.state == 'roya') ...[
              _Card(
                children: [
                  Text(
                    I18n.t('res_area', {'p': _pct(e.pct)}),
                    style: tt.titleLarge,
                  ),
                  Text(
                    I18n.t('res_area_range', {
                      'a': _pct(e.pctLow),
                      'b': _pct(e.pctHigh),
                    }),
                    style: tt.bodyMedium,
                  ),
                  const SizedBox(height: 10),
                  _SeverityBar(pct: e.pct),
                  const SizedBox(height: 14),
                  Row(
                    children: [
                      Text(
                        kLevelEmoji[e.level]!,
                        style: const TextStyle(fontSize: 34),
                      ),
                      const SizedBox(width: 10),
                      Expanded(
                        child: Text(
                          I18n.t('res_level', {
                            'n': '${e.level}',
                            'name': I18n.t('lvl_${e.level}'),
                          }),
                          style: tt.titleLarge?.copyWith(
                            color: kLevelColor[e.level],
                          ),
                        ),
                      ),
                    ],
                  ),
                  Text(I18n.t('leaf_${e.level}'), style: tt.bodyLarge),
                  if (e.levelConfidence != null) ...[
                    const SizedBox(height: 6),
                    Text(
                      I18n.t('res_level_conf', {
                        'p': (e.levelConfidence! * 100).round().toString(),
                      }),
                      style: tt.bodyMedium,
                    ),
                  ],
                ],
              ),
            ],

            // Foto con mapa de calor y cuadros
            const SizedBox(height: 12),
            ClipRRect(
              borderRadius: BorderRadius.circular(18),
              child: AspectRatio(
                aspectRatio: 1,
                child: LayoutBuilder(
                  builder: (_, c) {
                    final scale = c.maxWidth / 640;
                    return Stack(
                      fit: StackFit.expand,
                      children: [
                        Image.file(File(e.processedPath), fit: BoxFit.fill),
                        if (showHeat && e.state == 'roya')
                          Image.file(File(e.heatPath), fit: BoxFit.fill),
                        if (showBoxes && e.state == 'roya')
                          CustomPaint(painter: _BoxesPainter(e.boxes, scale)),
                      ],
                    );
                  },
                ),
              ),
            ),
            if (e.state == 'roya')
              Row(
                children: [
                  Expanded(
                    child: SwitchListTile(
                      contentPadding: EdgeInsets.zero,
                      title: Text(
                        I18n.t('res_heatmap'),
                        style: const TextStyle(fontSize: 16),
                      ),
                      value: showHeat,
                      onChanged: (v) => setState(() => showHeat = v),
                    ),
                  ),
                  Expanded(
                    child: SwitchListTile(
                      contentPadding: EdgeInsets.zero,
                      title: Text(
                        I18n.t('res_boxes'),
                        style: const TextStyle(fontSize: 16),
                      ),
                      value: showBoxes,
                      onChanged: (v) => setState(() => showBoxes = v),
                    ),
                  ),
                ],
              ),

            // Otras enfermedades
            _Card(
              children: [
                Text(I18n.t('res_other_diseases'), style: tt.titleLarge),
                const SizedBox(height: 8),
                for (final d in visible)
                  _ProbRow(label: I18n.t('dis_${d.key}'), p: d.value),
                if (e.unknownSpots) ...[
                  const SizedBox(height: 8),
                  Text(
                    I18n.t('res_other_unknown'),
                    style: tt.bodyMedium?.copyWith(color: Colors.deepOrange),
                  ),
                ],
              ],
            ),

            const SizedBox(height: 14),
            Row(
              children: [
                Expanded(
                  child: OutlinedButton.icon(
                    icon: const Icon(Icons.volume_up),
                    label: Text(I18n.t('res_listen')),
                    onPressed: () => Voice.say(_spoken()),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: FilledButton.icon(
                    icon: const Icon(Icons.lightbulb_outline),
                    label: Text(I18n.t('res_what_to_do')),
                    onPressed: _whatToDo,
                  ),
                ),
              ],
            ),
            if (widget.fresh) ...[
              const SizedBox(height: 12),
              OutlinedButton.icon(
                icon: const Icon(Icons.photo_camera),
                label: Text(I18n.t('res_new')),
                onPressed: () {
                  if (!inconclusive) ScanService.attemptsInconclusive = 0;
                  Navigator.of(context).pop();
                },
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _Card extends StatelessWidget {
  const _Card({required this.children});

  final List<Widget> children;

  @override
  Widget build(BuildContext context) => Container(
    margin: const EdgeInsets.only(top: 12),
    padding: const EdgeInsets.all(16),
    decoration: BoxDecoration(
      color: Colors.white,
      borderRadius: BorderRadius.circular(18),
    ),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: children,
    ),
  );
}

/// Barra de severidad: los 4 tramos del semáforo con una marca en el % medido.
class _SeverityBar extends StatelessWidget {
  const _SeverityBar({required this.pct});

  final double pct;

  @override
  Widget build(BuildContext context) {
    // Escala visual no lineal: cada nivel ocupa el mismo ancho
    double pos(double v) {
      if (v <= 5) return v / 5 * 0.25;
      if (v <= 10) return 0.25 + (v - 5) / 5 * 0.25;
      if (v < 20) return 0.5 + (v - 10) / 10 * 0.25;
      return 0.75 + math.min(1, (v - 20) / 30) * 0.25;
    }

    return LayoutBuilder(
      builder: (_, c) {
        final x = pos(pct) * c.maxWidth;
        return SizedBox(
          height: 46,
          child: Stack(
            children: [
              Positioned.fill(
                top: 14,
                bottom: 8,
                child: Row(
                  children: [
                    for (final l in [1, 2, 3, 4])
                      Expanded(
                        child: Container(
                          margin: const EdgeInsets.symmetric(horizontal: 1),
                          decoration: BoxDecoration(
                            color: kLevelColor[l],
                            borderRadius: BorderRadius.circular(6),
                          ),
                        ),
                      ),
                  ],
                ),
              ),
              Positioned(
                left: (x - 12).clamp(0, c.maxWidth - 24),
                top: 0,
                child: const Icon(
                  Icons.arrow_drop_down,
                  size: 28,
                  color: AppColors.ink,
                ),
              ),
            ],
          ),
        );
      },
    );
  }
}

class _ProbRow extends StatelessWidget {
  const _ProbRow({required this.label, required this.p});

  final String label;
  final double p;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.symmetric(vertical: 5),
    child: Row(
      children: [
        SizedBox(
          width: 130,
          child: Text(label, style: const TextStyle(fontSize: 17)),
        ),
        Expanded(
          child: ClipRRect(
            borderRadius: BorderRadius.circular(6),
            child: LinearProgressIndicator(
              value: p,
              minHeight: 14,
              color: p >= 0.5 ? Colors.deepOrange : AppColors.green,
              backgroundColor: AppColors.greenLight,
            ),
          ),
        ),
        const SizedBox(width: 10),
        SizedBox(
          width: 52,
          child: Text(
            '${(p * 100).round()} %',
            style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w700),
          ),
        ),
      ],
    ),
  );
}

class _BoxesPainter extends CustomPainter {
  _BoxesPainter(this.boxes, this.scale);

  final List<List<int>> boxes;
  final double scale;

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = const Color(0xFFFFEB3B)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2.5;
    for (final b in boxes) {
      canvas.drawRect(
        Rect.fromLTRB(b[0] * scale, b[1] * scale, b[2] * scale, b[3] * scale),
        paint,
      );
    }
  }

  @override
  bool shouldRepaint(_BoxesPainter old) =>
      old.boxes != boxes || old.scale != scale;
}
