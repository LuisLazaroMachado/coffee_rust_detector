# RoyaScan: app móvil

App Android (Flutter) que detecta la roya del café en una foto de hoja, **sin internet**. Muestra:
- si hay roya, con su probabilidad;
- el % de hoja afectada y su rango;
- el nivel 0–4 con semáforo y su confianza;
- otras enfermedades (minador, phoma, ojo de gallo) con su probabilidad;
- mapa de calor y cuadros;
- recomendaciones de Cafetoncio.

El modelo de IA viene de `../coffee_rust_detector` (ver sus notebooks 01–05).

## Estructura

```
lib/
  core/
    config.dart       contrato modelo ↔ app (lee assets/model/model_card.json y quality_gates.json)
    severity.dart     escala 0 / ≤5 / 5–10 / 10–20 / ≥20 % (idéntica a rustcore/severity.py)
    image_prep.dart   letterbox 640×640, normalización ImageNet, control de calidad (nitidez, oscuridad, sol)
    detector.dart     intérprete LiteRT en un hilo propio; GPU si el celular la soporta, si no CPU (4 hilos)
    analysis.dart     % de roya, rango, nivel, confianza, recuadros, mapa de calor, enfermedades
    i18n.dart         textos en español e inglés
  data/
    db.dart           SQLite local (evaluaciones); las fotos se guardan como archivos
    prefs.dart        perfil local: idioma, nombre, privacidad, tutorial
  services/
    scan.dart         flujo completo de un diagnóstico
    device.dart       GPS (sin internet), voz del celular, conectividad
  ui/                 pantallas: bienvenida, tutorial, inicio, guía de foto, cámara, resultado, historial, ayuda, Cafetoncio
assets/
  model/              roya_segmenter.tflite + model_card.json + quality_gates.json (copiados desde coffee_rust_detector/artifacts/export)
  guide/              fotos de ejemplo: correcta, borrosa, oscura, de lejos
docs/DISENO.md        decisiones de diseño basadas en evidencia (usuarios con poca experiencia digital)
```

## Compilar

Entorno instalado en `D:\dev` (Flutter 3.50.1, JDK 21, Android SDK, NDK). Antes de cada comando, en Git Bash:

```
source /d/dev/env.sh
flutter pub get
flutter build apk --release      # genera build/app/outputs/flutter-apk/app-release.apk
```

## Pendiente (fases siguientes)

- Subida automática al servidor (Supabase) cuando haya señal; hoy cada evaluación queda marcada como "no sincronizada".
- Chat de Cafetoncio con un modelo de IA gratuito (con internet).
- Prueba en un celular real: medir tiempo de respuesta y verificar la orientación de las fotos de la cámara.
