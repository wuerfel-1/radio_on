"""Einstellungen des Addons (ohne Kodi-Importe): Werte lesen, begrenzen, Stream-URL nach Qualitaet."""
from collections import namedtuple

LOGO_JITTER = 20            # +/- Sekunden um das Logo-Intervall
LOGO_MIN, LOGO_MAX = 60, 600
POLL_MIN, POLL_MAX = 5, 60
DELAY_MIN, DELAY_MAX = 0, 60       # Anzeige-Verzoegerung (Sekunden): Stream-Puffer hinkt den Titeldaten hinterher
SOURCE_IDS = ("itunes", "musicbrainz", "deezer")
DATE_MODES = ("full", "year")      # Einstellung date_format: 0 = TT.MM.JJJJ, 1 = nur Jahr
MENU_VIEWS = ("tiles", "list")        # Einstellung menu_view: 0 = Kacheln, 1 = Liste (Kodi-Ansicht)
QUALITIES = ("mp3", "aac")         # Einstellung stream_quality: 0 = MP3, 1 = AAC

Config = namedtuple("Config", "logo_interval logo_jitter poll_interval sources date_mode quality display_delay menu_view auto_update")
DEFAULTS = Config(120, LOGO_JITTER, 12, SOURCE_IDS, "full", "mp3", 30, "tiles", True)


def _int(addon, key, default, low, high):
    try:
        value = int(addon.getSettingInt(key))
    except Exception:  # Einstellung fehlt oder ist kaputt: Standard
        return default
    return max(low, min(high, value))


def _bool(addon, key, default):
    try:
        return bool(addon.getSettingBool(key))
    except Exception:
        return default


def _choice(addon, key, options, default):
    try:
        return options[int(addon.getSettingInt(key))]
    except Exception:
        return default


def load(addon):
    """Liest alle Einstellungen; ungueltige oder fehlende Werte werden durch Standardwerte ersetzt."""
    logo = _int(addon, "logo_interval", DEFAULTS.logo_interval, LOGO_MIN, LOGO_MAX)
    sources = tuple(s for s in SOURCE_IDS if _bool(addon, f"source_{s}", True))
    return Config(
        logo_interval=logo,
        logo_jitter=min(LOGO_JITTER, logo // 3),
        poll_interval=_int(addon, "poll_interval", DEFAULTS.poll_interval, POLL_MIN, POLL_MAX),
        sources=sources,
        date_mode=_choice(addon, "date_format", DATE_MODES, DEFAULTS.date_mode),
        quality=_choice(addon, "stream_quality", QUALITIES, DEFAULTS.quality),
        display_delay=_int(addon, "display_delay", DEFAULTS.display_delay, DELAY_MIN, DELAY_MAX),
        menu_view=_choice(addon, "menu_view", MENU_VIEWS, DEFAULTS.menu_view),
        auto_update=_bool(addon, "auto_update", DEFAULTS.auto_update),
    )


def stream_url(station, quality="mp3"):
    """Stream-URL des Senders. AAC liegt beim Anbieter unter demselben Namen ohne '_web' (Endung .aac)."""
    url = station["stream"]
    if quality != "aac":
        return url
    for ending in ("_web.mp3", ".mp3"):
        if url.endswith(ending):
            return url[: -len(ending)] + ".aac"
    return url
