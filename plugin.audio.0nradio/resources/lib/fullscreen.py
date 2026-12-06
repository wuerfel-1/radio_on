"""Einstieg des Vollbild-Skripts: RunScript(plugin.audio.0nradio,fullscreen[,slug])."""
import xbmc
import xbmcgui

from . import app, session
from .window import RadioWindow

WAIT_SECONDS = 15           # so lange wird auf den Start der Wiedergabe gewartet
GUARD_PROPERTY = "0nradio.window"


def main(args):
    """args = Argumente nach dem Skriptnamen, z. B. ['fullscreen', '0n-90s']."""
    slug = args[1] if len(args) > 1 else ""
    home = xbmcgui.Window(10000)
    if home.getProperty(GUARD_PROPERTY):
        return  # Fenster ist schon offen
    monitor, player = xbmc.Monitor(), xbmc.Player()
    waited = 0.0
    while not player.isPlayingAudio() and waited < WAIT_SECONDS and not monitor.abortRequested():
        monitor.waitForAbort(0.5)
        waited += 0.5
    if not player.isPlayingAudio():
        app.log("Vollbild: keine Wiedergabe gestartet", xbmc.LOGWARNING)
        return
    stations = app.load_stations()
    if not slug:  # ohne Angabe: den laufenden Sender anhand der Stream-URL bestimmen
        current = session.station_for_url(stations, player.getPlayingFile())
        slug = current["slug"] if current else ""
    if not slug:
        xbmcgui.Dialog().notification("0N Radio", app.ADDON.getLocalizedString(30002), xbmcgui.NOTIFICATION_INFO, 3000)
        return
    window = RadioWindow("radio_fullscreen.xml", app.ADDON_PATH, "default", "1080i")
    window.configure(stations, slug, player)
    home.setProperty(GUARD_PROPERTY, "1")
    xbmc.executebuiltin("InhibitScreensaver(true)")
    try:
        window.doModal()
    finally:  # auch bei Abbruch/Absturz
        xbmc.executebuiltin("InhibitScreensaver(false)")
        home.clearProperty(GUARD_PROPERTY)
        del window
