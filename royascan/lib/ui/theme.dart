import 'package:material_ui/material_ui.dart';

/// Paleta: verde café (hojas), marrón grano (Cafetoncio), fondo crema. Letra grande y alto contraste (uso al sol).
class AppColors {
  static const green = Color(0xFF2E6B3F);
  static const greenLight = Color(0xFFDDEBD7);
  static const bean = Color(0xFF6B3E26);
  static const beanLight = Color(0xFF9C6644);
  static const cream = Color(0xFFFFF8EC);
  static const ink = Color(0xFF1F1A17);
}

ThemeData buildTheme() {
  final scheme = ColorScheme.fromSeed(
    seedColor: AppColors.green,
    surface: AppColors.cream,
  );
  return ThemeData(
    colorScheme: scheme,
    scaffoldBackgroundColor: AppColors.cream,
    textTheme: const TextTheme(
      headlineMedium: TextStyle(
        fontSize: 28,
        fontWeight: FontWeight.w800,
        color: AppColors.ink,
      ),
      titleLarge: TextStyle(
        fontSize: 22,
        fontWeight: FontWeight.w700,
        color: AppColors.ink,
      ),
      bodyLarge: TextStyle(fontSize: 19, color: AppColors.ink, height: 1.35),
      bodyMedium: TextStyle(fontSize: 17, color: AppColors.ink, height: 1.35),
      labelLarge: TextStyle(fontSize: 19, fontWeight: FontWeight.w700),
    ),
    appBarTheme: const AppBarTheme(
      backgroundColor: AppColors.cream,
      foregroundColor: AppColors.ink,
      elevation: 0,
      centerTitle: true,
      titleTextStyle: TextStyle(
        fontSize: 22,
        fontWeight: FontWeight.w800,
        color: AppColors.ink,
      ),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        minimumSize: const Size.fromHeight(60),
        backgroundColor: AppColors.green,
        textStyle: const TextStyle(fontSize: 20, fontWeight: FontWeight.w800),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(18)),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        minimumSize: const Size.fromHeight(56),
        foregroundColor: AppColors.green,
        side: const BorderSide(color: AppColors.green, width: 2),
        textStyle: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(18)),
      ),
    ),
  );
}
