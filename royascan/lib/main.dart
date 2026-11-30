import 'package:flutter_localizations/flutter_localizations.dart'
    hide GlobalMaterialLocalizations, GlobalCupertinoLocalizations;
import 'package:cupertino_ui/cupertino_ui.dart'
    as cupertino
    show GlobalCupertinoLocalizations;
import 'package:intl/date_symbol_data_local.dart';
import 'package:material_ui/material_ui.dart';

import 'core/config.dart';
import 'core/detector.dart';
import 'core/i18n.dart';
import 'data/prefs.dart';
import 'services/sync.dart';
import 'ui/home.dart';
import 'ui/onboarding.dart';
import 'ui/theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await Prefs.init();
  await ModelConfig.load();
  await initializeDateFormatting('es');
  await initializeDateFormatting('en');
  I18n.lang.value = Prefs.language ?? 'es';
  Detector.load(); // carga el modelo en segundo plano mientras el agricultor ve la pantalla de inicio
  SyncService.init(); // subida automática cuando haya señal (si el servidor está configurado)
  runApp(const RoyaScanApp());
}

class RoyaScanApp extends StatelessWidget {
  const RoyaScanApp({super.key});

  @override
  Widget build(BuildContext context) {
    return ValueListenableBuilder<String>(
      valueListenable: I18n.lang,
      builder: (_, lang, __) => MaterialApp(
        title: 'RoyaScan',
        debugShowCheckedModeBanner: false,
        theme: buildTheme(),
        locale: Locale(lang),
        supportedLocales: const [Locale('es'), Locale('en')],
        localizationsDelegates: const [
          GlobalMaterialLocalizations.delegate,
          GlobalWidgetsLocalizations.delegate,
          cupertino.GlobalCupertinoLocalizations.delegate,
        ],
        home: Prefs.onboardingDone
            ? const HomeScreen()
            : const OnboardingScreen(),
      ),
    );
  }
}
