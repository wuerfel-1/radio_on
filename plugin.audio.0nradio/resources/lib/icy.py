"""ICY-Metadaten eines Icecast/Shoutcast-Streams lesen (StreamTitle='Interpret - Titel')."""
import re
import urllib.request

from . import source

STREAM_TITLE_RE = re.compile(rb"StreamTitle='(.*?)'\s*;", re.S)
USER_AGENT = "kodi-0nradio/0.4"


def parse_block(block):
    """Aus einem Metadaten-Block den StreamTitle holen (UTF-8, sonst Latin-1); '' wenn keiner da ist."""
    m = STREAM_TITLE_RE.search(block or b"")
    if not m:
        return ""
    return source.decode(m.group(1)).strip()


def split_artist_title(text):
    """'Interpret - Titel' -> (Interpret, Titel); ohne ' - ' -> ('', text)."""
    text = (text or "").strip()
    for sep in (" - ", " – ", " — "):
        if sep in text:
            artist, title = text.split(sep, 1)
            return artist.strip(), title.strip()
    return "", text


def _read_exact(resp, n):
    buf = b""
    while len(buf) < n:
        chunk = resp.read(n - len(buf))
        if not chunk:
            raise EOFError("Stream zu Ende")
        buf += chunk
    return buf


def read_stream_title(url, timeout=6, max_blocks=2):
    """Verbindet kurz mit dem Stream und liefert den aktuellen StreamTitle ('' wenn keiner vorhanden/erreichbar)."""
    req = urllib.request.Request(url, headers={"Icy-MetaData": "1", "User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            metaint = int(resp.headers.get("icy-metaint") or 0)
            if metaint <= 0:
                return ""
            for _ in range(max_blocks):
                _read_exact(resp, metaint)
                length = _read_exact(resp, 1)[0] * 16
                if length:
                    return parse_block(_read_exact(resp, length))
    except Exception:
        return ""
    return ""
