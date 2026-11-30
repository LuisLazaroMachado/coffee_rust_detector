# RoyaScan ☕

Detección temprana y evaluación de severidad de la roya del café (*Hemileia vastatrix*) con inteligencia artificial, **sin internet**, desde el celular del agricultor.

Proyecto de **Luis Lázaro Machado**, equipo *Los Cafetientíficos* (Gerencia de Proyectos en Computación, UPC).

## Qué hace
- Detecta si la hoja tiene roya y con qué probabilidad.
- Mide el **% de la hoja afectada** y asigna un **nivel de severidad de 0 a 4**, con semáforo y estado de la hoja.
- Muestra **dónde** está la roya (mapa de calor y cuadros) y la probabilidad de otras enfermedades (minador, phoma, ojo de gallo).
- Funciona sin señal; sube los diagnósticos al servidor cuando hay internet.
- Cafetoncio, la mascota, guía al agricultor, lee los resultados en voz alta y conversa con él cuando hay conexión.

## Estructura
| Carpeta | Contenido |
|---|---|
| `coffee_rust_detector/` | Datos, entrenamiento, evaluación y exportación del modelo (PyTorch → LiteRT), notebooks 01–05 |
| `royascan/` | App Android (Flutter): modelo en el celular, SQLite, sincronización, voz y chat |
| `royascan_servidor/` | Base de datos Supabase (PostgreSQL + PostGIS), función del chat y panel web (Next.js) |
| `documento_final/` | Documento técnico completo del desarrollo (PDF) |

## Resultados principales
- Detección de roya: **F1 93,8 %** en la prueba interna y **94,1 %** en fotos externas de Saposoa (Perú).
- Porcentaje de hoja afectada: error medio de **0,36 puntos**; nivel exacto en el **92 %** de las hojas.
- En el celular: **0,7–1,4 s** por foto en CPU, sin internet.

Los datasets públicos usados (BRACOL, CoffeeLeaf-CO-v2, Coffee leaf diseases y Saposoa) no se incluyen en el repositorio; sus fuentes se indican en `coffee_rust_detector/README.md` y en el documento técnico.
