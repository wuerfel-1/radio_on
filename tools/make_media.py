#!/usr/bin/env python3
"""Erzeugt die Grafiken des Vollbild-Fensters als PNG (nur Standardbibliothek, kein PIL).

  white.png         4x4 weiss      -> einfarbiger Hintergrund per colordiffuse
  mask_round.png    520x520        -> abgerundete Ecken (Kodi: diffuse-Maske), Radius wie die HA-Karte (20/372)
  shadow.png        640x640        -> weicher Schatten um das Cover (0 20px 55px rgba(0,0,0,.65))
  gradient_h.png    256x1          -> dunkler Verlauf (links .55, bei 45 % .2, rechts .6), gestreckt aufs Vollbild
  bg_default.png    192x108        -> Standard-Hintergrund ohne Cover (radial #33343f -> #0b0b0f, Mitte 50 % / 35 %)
"""
import math
import struct
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "plugin.audio.0nradio" / "resources" / "skins" / "default" / "media"


def write_png(path, w, h, pixel):
    """pixel(x, y) -> (r, g, b, a) mit Werten 0..255."""
    raw = bytearray()
    for y in range(h):
        raw.append(0)  # Filter: keiner
        for x in range(w):
            raw.extend(bytes(pixel(x, y)))

    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")
    path.write_bytes(png)


def rounded_sd(px, py, cx, cy, half, radius):
    """Vorzeichenbehaftete Entfernung zu einem Quadrat mit abgerundeten Ecken (negativ = innen)."""
    qx, qy = abs(px - cx) - (half - radius), abs(py - cy) - (half - radius)
    return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - radius


def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    write_png(OUT / "white.png", 4, 4, lambda x, y: (255, 255, 255, 255))

    size, radius = 520, 520 * 20 / 372
    write_png(OUT / "mask_round.png", size, size,
              lambda x, y: (255, 255, 255, round(255 * clamp(0.5 - rounded_sd(x + .5, y + .5, size / 2, size / 2, size / 2, radius)))))

    box, sigma = 520, 55 / 2  # CSS-Blur 55 px entspricht sigma ~ 27
    total = 640
    write_png(OUT / "shadow.png", total, total,
              lambda x, y: (0, 0, 0, round(255 * 0.65 * 0.5 * (1 - math.erf(
                  rounded_sd(x + .5, y + .5, total / 2, total / 2, box / 2, radius) / (sigma * math.sqrt(2)))))))

    def grad(x, _y):
        t = x / 255
        a = 0.55 + (0.2 - 0.55) * (t / 0.45) if t <= 0.45 else 0.2 + (0.6 - 0.2) * ((t - 0.45) / 0.55)
        return (0, 0, 0, round(255 * a))
    write_png(OUT / "gradient_h.png", 256, 1, grad)

    w, h = 192, 108
    cx, cy = w * 0.5, h * 0.35
    far = max(math.hypot(cx - px, cy - py) for px in (0, w) for py in (0, h))
    c1, c2 = (0x33, 0x34, 0x3F), (0x0B, 0x0B, 0x0F)

    def radial(x, y):
        t = clamp(math.hypot(x + .5 - cx, y + .5 - cy) / far)
        return tuple(round(a + (b - a) * t) for a, b in zip(c1, c2)) + (255,)
    write_png(OUT / "bg_default.png", w, h, radial)
    print("Grafiken ->", OUT)


if __name__ == "__main__":
    main()
