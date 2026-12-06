#!/usr/bin/env python3
"""Erzeugt plugin.audio.0nradio/resources/data/stations.json aus den Live-Daten von 0nradio.com.

- Logo: 600x600-Logo (/logos/<slug>_600x600.jpg), wenn es existiert; sonst das Bild aus der Seite.
- Prueft jede Stream-URL und Ersatz-URL (HTTP 200, Audio-Typ). Eine nicht erreichbare Ersatz-URL
  wird geleert (nicht geraten). Eine nicht erreichbare Haupt-URL bricht den Lauf ab.
"""
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "plugin.audio.0nradio"))

from resources.lib import source, stations  # noqa: E402

OUT = ROOT / "plugin.audio.0nradio" / "resources" / "data" / "stations.json"


def probe(url, want_prefix):
    """True, wenn die URL mit 200 und passendem Content-Type antwortet (Kopf genuegt, Stream wird nicht gelesen)."""
    req = urllib.request.Request(url, headers={"User-Agent": source.USER_AGENT})
    for _ in range(2):  # ein zweiter Versuch gegen kurze Aussetzer
        try:
            with urllib.request.urlopen(req, timeout=source.TIMEOUT) as resp:
                return resp.status == 200 and resp.headers.get("Content-Type", "").startswith(want_prefix)
        except Exception:
            continue
    return False


def icy_logo(stream):
    """Logo-Adresse, die der Stream selbst im Header 'icy-logo' angibt (leer, wenn keine)."""
    req = urllib.request.Request(stream, headers={"User-Agent": source.USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=source.TIMEOUT) as resp:
            return resp.headers.get("icy-logo", "") or ""
    except Exception:
        return ""


def logo_candidates(station):
    """Moegliche 600x600-Logos, jeweils nur mit Pruefung zu benutzen (nichts wird geraten)."""
    slug = station["slug"]
    name_slug = "-".join(station["name"].lower().replace("0n ", "0n-", 1).split())  # "0N Heavy Metal" -> 0n-heavy-metal
    yield f"{source.BASE}/logos/{slug}_600x600.jpg"
    yield icy_logo(station["stream"])
    yield f"{source.BASE}/logos/{name_slug}_600x600.jpg"


def improve(station):
    if "/logos/" not in station["logo"]:  # nur wenn noch das kleine Seitenbild gesetzt ist
        for url in logo_candidates(station):
            if url and probe(url, "image/"):
                station["logo"] = url
                break
    station["stream_ok"] = probe(station["stream"], "audio/")
    if station.get("fallback"):
        ok = probe(station["fallback"], "audio/")
        if not ok:
            station["fallback"] = ""
    return station


def main():
    found = source.collect()
    with ThreadPoolExecutor(8) as ex:
        found = list(ex.map(improve, found))
    bad = [s["slug"] for s in found if not s.pop("stream_ok")]
    if bad:
        print("ABBRUCH: Stream nicht erreichbar:", ", ".join(bad))
        return 1
    ordered = stations.sort_stations(found)
    stations.write_json(str(OUT), ordered)
    big = sum("/logos/" in s["logo"] for s in ordered)
    print(f"{len(ordered)} Sender -> {OUT.relative_to(ROOT)}")
    print(f"  Logo 600x600: {big}, Logo aus Seite: {len(ordered) - big}")
    print(f"  ohne Ersatz-URL: {[s['slug'] for s in ordered if not s['fallback']]}")
    print(f"  ohne Genre: {[s['slug'] for s in ordered if not s['genre']]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
