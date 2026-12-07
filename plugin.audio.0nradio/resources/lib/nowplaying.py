"""Titeldaten-Kette (ohne Kodi): Quelle bestimmen -> Jingle erkennen -> Cache -> Online-Suche.

Quellen fuer 'was laeuft gerade', die erste mit sicheren Daten gewinnt:
  1. Now-Playing-JSON des Senders (Interpret und Titel getrennt)
  2. ICY-Metadaten des Streams (Kodi-Tag, sonst eigener Leser)
Danach Cover + Erscheinungsdatum ueber lookup.find(); Ergebnisse stehen im Cache.
"""
import re
from collections import namedtuple

from . import icy, lookup, matching, source

Track = namedtuple("Track", "kind artist title date cover background source")
# kind: 'track' (Interpret + Titel), 'title' (nur Text, ohne Suche), 'station' (Jingle/Werbung/unbekannt)

FILLER_RE = re.compile(r"^(werbung|jingle|spot|nachrichten|news|verkehr|wetter|verkehrsmeldungen|sendung)$")
AD_RE = re.compile(r"(werbung|werbespot|werbeblock|werbepause|spot|adbreak|advert|advertisement|commercial|ads?)")
STATION_TRACK = Track("station", "", "", "", "", "", "")
AD_TRACK = Track("ad", "", "", "", "", "", "")   # Werbung: Fenster zeigt Senderlogo + "Werbung"
_AD = object()                                    # Marker aus _raw: die Quelle meldet Werbung


def squash(s):
    return "".join(matching.tokens(s))


def is_filler(artist, title, station):
    """Werbung, Jingle, Nachrichten oder nur der Sendername im Titelfeld: keine Suche, nur Senderlogo zeigen."""
    names = {squash(station.get("name", "")), squash(station.get("slug", "")), squash("0N Radio"), squash("0 N")}
    names.discard("")
    t, a, both = squash(title), squash(artist), squash(f"{artist} {title}")
    if not t and not a:
        return True
    if t in names or both in names or (a in names and a):  # Sendername als Titel oder als 'Interpret'
        return True
    return bool(FILLER_RE.match(" ".join(matching.tokens(title)))) or bool(FILLER_RE.match(" ".join(matching.tokens(artist))))


def is_ad(artist, title):
    """Meldet die Quelle Werbung (Titel oder Interpret ist ein Werbe-Stichwort, ohne weiteren Text)?"""
    for field in (title, artist):
        words = " ".join(matching.tokens(field))
        if words and AD_RE.fullmatch(words):
            return True
    return False


def duration_seconds(text):
    m = re.match(r"^(?:(\d+):)?(\d{1,2}):(\d{2})$", str(text or "").strip())
    if not m:
        return 0
    h, mi, s = (int(x or 0) for x in m.groups())
    return h * 3600 + mi * 60 + s


class NowPlaying:
    def __init__(self, cache, fetch_current=None, icy_providers=(), finder=None, sources=lookup.DEFAULT_SOURCES, log=None):
        self.cache = cache
        self.log = log                 # optional: log(text), schreibt Quellenwechsel ins Kodi-Log (zum Nachvollziehen von Werbung/Jingles)
        self._seen, self._last_kind = [], None
        self.fetch_current = fetch_current or source.fetch_current
        self.icy_providers = list(icy_providers)   # Aufrufbare: provider(station) -> (artist, title)
        self.finder = finder or lookup.find
        self.sources = sources

    # ----- Quelle 1 und 2 -----
    def _raw(self, station):
        """(Interpret, Titel, Dauer, Quelle) der ersten Quelle mit sicheren Daten, sonst None.
        Jingle/Werbung/Sendername gelten nicht als sichere Daten: dann fragt die naechste Quelle."""
        self._seen = []
        if station.get("api"):
            try:
                cur = self.fetch_current(station["api"])
                self._seen.append(("json", cur.get("artist", ""), cur.get("title", "")))
                if is_ad(cur.get("artist", ""), cur.get("title", "")):
                    return _AD
                if cur.get("title") and not is_filler(cur.get("artist", ""), cur["title"], station):
                    return cur.get("artist", ""), cur["title"], duration_seconds(cur.get("duration")), "json"
            except Exception:
                pass
        for provider in self.icy_providers:
            try:
                artist, title = provider(station)
                if not artist:  # Kodi/ICY liefern oft 'Interpret - Titel' in einem Feld
                    artist, title = icy.split_artist_title(title)
                self._seen.append(("icy", artist, title))
            except Exception:
                continue
            if is_ad(artist, title):
                return _AD
            if title and not is_filler(artist, title, station):
                return artist, title, 0, "icy"
        return None

    # ----- Gesamtablauf -----
    def current(self, station):
        raw = self._raw(station)
        kind = "station" if raw is None else "ad" if raw is _AD else "music"
        if self.log and kind != self._last_kind:   # nur bei Wechsel: Jingle/Werbung/Musik, mit den rohen Quellen
            self.log(f"Quelle {station.get('slug', '')}: {self._last_kind} -> {kind}; {self._seen}")
        self._last_kind = kind
        if raw is None:
            return STATION_TRACK
        if raw is _AD:
            return AD_TRACK
        artist, title, dur, src = raw
        if not artist:  # ICY ohne 'Interpret - Titel': nur anzeigen, nichts suchen
            return Track("title", "", title, "", "", "", src)
        entry = self.cache.get(artist, title)
        if entry is None:
            found = None
            try:
                found = self.finder(artist, title, dur, self.sources)
            except Exception:
                found = None
            entry = self.cache.put(artist, title, found)
        cover = entry.get("cover", "") if entry.get("found") else ""
        return Track("track", artist, title, entry.get("date", "") if entry.get("found") else "",
                     cover, lookup.small_cover(cover), src)


def own_icy_provider(station):
    """Eigener ICY-Leser (Fallback, wenn Kodi den Titel nicht liefert): (Interpret, Titel)."""
    return icy.split_artist_title(icy.read_stream_title(station["stream"]))
