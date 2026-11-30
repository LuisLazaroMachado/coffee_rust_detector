"""Recorre la app en el emulador tocando botones por su texto y guarda capturas (prueba de interfaz).
Uso: python tool/ui_drive.py <comando> [args]   comandos: tap "texto" | shot nombre | type "texto" | back | wait seg"""
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

ADB = r"D:\dev\android-sdk\platform-tools\adb.exe"
OUT = os.path.join(os.path.dirname(__file__), "..", "docs", "capturas")
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")


def adb(*a, binary=False):
    return subprocess.run([ADB, *a], capture_output=True, env=ENV).stdout if binary else \
        subprocess.run([ADB, *a], capture_output=True, text=True, env=ENV, encoding="utf-8", errors="replace").stdout


def nodes():
    adb("shell", "uiautomator", "dump", "/sdcard/ui.xml")
    xml = adb("shell", "cat", "/sdcard/ui.xml")
    xml = xml[xml.find("<?xml"):]
    return ET.fromstring(xml).iter("node")


def tap(text, contains=True):
    for _ in range(10):
        for n in nodes():
            label = (n.get("text") or "") + " " + (n.get("content-desc") or "")
            if (text.lower() in label.lower()) if contains else label.strip() == text:
                x1, y1, x2, y2 = map(int, re.findall(r"\d+", n.get("bounds")))
                adb("shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))
                print(f"tap '{text}' en {(x1 + x2) // 2},{(y1 + y2) // 2}")
                return True
        time.sleep(1.5)
    print(f"NO ENCONTRADO: '{text}'")
    return False


def shot(name):
    os.makedirs(OUT, exist_ok=True)
    png = adb("exec-out", "screencap", "-p", binary=True)
    with open(os.path.join(OUT, f"{name}.png"), "wb") as f:
        f.write(png)
    print("captura", name)


if __name__ == "__main__":
    args = sys.argv[1:]
    while args:
        cmd = args.pop(0)
        if cmd == "tap":
            tap(args.pop(0))
        elif cmd == "shot":
            shot(args.pop(0))
        elif cmd == "type":
            adb("shell", "input", "text", args.pop(0).replace(" ", "%s"))
        elif cmd == "back":
            adb("shell", "input", "keyevent", "4")
        elif cmd == "wait":
            time.sleep(float(args.pop(0)))
