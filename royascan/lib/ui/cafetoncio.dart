import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import 'theme.dart';

enum CafeMood { happy, talking, sleeping, worried }

/// Cafetoncio: un grano de café animado (dibujado con código, efecto 3D con degradados), con sombrero de paja
/// de cafetalero (cinta roja y una hoja de café) y bigote, para que el agricultor lo sienta cercano.
/// Salta suavemente, parpadea, mueve los brazos al hablar y duerme cuando no hay internet.
class Cafetoncio extends StatefulWidget {
  const Cafetoncio({super.key, this.size = 140, this.mood = CafeMood.happy});

  final double size;
  final CafeMood mood;

  @override
  State<Cafetoncio> createState() => _CafetoncioState();
}

class _CafetoncioState extends State<Cafetoncio>
    with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(
    vsync: this,
    duration: const Duration(seconds: 4),
  )..repeat();

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: widget.size,
      height: widget.size * 1.25,
      child: AnimatedBuilder(
        animation: _c,
        builder: (_, __) =>
            CustomPaint(painter: _BeanPainter(_c.value, widget.mood)),
      ),
    );
  }
}

class _BeanPainter extends CustomPainter {
  _BeanPainter(this.t, this.mood);

  final double t; // 0..1, ciclo de 4 s
  final CafeMood mood;

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width, h = size.height;
    final sleeping = mood == CafeMood.sleeping;
    final phase = t * 2 * math.pi;
    final bounce = sleeping ? 0.0 : math.sin(phase * 2).abs() * h * 0.04;
    final breathe = sleeping ? 1 + math.sin(phase) * 0.02 : 1.0;
    final cx = w / 2, cy = h * 0.58 - bounce;
    final rx = w * 0.36 * breathe, ry = h * 0.36 * breathe;

    // Sombra en el suelo
    canvas.drawOval(
      Rect.fromCenter(
        center: Offset(cx, h * 0.97),
        width: rx * (1.5 - bounce / h * 4),
        height: h * 0.05,
      ),
      Paint()..color = Colors.black.withValues(alpha: 0.15),
    );

    // Brazos
    final wave = mood == CafeMood.talking
        ? math.sin(phase * 4) * 0.5
        : math.sin(phase) * 0.12;
    final arm = Paint()
      ..color = AppColors.bean
      ..strokeWidth = w * 0.05
      ..strokeCap = StrokeCap.round;
    canvas.drawLine(
      Offset(cx - rx * 0.9, cy + ry * 0.05),
      Offset(cx - rx * 1.25, cy - ry * (0.15 + (sleeping ? -0.3 : wave))),
      arm,
    );
    canvas.drawLine(
      Offset(cx + rx * 0.9, cy + ry * 0.05),
      Offset(cx + rx * 1.25, cy + ry * 0.25),
      arm,
    );

    // Cuerpo con degradado radial (efecto 3D)
    final body = Rect.fromCenter(
      center: Offset(cx, cy),
      width: rx * 2,
      height: ry * 2,
    );
    canvas.drawOval(
      body,
      Paint()
        ..shader = RadialGradient(
          center: const Alignment(-0.35, -0.45),
          radius: 0.95,
          colors: const [
            Color(0xFFB07A52),
            AppColors.beanLight,
            AppColors.bean,
            Color(0xFF3E2216),
          ],
          stops: const [0.0, 0.35, 0.75, 1.0],
        ).createShader(body),
    );
    // Brillo
    canvas.drawOval(
      Rect.fromCenter(
        center: Offset(cx - rx * 0.38, cy - ry * 0.5),
        width: rx * 0.55,
        height: ry * 0.28,
      ),
      Paint()..color = Colors.white.withValues(alpha: 0.22),
    );
    // Surco central del grano
    final crease = Path()
      ..moveTo(cx + rx * 0.05, cy - ry * 0.92)
      ..cubicTo(
        cx - rx * 0.28,
        cy - ry * 0.35,
        cx + rx * 0.28,
        cy + ry * 0.35,
        cx - rx * 0.05,
        cy + ry * 0.92,
      );
    canvas.drawPath(
      crease,
      Paint()
        ..color = const Color(0xFF2E170D).withValues(alpha: 0.55)
        ..strokeWidth = w * 0.035
        ..style = PaintingStyle.stroke
        ..strokeCap = StrokeCap.round,
    );

    // Cara
    final eyeY = cy - ry * 0.15, eyeDx = rx * 0.42, eyeR = rx * 0.2;
    final blink =
        !sleeping && (t % 0.33) > 0.31; // parpadeo breve ~3 veces por ciclo
    for (final s in [-1.0, 1.0]) {
      final c = Offset(cx + s * eyeDx, eyeY);
      if (sleeping || blink) {
        canvas.drawArc(
          Rect.fromCircle(center: c, radius: eyeR * 0.8),
          0.2,
          math.pi - 0.4,
          false,
          Paint()
            ..color = const Color(0xFF1C0E07)
            ..strokeWidth = w * 0.025
            ..style = PaintingStyle.stroke
            ..strokeCap = StrokeCap.round,
        );
      } else {
        canvas.drawCircle(c, eyeR, Paint()..color = Colors.white);
        final look = Offset(
          math.sin(phase) * eyeR * 0.15,
          mood == CafeMood.worried ? eyeR * 0.2 : 0,
        );
        canvas.drawCircle(
          c + look,
          eyeR * 0.55,
          Paint()..color = const Color(0xFF1C0E07),
        );
        canvas.drawCircle(
          c + look + Offset(-eyeR * 0.18, -eyeR * 0.2),
          eyeR * 0.18,
          Paint()..color = Colors.white,
        );
      }
      // Mejillas
      canvas.drawOval(
        Rect.fromCenter(
          center: Offset(cx + s * rx * 0.6, cy + ry * 0.12),
          width: rx * 0.3,
          height: ry * 0.12,
        ),
        Paint()..color = const Color(0xFFFF8A80).withValues(alpha: 0.45),
      );
    }
    // Boca
    final mouth = Paint()
      ..color = const Color(0xFF1C0E07)
      ..strokeWidth = w * 0.025
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round;
    final mc = Offset(cx, cy + ry * 0.34);
    if (mood == CafeMood.talking) {
      final open = (math.sin(phase * 6).abs()) * ry * 0.12 + ry * 0.03;
      canvas.drawOval(
        Rect.fromCenter(center: mc, width: rx * 0.3, height: open),
        Paint()..color = const Color(0xFF5A1E14),
      );
    } else if (mood == CafeMood.worried) {
      canvas.drawArc(
        Rect.fromCenter(
          center: mc + Offset(0, ry * 0.1),
          width: rx * 0.4,
          height: ry * 0.2,
        ),
        math.pi + 0.3,
        math.pi - 0.6,
        false,
        mouth,
      );
    } else if (sleeping) {
      canvas.drawCircle(
        mc,
        rx * 0.05,
        Paint()..color = const Color(0xFF5A1E14),
      );
    } else {
      canvas.drawArc(
        Rect.fromCenter(center: mc, width: rx * 0.45, height: ry * 0.25),
        0.25,
        math.pi - 0.5,
        false,
        mouth,
      );
    }

    // Bigote (se mueve un poco al hablar)
    final wig = mood == CafeMood.talking
        ? math.sin(phase * 6) * ry * 0.02
        : 0.0;
    final mo = Offset(cx, cy + ry * 0.16 + wig);
    final stache = Paint()..color = const Color(0xFF24120A);
    for (final s in [-1.0, 1.0]) {
      final half = Path()
        ..moveTo(mo.dx, mo.dy - ry * 0.02)
        ..cubicTo(
          mo.dx + s * rx * 0.18,
          mo.dy - ry * 0.1,
          mo.dx + s * rx * 0.42,
          mo.dy - ry * 0.06,
          mo.dx + s * rx * 0.5,
          mo.dy + ry * 0.04,
        )
        ..cubicTo(
          mo.dx + s * rx * 0.38,
          mo.dy + ry * 0.03,
          mo.dx + s * rx * 0.2,
          mo.dy + ry * 0.09,
          mo.dx,
          mo.dy + ry * 0.04,
        )
        ..close();
      canvas.drawPath(half, stache);
    }

    // Sombrero de paja (se ladea al dormir)
    canvas.save();
    canvas.translate(cx, cy - ry * 0.74);
    canvas.rotate(sleeping ? 0.22 : math.sin(phase) * 0.04);
    final straw = const Color(0xFFE6C27A), strawDark = const Color(0xFFB98B3E);
    final brim = Rect.fromCenter(
      center: Offset.zero,
      width: rx * 2.5,
      height: ry * 0.34,
    );
    canvas.drawOval(
      brim,
      Paint()
        ..shader = LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [straw, strawDark],
        ).createShader(brim),
    );
    final crownW = rx * 1.15, crownH = ry * 0.5;
    final crown = Path()
      ..moveTo(-crownW / 2, 0)
      ..cubicTo(
        -crownW / 2,
        -crownH * 0.8,
        -crownW * 0.32,
        -crownH,
        0,
        -crownH * 0.88,
      )
      ..cubicTo(
        crownW * 0.32,
        -crownH,
        crownW / 2,
        -crownH * 0.8,
        crownW / 2,
        0,
      )
      ..close();
    canvas.drawPath(
      crown,
      Paint()
        ..shader = LinearGradient(
          colors: [const Color(0xFFF1D592), straw, strawDark],
          stops: const [0.0, 0.5, 1.0],
        ).createShader(Rect.fromLTWH(-crownW / 2, -crownH, crownW, crownH)),
    );
    // Tejido de la paja
    final weave = Paint()
      ..color = strawDark.withValues(alpha: 0.5)
      ..strokeWidth = w * 0.006;
    for (var i = 1; i < 4; i++) {
      final y = -crownH * i / 4.6;
      canvas.drawLine(
        Offset(-crownW * 0.47, y),
        Offset(crownW * 0.47, y),
        weave,
      );
    }
    // Cinta roja y hoja de café
    final band = Rect.fromLTWH(
      -crownW / 2,
      -crownH * 0.24,
      crownW,
      crownH * 0.2,
    );
    canvas.drawRect(band, Paint()..color = const Color(0xFFB3261E));
    final lf = Path()
      ..moveTo(crownW * 0.22, -crownH * 0.14)
      ..quadraticBezierTo(
        crownW * 0.45,
        -crownH * 0.6,
        crownW * 0.62,
        -crownH * 0.5,
      )
      ..quadraticBezierTo(
        crownW * 0.5,
        -crownH * 0.12,
        crownW * 0.22,
        -crownH * 0.14,
      );
    canvas.drawPath(lf, Paint()..color = const Color(0xFF4E8F3A));
    canvas.drawLine(
      Offset(crownW * 0.22, -crownH * 0.14),
      Offset(crownW * 0.55, -crownH * 0.45),
      Paint()
        ..color = const Color(0xFF2F5E22)
        ..strokeWidth = w * 0.008,
    );
    canvas.restore();

    // "Zzz" flotando cuando duerme
    if (sleeping) {
      for (var i = 0; i < 3; i++) {
        final k = (t + i / 3) % 1.0;
        final tp = TextPainter(
          text: TextSpan(
            text: 'z',
            style: TextStyle(
              fontSize: w * (0.1 + 0.05 * i),
              fontWeight: FontWeight.w900,
              color: AppColors.bean.withValues(alpha: 1 - k),
            ),
          ),
          textDirection: TextDirection.ltr,
        )..layout();
        tp.paint(
          canvas,
          Offset(cx + rx * 0.6 + k * w * 0.2, cy - ry * 0.9 - k * h * 0.25),
        );
      }
    }
  }

  @override
  bool shouldRepaint(_BeanPainter old) => old.t != t || old.mood != mood;
}

/// Globo de diálogo de Cafetoncio.
class SpeechBubble extends StatelessWidget {
  const SpeechBubble(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 14),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(22),
        border: Border.all(color: AppColors.beanLight, width: 2),
        boxShadow: const [
          BoxShadow(
            color: Color(0x22000000),
            blurRadius: 8,
            offset: Offset(0, 3),
          ),
        ],
      ),
      child: Text(text, style: Theme.of(context).textTheme.bodyLarge),
    );
  }
}

/// Cafetoncio con su globo, uno al lado del otro.
class CafeSays extends StatelessWidget {
  const CafeSays(
    this.text, {
    super.key,
    this.mood = CafeMood.happy,
    this.size = 110,
  });

  final String text;
  final CafeMood mood;
  final double size;

  @override
  Widget build(BuildContext context) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.center,
      children: [
        Cafetoncio(size: size, mood: mood),
        const SizedBox(width: 8),
        Expanded(child: SpeechBubble(text)),
      ],
    );
  }
}
