#!/usr/bin/env python3
"""Erzeugt Addon-Icon (512x512) und Hintergrundbild (1280x720) als PNG, rein berechnet, ohne PIL und ohne fremde Vorlagen.

Motiv: Ein gezeichnetes Radio ueber einem Schalter in Stellung 'an' auf blauem Verlauf.
Das Bild ist komplett selbst gezeichnet: keine Logos, Fotos oder personenbezogenen Daten.

  python tools/make_icon.py
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_media import write_png  # noqa: E402

ADDON = Path(__file__).resolve().parent.parent / "plugin.audio.0nradio"
WHITE = (255, 255, 255)
BLUE = (13, 82, 150)
SS = 3  # Uebertastung je Achse (Kantenglaettung)


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def rrect(u, v, x0, y0, x1, y1, r):
    """Liegt (u, v) im Rechteck mit abgerundeten Ecken (Radius r)?"""
    cx, cy, hw, hh = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    qx, qy = max(abs(u - cx) - (hw - r), 0), max(abs(v - cy) - (hh - r), 0)
    return qx * qx + qy * qy <= r * r


def disc(u, v, cx, cy, r):
    return (u - cx) ** 2 + (v - cy) ** 2 <= r * r


def capsule(u, v, x0, y0, x1, y1, r):
    """Strecke (x0,y0)-(x1,y1) mit Dicke 2r und runden Enden."""
    dx, dy = x1 - x0, y1 - y0
    t = max(0.0, min(1.0, ((u - x0) * dx + (v - y0) * dy) / (dx * dx + dy * dy)))
    return disc(u, v, x0 + t * dx, y0 + t * dy, r)


def scene(x, y, size):
    """Farbe (r, g, b) im Punkt (x, y) einer quadratischen Szene der Kantenlaenge `size`."""
    u, v = x / size * 512, y / size * 512  # in Icon-Koordinaten 512x512
    col = mix((20, 104, 176), (8, 52, 100), v / 512)          # blauer Verlauf
    col = mix(col, (60, 150, 220), max(0.0, 1 - math.hypot(u - 256, v - 230) / 330) ** 2 * 0.5)
    # Radio: Gehaeuse, Antenne
    if rrect(u, v, 92, 118, 420, 292, 30) or capsule(u, v, 350, 118, 408, 44, 7) or disc(u, v, 410, 40, 13):
        col = WHITE
        # Lautsprecher links, Skala und Schlitze rechts
        if disc(u, v, 170, 205, 52):
            col = BLUE
            if disc(u, v, 170, 205, 34):
                col = WHITE
            if disc(u, v, 170, 205, 14):
                col = BLUE
        if disc(u, v, 336, 170, 28) or rrect(u, v, 292, 222, 388, 234, 6) or rrect(u, v, 292, 248, 388, 260, 6):
            col = BLUE
    # Schalter in Stellung "an": Kapsel mit Knopf rechts
    if rrect(u, v, 92, 332, 420, 432, 50):
        col = WHITE
        if disc(u, v, 370, 382, 34):
            col = BLUE
            if disc(u, v, 370, 382, 12):
                col = WHITE
    return col


def render(path, w, h, square):
    def pixel(px, py):
        acc = [0.0, 0.0, 0.0]
        for sy in range(SS):
            for sx in range(SS):
                x = px + (sx + 0.5) / SS
                y = py + (sy + 0.5) / SS
                if square:
                    c = scene(x, y, w)
                else:  # Breitbild: Szene mittig in der Hoehe, Rand ausgeblendet
                    c = scene(x - (w - h) / 2, y, h) if abs(x - w / 2) < h / 2 else scene(0, y, h)
                for i in range(3):
                    acc[i] += c[i]
        n = SS * SS
        return (int(acc[0] / n), int(acc[1] / n), int(acc[2] / n), 255)
    write_png(path, w, h, pixel)


if __name__ == "__main__":
    res = ADDON / "resources"
    render(res / "icon.png", 512, 512, True)
    render(res / "fanart.png", 1280, 720, False)
    print("icon.png, fanart.png ->", res)
