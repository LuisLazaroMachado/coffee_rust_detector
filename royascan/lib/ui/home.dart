import 'package:material_ui/material_ui.dart';

import '../core/i18n.dart';
import '../data/prefs.dart';
import '../services/device.dart';
import 'cafetoncio.dart';
import 'capture.dart';
import 'chat.dart';
import 'help.dart';
import 'history.dart';
import 'theme.dart';

class HomeScreen extends StatelessWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final tt = Theme.of(context).textTheme;
    return Scaffold(
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(22),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(
                I18n.t('home_hello', {'name': Prefs.farmerName}),
                style: tt.headlineMedium,
              ),
              const SizedBox(height: 8),
              StreamBuilder<bool>(
                stream: Net.online,
                builder: (_, snap) => snap.data == false
                    ? CafeSays(
                        I18n.t('cafe_sleep'),
                        mood: CafeMood.sleeping,
                        size: 100,
                      )
                    : CafeSays(I18n.t('cafe_t1'), size: 100),
              ),
              const Spacer(),
              _BigButton(
                icon: Icons.photo_camera,
                label: I18n.t('home_check_leaf'),
                color: AppColors.green,
                onTap: () => Navigator.of(
                  context,
                ).push(MaterialPageRoute(builder: (_) => const GuideScreen())),
                height: 150,
              ),
              const SizedBox(height: 16),
              Row(
                children: [
                  Expanded(
                    child: _BigButton(
                      icon: Icons.photo_library,
                      label: I18n.t('home_history'),
                      color: AppColors.bean,
                      onTap: () => Navigator.of(context).push(
                        MaterialPageRoute(
                          builder: (_) => const HistoryScreen(),
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(width: 16),
                  Expanded(
                    child: _BigButton(
                      icon: Icons.help_outline,
                      label: I18n.t('home_help'),
                      color: AppColors.beanLight,
                      onTap: () => Navigator.of(context).push(
                        MaterialPageRoute(builder: (_) => const HelpScreen()),
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 16),
              OutlinedButton.icon(
                icon: const Icon(Icons.chat_bubble_outline),
                label: Text(I18n.t('home_chat')),
                onPressed: () => Navigator.of(
                  context,
                ).push(MaterialPageRoute(builder: (_) => const ChatScreen())),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _BigButton extends StatelessWidget {
  const _BigButton({
    required this.icon,
    required this.label,
    required this.color,
    required this.onTap,
    this.height = 120,
  });

  final IconData icon;
  final String label;
  final Color color;
  final VoidCallback onTap;
  final double height;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: color,
      borderRadius: BorderRadius.circular(24),
      child: InkWell(
        borderRadius: BorderRadius.circular(24),
        onTap: onTap,
        child: SizedBox(
          height: height,
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Icon(icon, size: height * 0.38, color: Colors.white),
              const SizedBox(height: 8),
              Text(
                label,
                textAlign: TextAlign.center,
                style: const TextStyle(
                  color: Colors.white,
                  fontSize: 21,
                  fontWeight: FontWeight.w800,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
