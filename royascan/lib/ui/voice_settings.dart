import 'package:material_ui/material_ui.dart';

import '../core/i18n.dart';
import '../data/prefs.dart';
import '../services/device.dart';
import 'cafetoncio.dart';
import 'theme.dart';

/// Elegir la voz de Cafetoncio entre las voces instaladas en el celular (gratis y sin internet) y su tono.
class VoiceSettingsScreen extends StatefulWidget {
  const VoiceSettingsScreen({super.key});

  @override
  State<VoiceSettingsScreen> createState() => _VoiceSettingsScreenState();
}

class _VoiceSettingsScreenState extends State<VoiceSettingsScreen> {
  List<({String name, String locale})>? _voices;
  String? _selected = Prefs.voiceFor(I18n.lang.value);
  double _pitch = Prefs.voicePitch;

  static const _countries = {
    'US': 'Latinoamérica',
    'MX': 'México',
    'ES': 'España',
    'PE': 'Perú',
    'CO': 'Colombia',
    'AR': 'Argentina',
    'GB': 'UK',
    'AU': 'Australia',
    'IN': 'India',
  };

  @override
  void initState() {
    super.initState();
    Voice.offlineVoices().then((v) {
      if (mounted) setState(() => _voices = v);
    });
  }

  @override
  void dispose() {
    Voice.stop();
    super.dispose();
  }

  void _test() => Voice.say(I18n.t('voice_sample', {'name': Prefs.farmerName}));

  String _label(int i, String locale) {
    final cc = locale.replaceAll('_', '-').split('-').last.toUpperCase();
    return '${I18n.t('voice_n')} ${i + 1} · ${_countries[cc] ?? cc}';
  }

  @override
  Widget build(BuildContext context) {
    final tt = Theme.of(context).textTheme;
    final voices = _voices;
    return Scaffold(
      appBar: AppBar(title: Text(I18n.t('voice_title'))),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          CafeSays(I18n.t('voice_intro'), mood: CafeMood.talking, size: 80),
          const SizedBox(height: 20),
          Text(I18n.t('voice_pitch'), style: tt.titleLarge),
          const SizedBox(height: 8),
          SegmentedButton<double>(
            segments: [
              ButtonSegment(value: 0.8, label: Text(I18n.t('voice_low'))),
              ButtonSegment(value: 1.0, label: Text(I18n.t('voice_normal'))),
              ButtonSegment(value: 1.35, label: Text(I18n.t('voice_high'))),
            ],
            selected: {_pitch},
            onSelectionChanged: (s) {
              setState(() => _pitch = s.first);
              Prefs.voicePitch = s.first;
              _test();
            },
            style: ButtonStyle(
              foregroundColor: WidgetStateProperty.all(AppColors.ink),
            ),
          ),
          const SizedBox(height: 24),
          Text(I18n.t('voice_choose'), style: tt.titleLarge),
          const SizedBox(height: 8),
          if (voices == null)
            const Center(
              child: Padding(
                padding: EdgeInsets.all(20),
                child: CircularProgressIndicator(),
              ),
            )
          else ...[
            _tile(I18n.t('voice_default'), null),
            for (var i = 0; i < voices.length; i++)
              _tile(
                _label(i, voices[i].locale),
                '${voices[i].name}|${voices[i].locale}',
              ),
          ],
          const SizedBox(height: 20),
          Card(
            color: AppColors.cream,
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Text(I18n.t('voice_more'), style: tt.bodyLarge),
            ),
          ),
        ],
      ),
    );
  }

  Widget _tile(String label, String? value) {
    final sel = _selected == value;
    return Card(
      color: sel ? const Color(0xFFDDEBD7) : Colors.white,
      child: ListTile(
        leading: Icon(
          sel ? Icons.check_circle : Icons.circle_outlined,
          color: AppColors.green,
          size: 30,
        ),
        title: Text(label, style: const TextStyle(fontSize: 18)),
        trailing: const Icon(Icons.volume_up, color: AppColors.green),
        onTap: () {
          setState(() => _selected = value);
          Prefs.setVoiceFor(I18n.lang.value, value);
          _test();
        },
      ),
    );
  }
}
