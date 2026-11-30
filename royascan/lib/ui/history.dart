import 'dart:io';

import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../core/i18n.dart';
import '../core/severity.dart';
import '../data/db.dart';
import 'cafetoncio.dart';
import 'result.dart';
import 'theme.dart';

/// "Mis hojas": todas las revisiones guardadas en el celular, agrupadas por fecha.
class HistoryScreen extends StatelessWidget {
  const HistoryScreen({super.key});

  String _dayLabel(DateTime d) {
    final now = DateTime.now();
    final day = DateTime(d.year, d.month, d.day);
    final today = DateTime(now.year, now.month, now.day);
    if (day == today) return I18n.t('date_today');
    if (day == today.subtract(const Duration(days: 1)))
      return I18n.t('date_yesterday');
    return DateFormat.yMMMMEEEEd(I18n.lang.value).format(d);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(I18n.t('history_title'))),
      body: FutureBuilder<List<Evaluation>>(
        future: AppDb.all(),
        builder: (_, snap) {
          if (!snap.hasData)
            return const Center(child: CircularProgressIndicator());
          final items = snap.data!;
          if (items.isEmpty) {
            return Padding(
              padding: const EdgeInsets.all(24),
              child: Center(child: CafeSays(I18n.t('history_empty'))),
            );
          }
          final rows = <Widget>[];
          String? lastDay;
          for (final e in items) {
            final label = _dayLabel(e.createdAt);
            if (label != lastDay) {
              rows.add(
                Padding(
                  padding: const EdgeInsets.fromLTRB(18, 18, 18, 6),
                  child: Text(
                    label,
                    style: Theme.of(context).textTheme.titleLarge,
                  ),
                ),
              );
              lastDay = label;
            }
            rows.add(_HistoryTile(e: e));
          }
          return ListView(children: rows);
        },
      ),
    );
  }
}

class _HistoryTile extends StatelessWidget {
  const _HistoryTile({required this.e});

  final Evaluation e;

  @override
  Widget build(BuildContext context) {
    final (text, color) = switch (e.state) {
      'roya' => (
        '${I18n.t('res_rust')} · ${e.pct < 10 ? e.pct.toStringAsFixed(1) : e.pct.round()} %',
        kLevelColor[e.level]!,
      ),
      'sin_roya' => (I18n.t('res_no_rust'), AppColors.green),
      _ => (I18n.t('res_inconclusive'), Colors.blueGrey),
    };
    return Card(
      margin: const EdgeInsets.symmetric(horizontal: 14, vertical: 5),
      color: Colors.white,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
      child: InkWell(
        borderRadius: BorderRadius.circular(16),
        onTap: () => Navigator.of(
          context,
        ).push(MaterialPageRoute(builder: (_) => ResultScreen(evaluation: e))),
        child: Padding(
          padding: const EdgeInsets.all(10),
          child: Row(
            children: [
              ClipRRect(
                borderRadius: BorderRadius.circular(12),
                child: Image.file(
                  File(e.processedPath),
                  width: 78,
                  height: 78,
                  fit: BoxFit.cover,
                  errorBuilder: (_, __, ___) => const SizedBox(
                    width: 78,
                    height: 78,
                    child: Icon(Icons.eco),
                  ),
                ),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      text,
                      style: TextStyle(
                        fontSize: 19,
                        fontWeight: FontWeight.w800,
                        color: color,
                      ),
                    ),
                    if (e.state == 'roya')
                      Text(
                        '${kLevelEmoji[e.level]} ${I18n.t('lvl_${e.level}')}',
                        style: const TextStyle(fontSize: 17),
                      ),
                    Text(
                      DateFormat.Hm().format(e.createdAt),
                      style: const TextStyle(
                        fontSize: 15,
                        color: Colors.black54,
                      ),
                    ),
                  ],
                ),
              ),
              Icon(
                e.synced ? Icons.cloud_done : Icons.cloud_queue,
                color: e.synced ? AppColors.green : Colors.black26,
              ),
            ],
          ),
        ),
      ),
    );
  }
}
