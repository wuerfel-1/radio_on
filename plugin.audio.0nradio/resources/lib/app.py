"""Gemeinsame Kodi-Anbindung: Pfade, Logging, Senderliste."""
import os

import xbmc
import xbmcaddon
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


def load_stations():
    if not xbmcvfs.exists(PROFILE):
        xbmcvfs.mkdirs(PROFILE)
    return st.load(BUNDLED, CACHE)
