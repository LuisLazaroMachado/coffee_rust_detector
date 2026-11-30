# RoyaScan: diseño de la app

## 1. Para quién diseñamos

Agricultores familiares de café de Villa Rica (Pasco, Perú):
- usan el celular para WhatsApp y llamadas, pero tienen poca experiencia con apps;
- muchos leen con dificultad; trabajan en campo con luz solar fuerte y a veces sin señal;
- usan celulares Android de gama media-baja.

## 2. Qué dice la evidencia y qué aplicamos

| Evidencia | Decisión en RoyaScan |
|---|---|
| Las interfaces con poco texto y mucha imagen funcionan mucho mejor que las textuales con usuarios de baja alfabetización (Medhi et al., ACM TOCHI 2011; 90 participantes en 4 países) | Cada pantalla tiene **una acción principal grande**, con ícono e ilustración; los textos son de pocas palabras |
| Los íconos abstractos se malinterpretan: los agricultores leen los detalles del dibujo, no el concepto (piloto Maano, UNCDF) | Íconos **concretos** (una hoja, una cámara, un teléfono), no símbolos abstractos; se validarán en la prueba con agricultores |
| Las ilustraciones simples se entienden mejor que fotos o íconos abstractos (Shah et al., PeerJ 2025) | Cafetoncio y las guías usan ilustraciones simples de colores planos |
| La voz reduce la barrera de la lectura (EPFL; casos en India con voz en idioma local) | Botón **"Escuchar"**: Cafetoncio lee el resultado en voz alta con la voz del celular, que funciona sin internet |
| Los números se entienden de forma distinta según el usuario (estudio participativo en India) | El % va acompañado de una **barra visual** y del **semáforo**; sin decimales en la vista principal |
| Proceso recomendado: investigación → prototipo → prueba de usabilidad → iterar (GSMA AgriTech UX Guidebook) | Este diseño es la versión 1; se ajustará tras la prueba con 10 agricultores (OE5) |

## 3. Principios visuales

- **Alto contraste y letra grande** (mínimo 18 sp), legible al sol.
- **Semáforo** de severidad: ⚪ sana · 🟢 leve · 🟡 moderada · 🟠 severa · 🔴 muy severa. Siempre con texto, nunca solo color (accesibilidad para daltónicos).
- **Botones grandes** (mínimo 56 dp) y separados, para usar con las manos del trabajo de campo.
- **Paleta:** verde café (hojas), marrón grano (Cafetoncio), fondo crema claro.
- **Idiomas:** español (predeterminado) e inglés; se elige al primer uso.

## 4. Flujo principal

1. **Primera vez:** idioma → aviso de privacidad (foto y ubicación) → "¿Cómo te llamas?" → tutorial de Cafetoncio (se puede saltar).
2. **Inicio:** botón grande "Revisar una hoja" · historial · ayuda.
3. **Antes de la foto:** ejemplos de foto correcta e incorrecta.
4. **Cámara:** marco guía en forma de hoja.
5. **Control de calidad automático** (límites del estudio de robustez): si falla, se dice qué hacer ("acércate", "busca más luz", "no muevas el celular").
6. **Resultado:**
   - estado (ROYA / SIN ROYA / NO CONCLUYENTE) con su probabilidad;
   - % de hoja con roya, nivel con semáforo y confianza;
   - estado de la hoja;
   - otras enfermedades con su probabilidad;
   - foto con mapa de calor y recuadros, con interruptores;
   - botones "Escuchar" y "Qué hago", con las recomendaciones de Cafetoncio.
7. **No concluyente:** 1.er intento: "toma otra foto"; 2.º intento: resultado con aviso de confianza baja y botón para llamar al especialista.
8. **Historial:** lista por fecha con miniatura, nivel y semáforo; al tocar, abre el resultado.
9. **Sincronización:** invisible para el agricultor. Se sube sola cuando hay señal.

## 5. Arquitectura técnica (resumen; detalle en el documento final)

| Parte | Tecnología | Por qué |
|---|---|---|
| App | Flutter (Dart) | Un solo código; la app final es Android (APK) |
| IA en el celular | LiteRT (`roya_segmenter.tflite`) con el paquete `tflite_flutter` | Corre sin internet; permite delegado de GPU |
| Base de datos local | SQLite (`sqflite`) | Estándar, liviana, funciona sin conexión |
| Fotos | Carpeta privada de la app | No llenan la base de datos; se ven en el historial |
| Ubicación | `geolocator` (GPS del celular) | Funciona sin internet |
| Voz | `flutter_tts` (voz del sistema) | Sin internet, en español e inglés |
| Sincronización | Cola local + subida automática al recuperar conexión | El agricultor no hace nada |
| Servidor (fase siguiente) | Supabase (PostgreSQL + PostGIS + almacenamiento) | Base relacional con soporte geográfico; plan gratuito |

## Fuentes
- Medhi, Patnaik y Brunskill (2011), *Designing mobile interfaces for novice and low-literacy users*, ACM TOCHI: https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/ToCHI2711_Medhi.pdf
- UNCDF, *Entering the Era of Smartphones for Farmers*: https://www.uncdf.org/article/4004/entering-the-era-of-smartphones-for-farmers-surprises-and-discoveries
- Shah et al. (2025), PeerJ Computer Science: https://peerj.com/articles/cs-3150
- GSMA, *AgriTech UX Design Guidebook*: https://www.gsma.com/solutions-and-impact/connectivity-for-good/mobile-for-development/wp-content/uploads/2025/10/AgriTech-UX-Design-Guidebook.pdf
- EPFL, posición sobre interfaces de voz: https://infoscience.epfl.ch/record/173172/files/SIMPE_WS_positionPaperKnoche_camera-ready.pdf?version=1
