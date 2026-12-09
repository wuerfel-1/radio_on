"""Cover und Erscheinungsdatum zu Interpret + Titel finden (ohne Kodi).

Reihenfolge: iTunes Search -> MusicBrainz + Cover Art Archive -> Deezer. Jede Quelle liefert Kandidaten
({artist, title, album, date, dur, cover}); matching.choose() prueft sie. Das fruehest veroeffentlichte
Exemplar desselben Liedes liefert Datum und Cover (Original statt Best-of).
"""
import re
import urllib.parse

from . import matching, net

DEFAULT_SOURCES = ("itunes", "musicbrainz", "deezer")


# ----- Quellen: jede liefert eine Liste von Kandidaten -----
def itunes(query):
    url = ("https://itunes.apple.com/search?term=" + urllib.parse.quote(query) + "&entity=song&country=DE&limit=10")
    out = []
    for it in (net.get_json(url).get("results") or []):
        art = (it.get("artworkUrl100") or "").replace("100x100bb", "600x600bb")
        out.append({
            "artist": it.get("artistName", ""), "title": it.get("trackName", ""), "album": it.get("collectionName", ""),
            "date": (it.get("releaseDate") or "")[:10], "cover": art,
            "dur": round((it.get("trackTimeMillis") or 0) / 1000),
        })
    return out


def musicbrainz(query):
    net.musicbrainz_wait()
    url = "https://musicbrainz.org/ws/2/recording?query=" + urllib.parse.quote(query) + "&fmt=json&limit=10"
    out = []
    for rec in (net.get_json(url).get("recordings") or []):
        credit = " ".join((c.get("name") or (c.get("artist") or {}).get("name") or "") for c in rec.get("artist-credit", []) if isinstance(c, dict))
        releases = [r for r in rec.get("releases", []) if r.get("id")]
        dated = sorted((r for r in releases if r.get("date")), key=lambda r: matching.date_key(r["date"]))
        first = rec.get("first-release-date") or (dated[0]["date"] if dated else "")
        if first and not is_full_date(first):
            # first-release-date oft nur 'YYYY': genaues Datum einer Veroeffentlichung aus demselben Jahr nehmen
            first = next((r["date"] for r in dated if _upgrades(first, r["date"])), first)
        rel = (dated or releases or [{}])[0]
        out.append({
            "artist": credit, "title": rec.get("title", ""), "album": rel.get("title", ""), "date": first,
            "dur": round((rec.get("length") or 0) / 1000),
            "cover": f"https://coverartarchive.org/release/{rel['id']}/front-500" if rel.get("id") else "",
        })
    return out


def deezer(query):
    url = "https://api.deezer.com/search?limit=10&q=" + urllib.parse.quote(query)
    out = []
    for r in (net.get_json(url).get("data") or []):
        alb = r.get("album") or {}
        out.append({
            "artist": (r.get("artist") or {}).get("name", ""), "title": r.get("title", ""), "album": alb.get("title", ""),
            "date": "", "dur": int(r.get("duration") or 0), "album_id": alb.get("id"),
            "cover": alb.get("cover_big") or alb.get("cover_medium") or "",
        })
    return out


SOURCES = {"itunes": itunes, "musicbrainz": musicbrainz, "deezer": deezer}


def fill_deezer_dates(group, limit=4):
    """Deezer liefert das Datum erst beim Album: fuer die ersten Kandidaten nachladen."""
    seen = 0
    for c in group:
        if c.get("album_id") and not c.get("date") and seen < limit:
            seen += 1
            try:
                c["date"] = (net.get_json(f"https://api.deezer.com/album/{c['album_id']}").get("release_date") or "")[:10]
            except Exception:
                pass
    group.sort(key=lambda c: matching.date_key(c.get("date")))


def find(artist, title, duration=0, enabled=DEFAULT_SOURCES):
    """Sucht Cover/Datum. Rueckgabe {cover, date, album, source, score} oder None, wenn nichts Sicheres gefunden wurde."""
    w = matching.Wanted(artist, title, duration)
    if not w.atok or not w.ttok:
        return None
    result = {"cover": "", "date": "", "album": "", "source": "", "score": 0}
    for name in DEFAULT_SOURCES:
        if name not in enabled:
            continue
        group = []
        for q in w.queries():
            try:
                _, group = matching.choose(SOURCES[name](q), w)
            except Exception:  # Netz/JSON-Fehler einer Quelle: naechste Quelle
                group = []
            if group:
                break
        if not group:
            continue
        if name == "deezer":
            fill_deezer_dates(group)
        hit = _pick(group)
        for key in ("cover", "date", "album"):
            if hit[key] and not result[key]:
                result[key] = hit[key]
                result["source"] = result["source"] or name
        # Nur das Jahr bekannt: ein vollstaendiges Datum aus demselben Jahr von einer spaeteren Quelle uebernehmen
        if _upgrades(result["date"], hit["date"]):
            result["date"] = hit["date"]
        result["score"] = max(result["score"], hit["score"])
        if result["cover"] and is_full_date(result["date"]):
            break
    return result if (result["cover"] or result["date"]) else None


def is_full_date(date):
    """True fuer 'YYYY-MM-DD', False fuer nur Jahr ('YYYY'), Jahr+Monat oder leer."""
    return bool(re.match(r"^\d{4}-\d{2}-\d{2}", str(date or "")))


def _upgrades(current, candidate):
    """Ersetzt candidate ein unvollstaendiges current? Nur bei gleichem Jahr (sonst waere es ein anderes Exemplar)."""
    return (bool(current) and not is_full_date(current) and is_full_date(candidate)
            and str(candidate)[:4] == str(current)[:4])


def _pick(group):
    """Aus der Gruppe: Datum des fruehesten Exemplars, Cover des fruehesten Exemplars mit funktionierendem Bild."""
    first = group[0]
    cover = ""
    for c in group:
        if c.get("cover") and net.image_ok(c["cover"]):
            cover = c["cover"]
            break
    dated = next((c["date"] for c in group if c.get("date")), "")
    if dated and not is_full_date(dated):
        # Fruehestes Exemplar kennt nur das Jahr: vollstaendiges Datum aus demselben Jahr bevorzugen
        dated = next((c["date"] for c in group if _upgrades(dated, c.get("date"))), dated)
    return {"cover": cover, "date": dated, "album": first.get("album", ""), "score": first["score"]}


# ----- Hilfen fuer die Anzeige -----
def small_cover(url):
    """Sehr kleine Fassung des Covers fuer den unscharfen Hintergrund (haelt die Daten klein)."""
    if not url:
        return ""
    if "mzstatic.com" in url:
        return re.sub(r"\d+x\d+bb", "60x60bb", url)
    if "dzcdn.net" in url or "deezer.com" in url:
        return re.sub(r"/\d+x\d+-", "/56x56-", url)
    if "coverartarchive.org" in url:
        return url.replace("front-500", "front-250")
    return url


def format_date(date, mode="full"):
    """'2003-09-12' -> '12.09.2003' (mode 'full') oder '2003' (mode 'year'); nur Jahr bekannt -> '2003'; unbekannt -> ''."""
    m = re.match(r"^(\d{4})(?:-(\d{2})-(\d{2}))?", str(date or ""))
    if not m:
        return ""
    year, month, day = m.groups()
    return f"{day}.{month}.{year}" if mode == "full" and day else year
