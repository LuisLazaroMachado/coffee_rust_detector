import 'package:material_ui/material_ui.dart';

import '../core/i18n.dart';
import '../data/prefs.dart';
import 'cafetoncio.dart';
import 'home.dart';
import 'theme.dart';

/// Primera vez: idioma → aviso de privacidad → nombre → tutorial.
class OnboardingScreen extends StatefulWidget {
  const OnboardingScreen({super.key});

  @override
  State<OnboardingScreen> createState() => _OnboardingScreenState();
}

class _OnboardingScreenState extends State<OnboardingScreen> {
  int step = 0;
  final _name = TextEditingController(text: Prefs.farmerName);

  void _setLang(String l) {
    Prefs.language = l;
    I18n.lang.value = l;
    setState(() => step = 1);
  }

  @override
  Widget build(BuildContext context) {
    final tt = Theme.of(context).textTheme;
    return Scaffold(
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: switch (step) {
            0 => Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                const Cafetoncio(size: 150),
                const SizedBox(height: 16),
                Text('RoyaScan', style: tt.headlineMedium),
                const SizedBox(height: 32),
                Text(
                  'Elige tu idioma · Choose your language',
                  style: tt.bodyLarge,
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: 20),
                FilledButton(
                  onPressed: () => _setLang('es'),
                  child: const Text('🇵🇪  Español'),
                ),
                const SizedBox(height: 14),
                OutlinedButton(
                  onPressed: () => _setLang('en'),
                  child: const Text('🇬🇧  English'),
                ),
              ],
            ),
            1 => Column(
              children: [
                const SizedBox(height: 12),
                const Icon(
                  Icons.privacy_tip_outlined,
                  size: 64,
                  color: AppColors.green,
                ),
                const SizedBox(height: 12),
                Text(I18n.t('privacy_title'), style: tt.headlineMedium),
                const SizedBox(height: 16),
                Expanded(
                  child: SingleChildScrollView(
                    child: Text(I18n.t('privacy_body'), style: tt.bodyLarge),
                  ),
                ),
                FilledButton(
                  onPressed: () {
                    Prefs.privacyAccepted = true;
                    setState(() => step = 2);
                  },
                  child: Text(I18n.t('privacy_accept')),
                ),
              ],
            ),
            _ => Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                CafeSays(I18n.t('name_question'), mood: CafeMood.talking),
                const SizedBox(height: 24),
                TextField(
                  controller: _name,
                  style: const TextStyle(fontSize: 22),
                  textCapitalization: TextCapitalization.words,
                  decoration: InputDecoration(
                    hintText: I18n.t('name_hint'),
                    filled: true,
                    fillColor: Colors.white,
                    border: OutlineInputBorder(
                      borderRadius: BorderRadius.circular(16),
                    ),
                  ),
                  onChanged: (_) => setState(() {}),
                ),
                const SizedBox(height: 20),
                FilledButton(
                  onPressed: _name.text.trim().isEmpty
                      ? null
                      : () {
                          Prefs.farmerName = _name.text;
                          Navigator.of(context).pushReplacement(
                            MaterialPageRoute(
                              builder: (_) =>
                                  const TutorialScreen(goHomeAfter: true),
                            ),
                          );
                        },
                  child: Text(I18n.t('continue')),
                ),
              ],
            ),
          },
        ),
      ),
    );
  }
}

/// Tutorial de Cafetoncio (se puede saltar). También se abre desde Ayuda.
class TutorialScreen extends StatefulWidget {
  const TutorialScreen({super.key, this.goHomeAfter = false});

  final bool goHomeAfter;

  @override
  State<TutorialScreen> createState() => _TutorialScreenState();
}

class _TutorialScreenState extends State<TutorialScreen> {
  final _pages = PageController();
  int page = 0;
  static const _keys = [
    'cafe_hello',
    'cafe_t1',
    'cafe_t2',
    'cafe_t3',
    'cafe_t4',
    'cafe_t5',
  ];
  static const _icons = [
    Icons.waving_hand,
    Icons.photo_camera,
    Icons.wifi_off,
    Icons.traffic,
    Icons.volume_up,
    Icons.history,
  ];

  void _finish() {
    Prefs.tutorialSeen = true;
    if (widget.goHomeAfter) {
      Navigator.of(
        context,
      ).pushReplacement(MaterialPageRoute(builder: (_) => const HomeScreen()));
    } else {
      Navigator.of(context).pop();
    }
  }

  @override
  Widget build(BuildContext context) {
    final last = page == _keys.length - 1;
    return Scaffold(
      appBar: AppBar(
        actions: [
          TextButton(
            onPressed: _finish,
            child: Text(I18n.t('skip'), style: const TextStyle(fontSize: 18)),
          ),
        ],
      ),
      body: SafeArea(
        child: Column(
          children: [
            Expanded(
              child: PageView.builder(
                controller: _pages,
                itemCount: _keys.length,
                onPageChanged: (i) => setState(() => page = i),
                itemBuilder: (_, i) => Padding(
                  padding: const EdgeInsets.all(24),
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      Icon(_icons[i], size: 56, color: AppColors.green),
                      const SizedBox(height: 18),
                      Cafetoncio(
                        size: 170,
                        mood: i == 0 ? CafeMood.happy : CafeMood.talking,
                      ),
                      const SizedBox(height: 18),
                      SpeechBubble(
                        I18n.t(_keys[i], {'name': Prefs.farmerName}),
                      ),
                    ],
                  ),
                ),
              ),
            ),
            Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: List.generate(
                _keys.length,
                (i) => Container(
                  margin: const EdgeInsets.all(4),
                  width: i == page ? 22 : 10,
                  height: 10,
                  decoration: BoxDecoration(
                    color: i == page ? AppColors.green : AppColors.greenLight,
                    borderRadius: BorderRadius.circular(5),
                  ),
                ),
              ),
            ),
            Padding(
              padding: const EdgeInsets.all(20),
              child: FilledButton(
                onPressed: last
                    ? _finish
                    : () => _pages.nextPage(
                        duration: const Duration(milliseconds: 300),
                        curve: Curves.easeOut,
                      ),
                child: Text(I18n.t(last ? 'start' : 'next')),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
