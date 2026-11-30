import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../core/i18n.dart';
import '../data/prefs.dart';
import 'cafetoncio.dart';
import 'onboarding.dart';
import 'theme.dart';
import 'voice_settings.dart';

/// Ayuda: tutorial de Cafetoncio, número y correo de soporte (también para capacitación), idioma.
class HelpScreen extends StatelessWidget {
  const HelpScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final tt = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(title: Text(I18n.t('help_title'))),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          CafeSays(I18n.t('cafe_hello')),
          const SizedBox(height: 20),
          FilledButton.icon(
            icon: const Icon(Icons.school),
            label: Text(I18n.t('help_tutorial')),
            onPressed: () => Navigator.of(
              context,
            ).push(MaterialPageRoute(builder: (_) => const TutorialScreen())),
          ),
          const SizedBox(height: 12),
          OutlinedButton.icon(
            icon: const Icon(Icons.record_voice_over),
            label: Text(I18n.t('voice_button')),
            onPressed: () => Navigator.of(context).push(
              MaterialPageRoute(builder: (_) => const VoiceSettingsScreen()),
            ),
          ),
          const SizedBox(height: 28),
          Text(I18n.t('help_support'), style: tt.titleLarge),
          const SizedBox(height: 10),
          OutlinedButton.icon(
            icon: const Icon(Icons.call),
            label: Text('${I18n.t('help_call')}  $kSupportPhoneLabel'),
            onPressed: () => launchUrl(Uri.parse('tel:$kSupportPhone')),
          ),
          const SizedBox(height: 10),
          OutlinedButton.icon(
            icon: const Icon(Icons.email_outlined),
            label: Text('${I18n.t('help_email')}  $kSupportEmail'),
            onPressed: () => launchUrl(Uri.parse('mailto:$kSupportEmail')),
          ),
          const SizedBox(height: 28),
          Text(I18n.t('help_language'), style: tt.titleLarge),
          const SizedBox(height: 10),
          ValueListenableBuilder<String>(
            valueListenable: I18n.lang,
            builder: (_, lang, __) => SegmentedButton<String>(
              segments: const [
                ButtonSegment(
                  value: 'es',
                  label: Text('Español', style: TextStyle(fontSize: 18)),
                ),
                ButtonSegment(
                  value: 'en',
                  label: Text('English', style: TextStyle(fontSize: 18)),
                ),
              ],
              selected: {lang},
              onSelectionChanged: (s) {
                Prefs.language = s.first;
                I18n.lang.value = s.first;
              },
              style: ButtonStyle(
                foregroundColor: WidgetStateProperty.all(AppColors.ink),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
