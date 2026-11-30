"""Escala de severidad del equipo y textos para el agricultor.

Escala adaptada de SENASA (2012): se conservan sus cortes oficiales de 5 % y 20 %; el tramo 5–20 % se divide
en dos (5–10 y 10–20) para dar más detalle donde está la mayoría de los casos de campo; todo lo que supera 20 %
se agrupa como nivel máximo, porque desde ahí la hoja está en riesgo (Cenicafé AT 498: con más de 30 % "puede
ocurrir su caída") y no hay datos para distinguir 21–50 % de > 50 %.
"""

MIN_PCT = 0.1   # por debajo de 0,1 % de la hoja se considera ruido de píxeles → sin roya

GRADOS = {
    0: ("Sin roya", "0 %", "⚪"),
    1: ("Leve", "≤ 5 %", "🟢"),
    2: ("Moderada", "5 – 10 %", "🟡"),
    3: ("Severa", "10 – 20 %", "🟠"),
    4: ("Muy severa", "≥ 20 %", "🔴"),
}

ESTADO_HOJA = {   # semáforo que verá el agricultor
    0: "Hoja sana",
    1: "Recuperable: la hoja sigue funcionando",
    2: "Atención: conviene actuar pronto",
    3: "En riesgo: la hoja pierde capacidad de alimentar a la planta",
    4: "Crítico: la hoja probablemente se perderá",
}

INFO_PLANTA = ("Según el manejo integrado de la roya (SENASA / INIA), una planta con menos del 30 % de sus hojas "
               "enfermas puede recuperarse sin perder la cosecha; si pierde más del 60 % de sus hojas, normalmente "
               "solo se recupera con poda o recepa. Revisa varias hojas de la misma planta.")


def grado(pct: float) -> int:
    """% de hoja con roya → nivel 0–4 (intervalos continuos, sin huecos)."""
    if pct < MIN_PCT:
        return 0
    if pct <= 5:
        return 1
    if pct <= 10:
        return 2
    if pct < 20:
        return 3
    return 4
