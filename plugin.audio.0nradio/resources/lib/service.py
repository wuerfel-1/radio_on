"""Dienst: Wechselt Kodi bei laufendem 0N-Sender in die Wiedergabeansicht (Player angeklickt, Sender gestartet),
oeffnet stattdessen die eigene Vollbildansicht."""
import threading
import time

import xbmc

from . import app, config, session
from .fullscreen import guard_active, seconds_since_closed

POLL_SECONDS = 0.5
REFRESH_FIRST = 60          # Sekunden nach dem Start, dann alle REFRESH_EVERY
REFRESH_EVERY = 6 * 3600
UPDATE_FIRST = 20           # Sekunden nach dem Start (Netz ist dann meist bereit)
UPDATE_EVERY = 12 * 3600


class Trigger:
    """Loest nur beim Wechsel IN die Wiedergabeansicht aus, nicht dauerhaft (sonst oeffnet 'Zurueck' sie sofort neu)."""

    QUIET = 4.0   # Sekunden nach dem Schliessen des eigenen Fensters: die dann sichtbare Kodi-Ansicht ist "Zurueck", kein neuer Wunsch

    def __init__(self):
        self.was_visible = False
        self.last_open = None

    def should_open(self, visible, playing_ours, window_open, now=None, closed_ago=None):
        now = time.monotonic() if now is None else now
        if window_open:
            self.last_open = now
        just_closed = (self.last_open is not None and now - self.last_open < self.QUIET) or                       (closed_ago is not None and 0 <= closed_ago < self.QUIET)   # auch die Senderauswahl zaehlt
        fire = visible and not self.was_visible and playing_ours and not window_open and not just_closed
        self.was_visible = visible
        return fire


def playing_station(player, stations):
    if not player.isPlayingAudio():
        return None
    return session.station_for_url(stations, player.getPlayingFile())


def refresh_loop(monitor, load=None):
    """Erneuert die Senderliste im Hintergrund (st.load prueft selbst, ob der Cache aelter als 24 h ist)."""
    load = load or (lambda: app.load_stations(refresh=True))
    wait = REFRESH_FIRST
    while not monitor.waitForAbort(wait):
        try:
            load()
        except Exception as exc:  # Netzfehler duerfen den Dienst nie beenden
            app.log(f"Senderliste: Erneuern fehlgeschlagen ({exc})", xbmc.LOGWARNING)
        wait = REFRESH_EVERY


def update_loop(monitor, enabled=None, trigger=None):
    """Fragt beim Start und danach alle 12 h die Repositories nach neuen Versionen. Installieren tut Kodi selbst
    (Einstellung 'Updates automatisch installieren'); wir loesen nur die Pruefung aus, die sonst nur nach Kodis eigenem Takt laeuft."""
    enabled = enabled or (lambda: config.load(app.ADDON).auto_update)
    trigger = trigger or (lambda: xbmc.executebuiltin("UpdateAddonRepos"))
    wait = UPDATE_FIRST
    while not monitor.waitForAbort(wait):
        try:
            if enabled():
                app.log("Update: frage das Repository nach neuen Versionen")
                trigger()
        except Exception as exc:
            app.log(f"Update: Pruefung fehlgeschlagen ({exc})", xbmc.LOGWARNING)
        wait = UPDATE_EVERY


def run():
    monitor, player, trigger = xbmc.Monitor(), xbmc.Player(), Trigger()
    threading.Thread(target=refresh_loop, args=(monitor,), name="0nradio-refresh", daemon=True).start()
    threading.Thread(target=update_loop, args=(monitor,), name="0nradio-update", daemon=True).start()
    stations = None
    while not monitor.waitForAbort(POLL_SECONDS):
        visible = bool(xbmc.getCondVisibility("Window.IsActive(visualisation)"))
        ours = False
        if visible:  # nur dann pruefen, spart Arbeit im Normalbetrieb
            stations = stations or app.load_stations()
            ours = playing_station(player, stations) is not None
        window_open = guard_active(_guard_value())
        if trigger.should_open(visible, ours, window_open, closed_ago=seconds_since_closed()):
            app.log("Dienst: Wiedergabeansicht erkannt, oeffne Vollbild")
            xbmc.executebuiltin(f"RunScript({app.ADDON_ID},fullscreen)")


def _guard_value():
    import xbmcgui
    from .window import GUARD_PROPERTY
    return xbmcgui.Window(10000).getProperty(GUARD_PROPERTY)
