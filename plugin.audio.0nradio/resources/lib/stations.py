"""Senderliste laden, sortieren und taeglich aktualisieren. Ohne Kodi-Module (testbar)."""
import json
import os
import time

from . import source

DECADES = ["0n-50s", "0n-60s", "0n-70s", "0n-80s", "0n-90s", "0n-2000s", "0n-2010s"]
MAIN = "0n-radio"
REFRESH_SECONDS = 24 * 3600
REQUIRED = ("slug", "name", "stream", "logo")


def sort_key(station):
    """Erst Hauptkanal, dann Jahrzehnte (50s -> 2010s), dann alphabetisch."""
    slug = station["slug"]
    if slug == MAIN:
        return (0, 0, "")
    if slug in DECADES:
        return (1, DECADES.index(slug), "")
    return (2, 0, station["name"].casefold())


def sort_stations(stations):
    return sorted(stations, key=sort_key)


def valid(station):
    return isinstance(station, dict) and all(station.get(k) for k in REQUIRED)


def read_json(path):
    """Liest eine Senderdatei; None, wenn sie fehlt oder unbrauchbar ist."""
    try:
        with open(path, encoding="utf-8-sig") as fh:
            data = json.load(fh)
        items = data.get("stations") if isinstance(data, dict) else None
        if isinstance(items, list) and items and all(valid(s) for s in items):
            return items
    except (OSError, ValueError):
        pass
    return None


def write_json(path, stations):
    """Schreibt atomar (erst Temp-Datei, dann umbenennen)."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump({"updated": int(time.time()), "stations": stations}, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def merge(old, new):
    """Neue Daten haben Vorrang. Fehlt ein alter Kanal in den neuen, bleibt er erhalten.
    Das bereits geprueft gewaehlte Logo und die Ersatz-URL der alten Fassung bleiben, wenn
    die neue Fassung keine bessere liefert."""
    by_slug = {s["slug"]: s for s in old}
    out = {}
    for s in new:
        prev = by_slug.get(s["slug"], {})
        merged = dict(s)
        if prev.get("logo") and "/logos/" in prev["logo"]:  # 600x600-Logo aus dem Build behalten
            merged["logo"] = prev["logo"]
        if not merged.get("fallback") and prev.get("fallback"):
            merged["fallback"] = prev["fallback"]
        out[s["slug"]] = merged
    for slug, s in by_slug.items():
        out.setdefault(slug, s)
    return list(out.values())


def load(bundled_path, cache_path=None, refresh=True, collector=None, now=time.time):
    """Liefert die sortierte Senderliste.

    Reihenfolge: Cache (wenn gueltig) -> mitgelieferte Datei. Ist der Cache aelter als 24 h,
    wird einmal versucht, ihn zu erneuern; bei jedem Fehler bleibt es bei der alten Liste.
    """
    collector = collector or source.collect  # erst hier aufloesen (austauschbar fuer Tests)
    bundled = read_json(bundled_path) or []
    current = (read_json(cache_path) if cache_path else None) or bundled
    if refresh and cache_path:
        try:
            age = now() - os.path.getmtime(cache_path)
        except OSError:
            age = REFRESH_SECONDS + 1
        if age > REFRESH_SECONDS:
            try:
                fresh = collector()
                if fresh and all(valid(s) for s in fresh):
                    current = merge(current, fresh)
                    write_json(cache_path, current)
            except Exception:  # bewusst breit: Netzfehler duerfen das Addon nie stoppen
                try:  # Zeitstempel erneuern, damit nicht bei jedem Oeffnen erneut gewartet wird
                    if os.path.exists(cache_path):
                        os.utime(cache_path)
                    elif current:
                        write_json(cache_path, current)
                except OSError:
                    pass
    return sort_stations(current)


def find(stations, slug):
    return next((s for s in stations if s["slug"] == slug), None)
