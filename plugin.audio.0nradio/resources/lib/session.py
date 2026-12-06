"""Logik des Vollbild-Fensters ohne Kodi-Module: Geometrie, Eck-Wechsel, Senderwahl.

Layout (1920x1080, Overscan-sicher): eine geschuetzte Mittelzone fuer Cover + Texte und vier
Eck-Zonen fuer das Senderlogo mit mindestens MARGIN px Abstand zum Rand. Die Zonen ueberlappen nie.
"""
import random
import time

from . import config

SCREEN_W, SCREEN_H = 1920, 1080
MARGIN = 60                      # Mindestabstand der Logos zum Bildrand
LOGO_SIZE = 200
CENTER = (360, 40, 1200, 1000)   # x, y, Breite, Hoehe der geschuetzten Mittelzone

CORNERS = {
    "tl": (MARGIN, MARGIN),
    "tr": (SCREEN_W - MARGIN - LOGO_SIZE, MARGIN),
    "bl": (MARGIN, SCREEN_H - MARGIN - LOGO_SIZE),
    "br": (SCREEN_W - MARGIN - LOGO_SIZE, SCREEN_H - MARGIN - LOGO_SIZE),
}

MOVE_BASE = 120    # Sekunden zwischen zwei Wechseln
MOVE_JITTER = 20   # +/- Sekunden (also 100..140 s)


def corner_rect(name):
    x, y = CORNERS[name]
    return (x, y, LOGO_SIZE, LOGO_SIZE)


def overlaps(a, b):
    """Ueberlappen sich zwei Rechtecke (x, y, w, h)?"""
    return not (a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1])


def next_corner(current, rng=random):
    """Zufaellige andere Ecke, nie dieselbe wie zuvor."""
    return rng.choice([c for c in CORNERS if c != current])


def next_interval(rng=random, base=MOVE_BASE, jitter=MOVE_JITTER):
    return rng.uniform(base - jitter, base + jitter)


class CornerScheduler:
    """Plant den Wechsel des Logos: due() sagt, ob es Zeit ist, advance() liefert die neue Ecke."""

    def __init__(self, rng=random, base=MOVE_BASE, jitter=MOVE_JITTER, clock=time.monotonic, start=None):
        self.rng, self.base, self.jitter, self.clock = rng, base, jitter, clock
        self.corner = start or rng.choice(list(CORNERS))
        self.due_at = clock() + next_interval(rng, base, jitter)

    def due(self):
        return self.clock() >= self.due_at

    def advance(self):
        self.corner = next_corner(self.corner, self.rng)
        self.due_at = self.clock() + next_interval(self.rng, self.base, self.jitter)
        return self.corner

    @property
    def position(self):
        return CORNERS[self.corner]


class StationNav:
    """Vorheriger/naechster Sender in der sortierten Liste (mit Umlauf)."""

    def __init__(self, stations, slug=None):
        self.stations = list(stations)
        self.index = 0
        if slug:
            self.select(slug)

    def select(self, slug):
        for i, s in enumerate(self.stations):
            if s["slug"] == slug:
                self.index = i
                return True
        return False

    @property
    def current(self):
        return self.stations[self.index]

    def step(self, delta):
        self.index = (self.index + delta) % len(self.stations)
        return self.current


def station_for_url(stations, url):
    """Sender zu einer gerade laufenden Stream-URL (Haupt- oder Ersatz-URL), sonst None."""
    base = (url or "").split("?")[0]
    for s in stations:
        if base in (s.get("stream"), s.get("fallback"), config.stream_url(s, "aac")):
            return s
    return None
