"""Vollbild-Fenster: Cover, Titel, Interpret, Datum mittig; nur das Senderlogo wandert durch die Ecken."""
import threading
import time

import xbmc
import xbmcgui

from . import config, items, lookup, session

INFO_SECONDS = 5        # Dauer der Info-Einblendung (OK-Taste)
IDLE_LIMIT = 10         # Sekunden ohne Wiedergabe, dann schliesst das Fenster
FADE_TITLE = 0.45       # Sekunden Ausblenden beim Titelwechsel
FADE_LOGO = 0.8         # Sekunden Ausblenden vor dem Eckenwechsel
ACTION_PLAYER_PLAYPAUSE = 229  # nicht in xbmcgui exportiert
_ACTION_LEFT = getattr(xbmcgui, "ACTION_MOVE_LEFT", 1)
_ACTION_RIGHT = getattr(xbmcgui, "ACTION_MOVE_RIGHT", 2)
_ACTION_INFO = getattr(xbmcgui, "ACTION_SHOW_INFO", 11)
_ACTION_CONTEXT = getattr(xbmcgui, "ACTION_CONTEXT_MENU", 117)
_ACTION_NEXT = getattr(xbmcgui, "ACTION_NEXT_ITEM", 14)    # Medientasten "naechster/voriger" (auch von Home Assistant)
_ACTION_PREV = getattr(xbmcgui, "ACTION_PREV_ITEM", 15)

LOGO_CONTROL = 100
GUARD_PROPERTY = "0nradio.window"   # auf dem Home-Fenster: Zeitstempel des letzten Lebenszeichens
CLOSED_PROPERTY = "0nradio.closed"        # Zeitstempel: eines unserer Fenster wurde gerade geschlossen (Dienst oeffnet dann nicht sofort neu)
GUARD_STALE = 10                    # aelter als so viele Sekunden = Fenster ist nicht mehr offen


class RadioWindow(xbmcgui.WindowXML):
    """Instanz erzeugen, dann configure() aufrufen, dann doModal()."""

    def configure(self, stations, slug, player=None, rng=None, engine=None, cfg=config.DEFAULTS, ad_label="Werbung", hint=""):
        self.hint = hint
        self.engine = engine
        self.cfg = cfg
        self.opened = False
        self.want_stations = False   # Zurueck gedrueckt: danach die Senderauswahl zeigen
        self._win_id = 0
        self.date_mode = cfg.date_mode
        self.ad_label = ad_label
        self.nav = session.StationNav(stations, slug)
        self.corners = session.CornerScheduler(**({"rng": rng} if rng else {}), base=cfg.logo_interval, jitter=cfg.logo_jitter)
        self.player = player or xbmc.Player()
        self._monitor = xbmc.Monitor()
        self._stop = threading.Event()
        self._beat_lock = threading.Lock()   # stop() und _beat() schliessen sich aus: nach stop() kommt kein Lebenszeichen mehr
        self._thread = None
        self._poll_busy = False
        self._next_poll = 0.0
        self._info_until = 0.0
        self._shown = None
        self._fresh = True       # nach Senderwechsel: erster Titel sofort, spaetere erst nach der Anzeige-Verzoegerung
        self._pending = None     # (Argumente fuer _set_track, Zeitpunkt)
        self._lock = threading.Lock()

    # ----- Kodi-Rueckrufe -----
    def onInit(self):
        self.opened = True
        self._win_id = getattr(xbmcgui, "getCurrentWindowId", lambda: 0)()
        self._logo = self.getControl(LOGO_CONTROL)
        self._logo.setPosition(*self.corners.position)
        self._apply_station()
        if self.hint:
            self._show_info(self.hint)   # kurzer Tastenhinweis beim Oeffnen
        if self._thread is None:
            self._thread = threading.Thread(target=self._loop, name="0nradio-window", daemon=True)
            self._thread.start()

    def onAction(self, action):
        self.handle_action(action.getId())

    def onClose(self):
        self.stop()

    def stop(self):
        """Hintergrundtakt beenden (auch wenn Kodi onClose nicht meldet), danach gibt es keine Lebenszeichen mehr.
        Wartet auf ein gerade laufendes Lebenszeichen: sonst setzt es die Doppelstart-Sperre NACH dem Aufraeumen neu,
        und der naechste Senderstart oeffnet bis zu GUARD_STALE Sekunden lang kein Vollbild."""
        with self._beat_lock:
            self._stop.set()

    # ----- Bedienung -----
    def handle_action(self, action_id):
        """Fernbedienung wie in Kodis Vollbild-Musikansicht. Rueckgabe = Name der Aktion (fuer Tests).
        Zurueck: Fenster zu, Kodi darunter, Radio laeuft weiter. OK: Senderauswahl. Links/Rechts: Sender wechseln.
        Hoch/Runter: Lautstaerke. Info/Menue: Sender- und Tonangaben. Play/Pause, Stop wie ueblich."""
        if action_id in (xbmcgui.ACTION_NAV_BACK, xbmcgui.ACTION_PREVIOUS_MENU):
            self.stop()
            self.close()
            return "close"
        if action_id == xbmcgui.ACTION_SELECT_ITEM:
            self.stop()
            self.want_stations = True
            self.close()          # Senderauswahl liegt als Ebene ueber diesem Fenster (fullscreen.py/tiles.py)
            return "stations"
        if action_id in (_ACTION_LEFT, _ACTION_PREV):
            self._switch(-1)
            return "previous"
        if action_id in (_ACTION_RIGHT, _ACTION_NEXT):
            self._switch(+1)
            return "next"
        if action_id == xbmcgui.ACTION_MOVE_UP:
            xbmc.executebuiltin("Action(VolumeUp)")
            return "volume_up"
        if action_id == xbmcgui.ACTION_MOVE_DOWN:
            xbmc.executebuiltin("Action(VolumeDown)")
            return "volume_down"
        if action_id in (_ACTION_INFO, _ACTION_CONTEXT):
            self._show_info()
            return "info"
        if action_id in (xbmcgui.ACTION_PLAYER_PLAY, xbmcgui.ACTION_PAUSE, ACTION_PLAYER_PLAYPAUSE):
            # Nicht selbst umschalten: Kodi tut das bei diesen Tasten schon; ein zweites pause() hebt es wieder auf
            return "pause"
        if action_id == xbmcgui.ACTION_STOP:
            self.player.stop()
            self.stop()
            self.close()
            return "stop"
        return None

    def _switch(self, delta):
        station = self.nav.step(delta)
        # windowed=True: Kodi soll beim Sender-Start nicht in seine eigene Wiedergabeansicht schalten (die verdraengt dieses Fenster)
        self.player.play(config.stream_url(station, self.cfg.quality), items.playable(station, self.cfg.quality), True)
        self._apply_station()

    def _show_info(self, text=""):
        self.setProperty("InfoLine", text or self._info_line())
        self.setProperty("ShowInfo", "1")
        self._info_until = time.monotonic() + INFO_SECONDS

    def _info_line(self):
        codec = (xbmc.getInfoLabel("MusicPlayer.Codec") or "").upper()
        bitrate = xbmc.getInfoLabel("MusicPlayer.BitRate") or ""
        tech = " · ".join(p for p in (codec, f"{bitrate} kbit/s" if bitrate else "") if p)
        name = self.nav.current["name"]
        return f"{name} · {tech}" if tech else name

    # ----- Anzeige -----
    def _apply_station(self):
        """Neuer Sender: Logo + Sendername zeigen, bis Titeldaten da sind."""
        s = self.nav.current
        self.setProperty("StationLogo", s["logo"])
        self._shown = None
        with self._lock:
            self._fresh, self._pending = True, None
        self._set_track(s["name"], "", "", s["logo"], "", fade=False)
        self._next_poll = 0.0  # sofort Titeldaten abfragen

    def _set_track(self, title, artist, date, cover, background, fade=True):
        """Setzt die Anzeige; bei Aenderung blendet Cover + Text kurz aus und wieder ein."""
        state = (title, artist, date, cover, background)
        with self._lock:
            if state == self._shown:
                return
            self._shown = state
        if fade:
            self.setProperty("Changing", "1")
            self._monitor.waitForAbort(FADE_TITLE)
        self.setProperty("Title", title)
        self.setProperty("Artist", artist)
        self.setProperty("Date", date)
        self.setProperty("CoverImage", cover)
        self.setProperty("BackgroundImage", background)
        if fade:
            self.setProperty("Changing", "")

    def _queue_track(self, *args):
        """Titelwechsel erst nach cfg.display_delay zeigen: der Stream hinkt den Titeldaten hinterher.
        Der erste Titel nach einem Senderwechsel erscheint sofort."""
        with self._lock:
            if self._fresh or self.cfg.display_delay <= 0:
                self._fresh, self._pending = False, None
                immediate = True
            else:
                immediate = False
                if args == self._shown:
                    self._pending = None          # zurueck zum angezeigten Titel: Wechsel verwerfen
                elif self._pending is None or self._pending[0] != args:
                    self._pending = (args, time.monotonic() + self.cfg.display_delay)
        if immediate:
            self._set_track(*args)

    def _flush_pending(self, now):
        with self._lock:
            if self._pending is None or now < self._pending[1]:
                return
            args = self._pending[0]
            self._pending = None
        self._set_track(*args)

    def _move_logo(self):
        self.setProperty("LogoHidden", "1")
        self._monitor.waitForAbort(FADE_LOGO)
        self.corners.advance()
        self._logo.setPosition(*self.corners.position)
        self.setProperty("LogoHidden", "")

    # ----- Titeldaten (Kette in nowplaying.py) -----
    def _poll_once(self, station):
        try:
            if self.engine is None:
                return
            track = self.engine.current(station)
        except Exception:
            return  # Netzfehler: Anzeige bleibt wie sie ist
        finally:
            self._poll_busy = False
        if station["slug"] != self.nav.current["slug"]:
            return  # Sender wurde inzwischen gewechselt
        if track.kind == "track":
            self._queue_track(track.title, track.artist, lookup.format_date(track.date, self.date_mode),
                              track.cover or station["logo"], track.background)
        elif track.kind == "title":  # nur Text (ICY ohne Interpret)
            self._queue_track(track.title, "", "", station["logo"], "")
        elif track.kind == "ad":  # Werbung: Senderlogo + "Werbung"
            self._queue_track(self.ad_label, "", "", station["logo"], "")
        else:  # Jingle/unbekannt: nur Senderlogo + Sendername
            self._queue_track(station["name"], "", "", station["logo"], "")

    def _beat(self):
        """Lebenszeichen fuer die Doppelstart-Sperre: ein haengengebliebenes Fenster sperrt nicht fuer immer."""
        with self._beat_lock:
            if self._stop.is_set():
                return  # geschlossen: kein neues Lebenszeichen, sonst sperrt der Rest den naechsten Start bis zu GUARD_STALE Sekunden
            try:
                xbmcgui.Window(10000).setProperty(GUARD_PROPERTY, str(time.time()))
            except Exception:
                pass

    # ----- Hintergrund-Takt (jede Sekunde) -----
    def _loop(self):
        idle = gone = 0
        while not self._stop.is_set() and not self._monitor.abortRequested():
            now = time.monotonic()
            if self._win_id and not xbmc.getCondVisibility(f"Window.IsActive({self._win_id})"):
                gone += 1             # Fenster nicht mehr aktiv (zugemacht, ohne dass onClose kam): Takt beenden
                if gone >= 3:
                    self._stop.set()
                    return
            else:
                gone = 0
            if not gone:
                self._beat()
            if self.corners.due():
                self._move_logo()
            if now >= self._next_poll and not self._poll_busy:
                self._poll_busy = True
                self._next_poll = now + self.cfg.poll_interval
                threading.Thread(target=self._poll_once, args=(self.nav.current,), daemon=True).start()
            self._flush_pending(now)
            if self._info_until and now >= self._info_until:
                self._info_until = 0.0
                self.setProperty("ShowInfo", "")
            idle = 0 if self.player.isPlaying() else idle + 1
            if idle >= IDLE_LIMIT:
                self.close()
                return
            self._monitor.waitForAbort(1)
        if self._monitor.abortRequested():
            self.close()
