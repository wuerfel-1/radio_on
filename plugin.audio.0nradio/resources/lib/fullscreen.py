"""Einstieg des Vollbild-Skripts: RunScript(plugin.audio.0nradio,fullscreen[,slug])."""
import os
import time

import xbmc
import xbmcgui

from . import app, cache, config, nowplaying, session
from .window import CLOSED_PROPERTY, GUARD_PROPERTY, GUARD_STALE, RadioWindow

WAIT_SECONDS = 15           # so lange wird auf den Start der Wiedergabe gewartet
DIALOG_WAIT = 12            # so lange wird auf das Ende offener Dialoge (z. B. "Bitte warten") gewartet
OPEN_ATTEMPTS = 4           # Kodi lehnt das Fenster ab, solange ein modaler Dialog offen ist: erneut versuchen


def wait_for_free_screen(monitor, limit=DIALOG_WAIT):
    """Wartet, bis kein modaler Dialog mehr offen ist (sonst lehnt Kodi das Fenster still ab)."""
    waited = 0.0
    while xbmc.getCondVisibility("System.HasActiveModalDialog") and waited < limit and not monitor.abortRequested():
        monitor.waitForAbort(0.25)
        waited += 0.25
    return waited


def wait_for_playback(player, monitor, limit=5.0):
    """Wartet kurz, bis die Wiedergabe laeuft (beim Senderwechsel ist der Player einen Moment lang aus)."""
    waited = 0.0
    while not player.isPlaying() and waited < limit and not monitor.abortRequested():
        monitor.waitForAbort(0.5)
        waited += 0.5
    return player.isPlaying()


def wait_for_stream(player, monitor, url, limit=WAIT_SECONDS):
    """Wartet, bis genau dieser Stream spielt (nicht noch der vorige Sender); nach dem Limit geht es trotzdem weiter."""
    waited = 0.0
    while not (player.isPlayingAudio() and player.getPlayingFile() == url) and waited < limit and not monitor.abortRequested():
        monitor.waitForAbort(0.5)
        waited += 0.5
    return player.isPlayingAudio()


def leave_visualisation(monitor, wait=1.5):
    """Hat der Dienst unser Fenster ueber Kodis Wiedergabeansicht geoeffnet, liegt diese nach dem Schliessen frei:
    dann wie in Kodi ueblich einmal Zurueck, sonst muesste man ein zweites Mal Zurueck druecken."""
    waited = 0.0
    while waited <= wait and not monitor.abortRequested():
        if xbmc.getCondVisibility("Window.IsActive(visualisation)"):
            app.log("Vollbild: Kodis Wiedergabeansicht verlassen")
            xbmc.executebuiltin("Action(Back)")
            return True
        monitor.waitForAbort(0.25)
        waited += 0.25
    return False


def show_window(window, monitor, player, attempts=OPEN_ATTEMPTS):
    """doModal() mit Wiederholung: Wurde das Fenster abgelehnt (onInit lief nie), nach kurzer Pause erneut."""
    for attempt in range(1, attempts + 1):
        wait_for_free_screen(monitor)
        window.doModal()
        if hasattr(window, "stop"):
            window.stop()   # Takt und Lebenszeichen sofort beenden, sonst haelt ein vergessener Thread die Doppelstart-Sperre
        if window.opened or monitor.abortRequested() or not wait_for_playback(player, monitor):
            return window.opened
        app.log(f"Vollbild wurde abgelehnt (Versuch {attempt}/{attempts}), neuer Versuch", xbmc.LOGWARNING)
        monitor.waitForAbort(1)
    return False


def guard_active(value, now=None):
    """Laeuft schon ein Fenster? Der Wert ist der Zeitstempel seines letzten Lebenszeichens; alte Werte zaehlen nicht."""
    try:
        return (now or time.time()) - float(value) < GUARD_STALE
    except (TypeError, ValueError):
        return False


def mark_closed(home=None):
    """Merkt sich, dass gerade eines unserer Fenster geschlossen wurde (der Dienst wartet dann kurz, siehe service.Trigger)."""
    (home or xbmcgui.Window(10000)).setProperty(CLOSED_PROPERTY, str(time.time()))


def seconds_since_closed(home=None, now=None):
    try:
        return (now or time.time()) - float((home or xbmcgui.Window(10000)).getProperty(CLOSED_PROPERTY))
    except (TypeError, ValueError):
        return None


def kodi_tag_provider(player):
    """Erste ICY-Quelle: was Kodi selbst aus dem Stream gelesen hat (Interpret, Titel)."""
    def provider(station):
        if not player.isPlayingAudio():   # beim Senderwechsel ist der Player kurz leer (sonst Kodi-Fehlermeldung im Log)
            return "", ""
        tag = player.getMusicInfoTag()
        return tag.getArtist() or "", tag.getTitle() or ""
    return provider


def build_engine(player, sources=config.SOURCE_IDS):
    track_cache = cache.TrackCache(os.path.join(app.PROFILE, "cache.json"))
    return nowplaying.NowPlaying(track_cache, icy_providers=[kodi_tag_provider(player), nowplaying.own_icy_provider],
                                sources=sources, log=app.log)


def main(args):
    """args = Argumente nach dem Skriptnamen, z. B. ['fullscreen', '0n-90s']. Rueckgabe: True = Zurueck gedrueckt, Senderauswahl zeigen."""
    slug = args[1] if len(args) > 1 else ""
    home = xbmcgui.Window(10000)
    if guard_active(home.getProperty(GUARD_PROPERTY)):
        app.log("Vollbild: Fenster ist schon offen")
        return False
    home.setProperty(GUARD_PROPERTY, str(time.time()))   # sofort sperren: sonst starten Dienst und Kachel-Auswahl gleichzeitig zwei Fenster
    app.log(f"Vollbild: Start ({slug or 'laufender Sender'})")
    try:
        return _run(slug, home)
    finally:
        home.clearProperty(GUARD_PROPERTY)


def _run(slug, home):
    monitor, player = xbmc.Monitor(), xbmc.Player()
    waited = 0.0
    while not player.isPlayingAudio() and waited < WAIT_SECONDS and not monitor.abortRequested():
        monitor.waitForAbort(0.5)
        waited += 0.5
    if not player.isPlayingAudio():
        app.log("Vollbild: keine Wiedergabe gestartet", xbmc.LOGWARNING)
        return False
    stations = app.load_stations()
    if not slug:  # ohne Angabe: den laufenden Sender anhand der Stream-URL bestimmen
        current = session.station_for_url(stations, player.getPlayingFile())
        slug = current["slug"] if current else ""
    if not slug:
        xbmcgui.Dialog().notification("0N Radio", app.ADDON.getLocalizedString(30002), xbmcgui.NOTIFICATION_INFO, 3000)
        return
    window = RadioWindow("radio_fullscreen.xml", app.ADDON_PATH, "default", "1080i")
    cfg = config.load(app.ADDON)
    window.configure(stations, slug, player, engine=build_engine(player, cfg.sources), cfg=cfg, ad_label=app.ADDON.getLocalizedString(30004) or "Werbung",
                     hint=app.ADDON.getLocalizedString(30060))
    home.setProperty(GUARD_PROPERTY, str(time.time()))
    xbmc.executebuiltin("InhibitScreensaver(true)")
    want_stations = False
    try:
        show_window(window, monitor, player)
        want_stations = getattr(window, "want_stations", False)
    finally:  # auch bei Abbruch/Absturz
        xbmc.executebuiltin("InhibitScreensaver(false)")
        mark_closed(home)
        del window
    if not want_stations and not monitor.abortRequested() and player.isPlayingAudio():
        leave_visualisation(monitor)
    return want_stations  # Zurueck im Vollbild: der Aufrufer zeigt die Senderauswahl (dort fuehrt Zurueck zu Kodi)
