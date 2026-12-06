"""Normalisierung und Treffer-Pruefung fuer Interpret + Titel (ohne Kodi, nur Standardbibliothek).

Portiert aus der Medien-Karte (cvBase/cvTok/cvDice/cvBest) und um difflib.SequenceMatcher ergaenzt.
Ein Treffer gilt nur, wenn Interpret UND Titel mindestens MIN_SCORE erreichen. Nichts wird geraten.
"""
import re
import unicodedata
from difflib import SequenceMatcher

MIN_SCORE = 0.85
GROUP_BAND = 0.06     # Treffer innerhalb dieses Abstands zum besten gelten als dasselbe Lied
STOPWORDS = {"und", "and", "feat", "ft", "featuring", "vs", "x", "with", "mit"}
VERSION_RE = re.compile(r"\b(remix|live|extended|radio|edit|acoustic|akustik|instrumental|karaoke)\b")
BRACKETS_RE = re.compile(r"\([^)]*\)|\[[^\]]*\]")


def base(s):
    """Titel ohne Klammerzusaetze ('(Radio Edit)', '[Remastered]'); bleibt der Rest leer, der Originaltext."""
    s = str(s or "")
    stripped = re.sub(r"\s+", " ", BRACKETS_RE.sub(" ", s)).strip()
    return stripped or s.strip()


def tokens(s):
    """Kleingeschriebene Woerter ohne Akzente/Satzzeichen; 'feat.', 'und', '&' u. a. entfallen."""
    s = unicodedata.normalize("NFKD", str(s or ""))
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).lower().replace("ß", "ss")
    s = re.sub(r"[\W_]+", " ", s)  # \W ist unicode-faehig: auch kyrillisch, koreanisch usw. bleiben erhalten
    return [t for t in s.split() if t not in STOPWORDS]


def versions(s):
    """Versions-Merkmale im Originaltext (z. B. 'live', 'remix'), sortiert; fuer den Abzug bei Abweichung."""
    return "|".join(sorted(VERSION_RE.findall(str(s or "").lower())))


def _uniq(t):
    return set(t)


def dice(a, b):
    a, b = _uniq(a), _uniq(b)
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


def contain(a, b):
    """Anteil des kleineren Wortsatzes, der im anderen enthalten ist (Mehrfach-Interpreten)."""
    a, b = _uniq(a), _uniq(b)
    return len(a & b) / min(len(a), len(b)) if a and b else 0.0


def ratio(a, b):
    return SequenceMatcher(None, " ".join(a), " ".join(b)).ratio() if a and b else 0.0


def date_key(date):
    """Sortierschluessel: 'YYYY' < 'YYYY-MM' < 'YYYY-MM-DD'; leere Daten ans Ende."""
    if not date:
        return "9999-99-99"
    parts = str(date)[:10].split("-")
    return "-".join(parts + ["00"] * (3 - len(parts)))


class Wanted:
    """Gesuchtes Lied, einmal vorberechnet."""

    def __init__(self, artist, title, duration=0):
        self.artist, self.title, self.duration = artist or "", title or "", int(duration or 0)
        self.atok, self.ttok = tokens(artist), tokens(base(title))
        self.versions = versions(title)

    def queries(self):
        """Suchanfragen: erst mit Interpret, dann nur der Titel (falls der Interpret abweichend geschrieben ist)."""
        flat = re.sub(r"\s+", " ", re.sub(r"\s+[-–—|]\s+", " ", base(self.title))).strip()
        out = []
        for q in (f"{self.artist} {flat}", flat):
            q = re.sub(r"\s+", " ", q).strip()
            if q and q not in out:
                out.append(q)
        return out


def score(w, c, use_duration=True):
    """0 = kein Treffer, sonst 0.85..1.1 (Laenge passt: +0.1, andere Version: -0.05)."""
    ca, ct = tokens(c.get("artist")), tokens(base(c.get("title")))
    if not ca or not ct or not w.atok or not w.ttok:
        return 0.0
    a = max(contain(w.atok, ca), ratio(w.atok, ca))
    t = max(dice(w.ttok, ct), ratio(w.ttok, ct))
    if a < MIN_SCORE or t < MIN_SCORE:
        return 0.0
    s = 0.75 * t + 0.25 * a
    cd = int(c.get("dur") or 0)
    if use_duration and w.duration and cd and abs(cd - w.duration) <= max(15, w.duration * 0.08):
        s += 0.1
    if versions(c.get("title")) != w.versions:
        s -= 0.05
    return s


def choose(cands, w):
    """Waehlt aus Kandidaten das Lied. Rueckgabe: (beste_punktzahl, Gruppe) oder (0, []).

    Gruppe = alle Kandidaten desselben Liedes (gleiche Version), das fruehest veroeffentlichte zuerst:
    So gewinnt bei Compilations/Best-of das Original-Album. Die Laufzeit zaehlt hier bewusst nicht:
    Das Original hat oft eine andere Laenge als die gespielte Radiofassung, soll aber trotzdem das Datum liefern.
    """
    scored = [(score(w, c, use_duration=False), c) for c in cands or []]
    scored = [(s, c) for s, c in scored if s > 0]
    if not scored:
        return 0.0, []
    best, best_c = max(scored, key=lambda sc: sc[0])
    ver = versions(best_c.get("title"))
    group = [dict(c, score=round(s, 3)) for s, c in scored if s >= best - GROUP_BAND and versions(c.get("title")) == ver]
    group.sort(key=lambda c: date_key(c.get("date")))
    return round(best, 3), group
