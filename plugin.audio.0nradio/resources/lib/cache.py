"""Cache fuer Titelsuchen: ein Eintrag je 'Interpret|Titel', hoechstens LIMIT Eintraege, aelteste zuerst weg.

Liegt als JSON im Kodi-Datenordner des Addons (Kodi ist die Datenbank). Erfolglose Suchen werden
ebenfalls gemerkt, aber nach NEGATIVE_TTL Sekunden erneut versucht.
"""
import json
import os
import re
import threading
import time

from . import matching

LIMIT = 2000
NEGATIVE_TTL = 6 * 3600


def make_key(artist, title):
    return " ".join(matching.tokens(artist)) + "|" + " ".join(matching.tokens(matching.base(title)))


class TrackCache:
    def __init__(self, path, limit=LIMIT, clock=time.time):
        self.path, self.limit, self.clock = path, limit, clock
        self._lock = threading.Lock()
        self.data = self._load()

    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                return {k: v for k, v in data.items() if isinstance(v, dict) and "ts" in v}
        except (OSError, ValueError):
            pass
        return {}

    def get(self, artist, title):
        """Gespeicherter Eintrag oder None (auch None, wenn ein Misserfolg abgelaufen ist)."""
        with self._lock:
            entry = self.data.get(make_key(artist, title))
        if entry and self.clock() - entry["ts"] > NEGATIVE_TTL:
            if not entry.get("found"):
                return None
            # Gefunden, aber nur Jahr (oder kein Datum): spaeter erneut nach dem vollstaendigen Datum suchen
            if not re.match(r"^\d{4}-\d{2}-\d{2}", str(entry.get("date") or "")):
                return None
        return entry

    def put(self, artist, title, found):
        """found = Ergebnis von lookup.find() oder None (nichts gefunden)."""
        entry = dict(found or {}, found=bool(found), ts=int(self.clock()))
        with self._lock:
            key = make_key(artist, title)
            self.data.pop(key, None)       # neu einsortieren = juengster Eintrag
            self.data[key] = entry
            while len(self.data) > self.limit:  # aelteste (zuerst eingefuegte) loeschen
                self.data.pop(next(iter(self.data)))
        self.save()
        return entry

    def save(self):
        """Atomar schreiben; Fehler (voller Speicher, Rechte) duerfen die Anzeige nie stoeren."""
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with self._lock, open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self.data, fh, ensure_ascii=False)
            os.replace(tmp, self.path)
        except OSError:
            pass
