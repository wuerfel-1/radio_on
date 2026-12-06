"""Dienst: Wechselt Kodi bei laufendem 0N-Sender in die Wiedergabeansicht (Player angeklickt, Sender gestartet),
oeffnet stattdessen die eigene Vollbildansicht."""
import xbmc

from . import app, session
from .fullscreen import guard_active

POLL_SECONDS = 0.5


class Trigger:
    """Loest nur beim Wechsel IN die Wiedergabeansicht aus, nicht dauerhaft (sonst oeffnet 'Zurueck' sie sofort neu)."""

    def __init__(self):
        self.was_visible = False

    def should_open(self, visible, playing_ours, window_open):
        fire = visible and not self.was_visible and playing_ours and not window_open
        self.was_visible = visible
        return fire


def playing_station(player, stations):
    if not player.isPlayingAudio():
        return None
    return session.station_for_url(stations, player.getPlayingFile())


def run():
    monitor, player, trigger = xbmc.Monitor(), xbmc.Player(), Trigger()
    stations = None
    while not monitor.waitForAbort(POLL_SECONDS):
        visible = bool(xbmc.getCondVisibility("Window.IsActive(visualisation)"))
        ours = False
        if visible:  # nur dann pruefen, spart Arbeit im Normalbetrieb
            stations = stations or app.load_stations()
            ours = playing_station(player, stations) is not None
        window_open = guard_active(_guard_value())
        if trigger.should_open(visible, ours, window_open):
            app.log("Dienst: Wiedergabeansicht erkannt, oeffne Vollbild")
            xbmc.executebuiltin(f"RunScript({app.ADDON_ID},fullscreen)")


def _guard_value():
    import xbmcgui
    from .window import GUARD_PROPERTY
    return xbmcgui.Window(10000).getProperty(GUARD_PROPERTY)
