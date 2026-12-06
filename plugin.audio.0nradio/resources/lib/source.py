"""Sender von 0nradio.com einsammeln. Reine Standardbibliothek, ohne Kodi-Module.

Wird vom Addon (taegliche Aktualisierung) und von tools/build_stations.py benutzt.
Es wird nichts geraten: Was nicht ermittelt werden kann, bleibt leer.
"""
import html
import json
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = "https://www.0nradio.com"
USER_AGENT = "Mozilla/5.0 (compatible; kodi-0nradio)"
TIMEOUT = 8

# Kachel auf der Startseite: data-stream='<json-url>' data-img='<bild>' ... alt='<name>'
TILE_RE = re.compile(r"data-stream='([^']+)'\s+data-img='([^']+)'.*?alt='([^']*)'", re.S)

# Genre-Beschriftung je Kanal (aus dem Kanalnamen abgeleitet, keine Vermutung).
# Fehlt ein Kanal, bleibt das Genre leer.
GENRES = {
    "0n-radio": "Hauptprogramm",
    "0n-50s": "50er Jahre", "0n-60s": "60er Jahre", "0n-70s": "70er Jahre", "0n-80s": "80er Jahre",
    "0n-90s": "90er Jahre", "0n-2000s": "2000er Jahre", "0n-2010s": "2010er Jahre",
    "0n-hits": "Hits", "0n-greatesthits": "Greatest Hits", "0n-charts": "Charts", "0n-top40": "Top 40",
    "0n-hot": "Aktuelle Hits", "0n-pop": "Pop", "0n-oldies": "Oldies", "0n-evergreens": "Evergreens",
    "0n-gold": "Gold", "0n-jukebox": "Jukebox", "0n-rock": "Rock", "0n-black": "Black Music",
    "0n-dance": "Dance", "0n-schlager": "Schlager", "0n-jazz": "Jazz", "0n-chillout": "Chillout",
    "0n-relax": "Relax", "0n-lounge": "Lounge", "0n-softpop": "Soft Pop", "0n-love": "Love Songs",
    "0n-volksmusik": "Volksmusik", "0n-country": "Country", "0n-schlagerkult": "Schlager",
    "0n-schlagergold": "Schlager", "0n-party": "Party", "0n-deutschpop": "Deutsch Pop",
    "0n-deutschrap": "Deutsch Rap", "0n-disco": "Disco", "0n-techno": "Techno", "0n-house": "House",
    "0n-electro": "Electro", "0n-gothic": "Gothic", "0n-newwave": "New Wave", "0n-indie": "Indie",
    "0n-classicrock": "Classic Rock", "0n-heavymetal": "Heavy Metal", "0n-deutschrock": "Deutsch Rock",
    "0n-softrock": "Soft Rock", "0n-smoothjazz": "Smooth Jazz", "0n-blues": "Blues",
    "0n-klassik": "Klassik", "0n-movies": "Filmmusik", "0n-reggae": "Reggae", "0n-latin": "Latin",
    "0n-kpop": "K-Pop", "0n-christmas": "Weihnachten", "0n-weihnachten": "Weihnachten",
}

# Kanaele, die nicht auf der Webseite stehen, deren Stream aber existiert (per Header geprueft:
# 0n-edm liefert den Stream von "0 N - Dance"). Keine Now-Playing-JSON -> Titel nur per ICY.
EXTRA_STATIONS = [
    {
        "slug": "0n-edm",
        "name": "0N EDM",
        "genre": "EDM (Stream wie 0N Dance)",
        "stream": "https://0n-edm.radionetz.de/0n-edm.mp3",
        "fallback": "https://0n-edm.radionetz.de/0n-edm.aac",
        "logo": BASE + "/logos/0n-dance_600x600.jpg",
        "api": "",
    },
]


def fetch(url, timeout=TIMEOUT):
    """Holt eine URL, liefert Bytes. Wirft bei Fehlern."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def decode(raw):
    """Einige JSON-Dateien sind Latin-1 statt UTF-8: erst UTF-8, sonst Latin-1."""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def clean_name(alt):
    """'- 0 N - 90s' -> '0N 90s'; andere Namen (BurnFM) bleiben unveraendert."""
    name = html.unescape(alt).strip()
    m = re.match(r"^\W*0\s*N\s*-\s*(.+)$", name)
    return f"0N {m.group(1).strip()}" if m else name


def slug_from_api(api_url):
    return api_url.rstrip("/").rsplit("/", 1)[-1].removesuffix(".json")


def parse_homepage(page):
    """Liefert [(api_url, bild_pfad, name)] aus dem HTML der Startseite."""
    return [(api, img, clean_name(alt)) for api, img, alt in TILE_RE.findall(page)]


def derive_fallback(stream):
    """Ersatz-URL im Muster ohne '_web' (z. B. 0n-90s.mp3). Nicht geprueft: verify() testet sie."""
    return stream.replace("_web.mp3", ".mp3") if "_web.mp3" in stream else ""


def make_station(tile, info):
    api, img, name = tile
    slug = slug_from_api(api)
    stream = info.get("mp3SSL") or info.get("mp3") or ""
    return {
        "slug": slug,
        "name": name,
        "genre": GENRES.get(slug, ""),
        "stream": stream,
        "fallback": derive_fallback(stream),
        "logo": img if img.startswith("http") else BASE + img,
        "api": api,
    }


def fetch_current(api_url, timeout=5):
    """Aktueller Titel laut Now-Playing-JSON: {'artist', 'title', 'duration'} (leere Texte, wenn unbekannt)."""
    data = json.loads(decode(fetch(api_url, timeout)))
    cur = (data.get("items") or {}).get("current") or {}
    return {k: (cur.get(k) or "").strip() for k in ("artist", "title", "duration")}


def fetch_now_playing(api_url, timeout=5):
    """Wie fetch_current, nur als Paar (Interpret, Titel)."""
    cur = fetch_current(api_url, timeout)
    return cur["artist"], cur["title"]


def _fetch_info(tile):
    try:
        return tile, json.loads(decode(fetch(tile[0])))
    except Exception:  # Netz/JSON: Kanal wird uebersprungen, der Aufrufer behaelt dann die alte Fassung
        return tile, None


def collect(workers=8):
    """Holt alle Kanaele von der Webseite (parallel). Kanaele ohne Antwort fehlen im Ergebnis."""
    tiles = parse_homepage(decode(fetch(BASE + "/")))
    if not tiles:
        raise ValueError("keine Kanaele auf der Startseite gefunden")
    with ThreadPoolExecutor(workers) as ex:
        results = list(ex.map(_fetch_info, tiles))
    stations = [make_station(t, i) for t, i in results if i and (i.get("mp3SSL") or i.get("mp3"))]
    return stations + [dict(s) for s in EXTRA_STATIONS]
