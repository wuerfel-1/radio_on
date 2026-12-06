"""Kodi-Plugin: Senderliste auf der ersten Ebene und Wiedergabe."""
import os
import sys
from urllib.parse import parse_qsl, urlencode

import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin
import xbmcvfs

from . import stations as st

ADDON = xbmcaddon.Addon()
ADDON_ID = ADDON.getAddonInfo("id")
ADDON_PATH = xbmcvfs.translatePath(ADDON.getAddonInfo("path"))
PROFILE = xbmcvfs.translatePath(ADDON.getAddonInfo("profile"))
BUNDLED = os.path.join(ADDON_PATH, "resources", "data", "stations.json")
CACHE = os.path.join(PROFILE, "stations.json")


def log(msg, level=xbmc.LOGINFO):
    xbmc.log(f"[0nradio] {msg}", level)


def build_url(base, **params):
    return f"{base}?{urlencode(params)}"


def load_stations():
    if not xbmcvfs.exists(PROFILE):
        xbmcvfs.mkdirs(PROFILE)
    return st.load(BUNDLED, CACHE)


def station_item(s):
    """ListItem eines Senders: Logo als Icon/Thumb, Genre als Beschreibung."""
    item = xbmcgui.ListItem(label=s["name"], offscreen=True)
    item.setLabel2(s.get("genre", ""))
    item.setArt({"thumb": s["logo"], "icon": s["logo"], "poster": s["logo"]})
    tag = item.getMusicInfoTag()
    tag.setTitle(s["name"])
    tag.setComment(s.get("genre", ""))
    if s.get("genre"):
        tag.setGenres([s["genre"]])
    tag.setMediaType("song")
    item.setProperty("IsPlayable", "true")
    return item


def list_stations(handle, base):
    xbmcplugin.setContent(handle, "songs")
    for s in load_stations():
        url = build_url(base, action="play", slug=s["slug"])  # auch als Kodi-Favorit speicherbar
        xbmcplugin.addDirectoryItem(handle, url, station_item(s), isFolder=False)
    xbmcplugin.endOfDirectory(handle, cacheToDisc=False)


def play(handle, slug):
    s = st.find(load_stations(), slug)
    if not s:
        log(f"Unbekannter Sender: {slug}", xbmc.LOGWARNING)
        xbmcplugin.setResolvedUrl(handle, False, xbmcgui.ListItem())
        return
    item = station_item(s)
    item.setPath(s["stream"])
    item.setProperty("mimetype", "audio/mpeg")
    item.setContentLookup(False)  # Webradio: kein vorheriger Abruf, ICY-Metadaten bleiben erhalten
    log(f"Spiele {s['name']}")
    xbmcplugin.setResolvedUrl(handle, True, item)


def run(argv):
    base, handle = argv[0], int(argv[1])
    params = dict(parse_qsl(argv[2][1:])) if len(argv) > 2 else {}
    if params.get("action") == "play" and params.get("slug"):
        play(handle, params["slug"])
    else:
        list_stations(handle, base)
