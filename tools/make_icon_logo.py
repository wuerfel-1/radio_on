#!/usr/bin/env python3
"""ENTWURF: Icon aus einem bereitgestellten Logo-Bild (obere Bildhaelfte, ohne Beschriftung) plus gezeichnetem Radio darueber.

Das Logo gehoert dem Senderbetreiber. Die Ausgabe landet in draft/ (von git ignoriert) und wird erst nach Erlaubnis des
Betreibers als Addon-Icon uebernommen:

  python tools/make_icon_logo.py draft/logo_source.png            # schreibt draft/icon_logo.png
  python tools/make_icon_logo.py draft/logo_source.png --install  # kopiert nach resources/icon.png (und repository.radio_on/icon.png)
"""
import shutil
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_icon import SS, WHITE, disc, rrect, capsule  # noqa: E402
from make_media import write_png  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def read_png(path):
    """Minimaler PNG-Leser: 8 Bit, RGB oder RGBA, ohne Interlace. Rueckgabe (breite, hoehe, Zeilen als Listen von (r,g,b))."""
    data = Path(path).read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "kein PNG"
    pos, idat, w = 8, b"", None
    while pos < len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        if kind == b"IHDR":
            w, h, depth, ctype, _, _, inter = struct.unpack(">IIBBBBB", body)
            assert depth == 8 and ctype in (2, 6) and inter == 0, "nur 8-Bit RGB/RGBA ohne Interlace"
        elif kind == b"IDAT":
            idat += body
        pos += 12 + n
    bpp = 3 if ctype == 2 else 4
    raw, stride, rows, prev = zlib.decompress(idat), w * bpp, [], bytearray(w * bpp)
    for y in range(h):
        f, line = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if f == 1:
                line[i] = (line[i] + a) & 255
            elif f == 2:
                line[i] = (line[i] + b) & 255
            elif f == 3:
                line[i] = (line[i] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append([(line[x * bpp], line[x * bpp + 1], line[x * bpp + 2]) for x in range(w)])
        prev = line
    return w, h, rows


def logo_box(rows, bg, limit):
    """Rechteck um alle Pixel, die vom Hintergrund abweichen, nur oberhalb der Zeile `limit` (Beschriftung faellt weg)."""
    xs, ys = [], []
    for y in range(limit):
        for x, p in enumerate(rows[y]):
            if sum(abs(p[i] - bg[i]) for i in range(3)) > 60:
                xs.append(x)
                ys.append(y)
    return min(xs), min(ys), max(xs), max(ys)


def sample(rows, fx, fy):
    """Bilinear gemischter Farbwert an Bruchstelle (fx, fy)."""
    h, w = len(rows), len(rows[0])
    fx, fy = max(0, min(w - 1.001, fx)), max(0, min(h - 1.001, fy))
    x0, y0 = int(fx), int(fy)
    tx, ty = fx - x0, fy - y0
    out = []
    for i in range(3):
        top = rows[y0][x0][i] * (1 - tx) + rows[y0][x0 + 1][i] * tx
        bot = rows[y0 + 1][x0][i] * (1 - tx) + rows[y0 + 1][x0 + 1][i] * tx
        out.append(top * (1 - ty) + bot * ty)
    return tuple(out)


def build(src, out):
    w, h, rows = read_png(src)
    bg = rows[2][2]                                    # Hintergrundfarbe des Logos (Ecke)
    x0, y0, x1, y1 = logo_box(rows, bg, int(h * 0.6))  # nur obere ~60 %: ohne Schriftzug darunter
    scale = 380 / (x1 - x0 + 1)
    lw, lh = 380, (y1 - y0 + 1) * scale
    lx, ly = (512 - lw) / 2, 292                        # Logo unten, Radio darueber

    def scene(u, v):
        col = bg
        if lx <= u < lx + lw and ly <= v < ly + lh:
            col = sample(rows, x0 + (u - lx) / scale, y0 + (v - ly) / scale)
        # Radio darueber (weiss, Ausschnitte in Hintergrundfarbe)
        if rrect(u, v, 156, 70, 356, 244, 24) or capsule(u, v, 300, 70, 344, 22, 6) or disc(u, v, 346, 20, 11):
            col = WHITE
            if disc(u, v, 212, 157, 34):
                col = bg
                if disc(u, v, 212, 157, 22):
                    col = WHITE
                if disc(u, v, 212, 157, 9):
                    col = bg
            if disc(u, v, 312, 128, 18) or rrect(u, v, 284, 170, 336, 178, 4) or rrect(u, v, 284, 190, 336, 198, 4):
                col = bg
        return col

    def pixel(px, py):
        acc = [0.0, 0.0, 0.0]
        for sy in range(SS):
            for sx in range(SS):
                c = scene(px + (sx + 0.5) / SS, py + (sy + 0.5) / SS)
                for i in range(3):
                    acc[i] += c[i]
        return (int(acc[0] / SS ** 2), int(acc[1] / SS ** 2), int(acc[2] / SS ** 2), 255)

    write_png(out, 512, 512, pixel)
    return out


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    src = Path(args[0]) if args else ROOT / "draft" / "logo_source.png"
    out = build(src, ROOT / "draft" / "icon_logo.png")
    print("Entwurf:", out)
    if "--install" in sys.argv:
        shutil.copy(out, ROOT / "plugin.audio.0nradio" / "resources" / "icon.png")
        shutil.copy(out, ROOT / "repository.radio_on" / "icon.png")
        print("als Icon installiert (nur mit Erlaubnis des Betreibers veroeffentlichen!)")
