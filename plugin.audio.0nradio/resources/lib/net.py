"""Netzzugriffe fuer die Titelsuche: kurze Timeouts, nie Ausnahmen nach aussen (ausser fuer Aufrufer, die sie fangen)."""
import json
import time
import urllib.request

from . import source

TIMEOUT = 5
# Allgemeiner Client-Name ohne persoenliche Angaben
USER_AGENT = "kodi-0nradio/0.4"

_mb_lock_time = [0.0]


def get_json(url, timeout=TIMEOUT, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(source.decode(resp.read()))


def image_ok(url, timeout=TIMEOUT):
    """True, wenn die Adresse wirklich ein Bild liefert (HTTP 200, Content-Type image/*)."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp.read(1)
            return resp.status == 200 and resp.headers.get("Content-Type", "").startswith("image/")
    except Exception:
        return False


def musicbrainz_wait(clock=time.monotonic, sleep=time.sleep):
    """MusicBrainz erlaubt hoechstens 1 Anfrage pro Sekunde."""
    wait = 1.05 - (clock() - _mb_lock_time[0])
    if wait > 0:
        sleep(wait)
    _mb_lock_time[0] = clock()
