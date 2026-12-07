"""Kodi-Plugin: Senderliste auf der ersten Ebene und Wiedergabe."""
from urllib.parse import parse_qsl, urlencode

import xbmc
import xbmcgui
import xbmcplugin

from . import config, items
from . import stations as st
from .app import ADDON, ADDON_ID, load_stations, log


def build_url(base, **params):
    return f"{base}?{urlencode(params)}"


def list_stations(handle, base):
    if config.load(ADDON).menu_view == "tiles":
        # Kacheln: eigenes Fenster statt Kodi-Liste; die Kodi-Ebene bleibt unberuehrt
        xbmcplugin.endOfDirectory(handle, succeeded=False, cacheToDisc=False)
        xbmc.executebuiltin(f"RunScript({ADDON_ID},stations)")
        return
    xbmcplugin.setContent(handle, "songs")
    label = ADDON.getLocalizedString(30001)
    for s in load_stations():
        url = build_url(base, action="play", slug=s["slug"])  # auch als Kodi-Favorit speicherbar
        xbmcplugin.addDirectoryItem(handle, url, items.station_item(s, True, ADDON_ID, label), isFolder=False)
    xbmcplugin.endOfDirectory(handle, cacheToDisc=False)


def play(handle, slug):
    s = st.find(load_stations(), slug)
    if not s:
        log(f"Unbekannter Sender: {slug}", xbmc.LOGWARNING)
        xbmcplugin.setResolvedUrl(handle, False, xbmcgui.ListItem())
        return
    log(f"Spiele {s['name']}")
    xbmcplugin.setResolvedUrl(handle, True, items.playable(s, config.load(ADDON).quality))
    # Vollbild-Fenster im eigenen Skript starten; es wartet, bis die Wiedergabe laeuft
    xbmc.executebuiltin(f"RunScript({ADDON_ID},fullscreen,{s['slug']})")


def run(argv):
    base, handle = argv[0], int(argv[1])
    params = dict(parse_qsl(argv[2][1:])) if len(argv) > 2 else {}
    if params.get("action") == "play" and params.get("slug"):
        play(handle, params["slug"])
    else:
        list_stations(handle, base)
