"""Senderauswahl als Kacheln: eigenes Fenster mit Logo + Name je Sender; Auswahl spielt den Sender und oeffnet das Vollbild."""
import xbmc
import xbmcgui

from . import app, config, fullscreen, items, session

LIST_CONTROL = 50


class StationsWindow(xbmcgui.WindowXML):
    """Instanz erzeugen, configure() aufrufen, doModal(); danach steht die Wahl in .chosen (Sender oder None)."""

    def configure(self, stations, current_slug="", title=""):
        self.stations = list(stations)
        self.current_slug = current_slug
        self.title = title
        self.chosen = None
        self.opened = False

    def onInit(self):
        self.opened = True
        self.setProperty("HeaderTitle", self.title)
        control = self.getControl(LIST_CONTROL)
        control.addItems([items.station_item(s) for s in self.stations])
        for i, s in enumerate(self.stations):
            if s["slug"] == self.current_slug:
                control.selectItem(i)
        self.setFocusId(LIST_CONTROL)

    def onClick(self, control_id):
        if control_id == LIST_CONTROL:
            pos = self.getControl(LIST_CONTROL).getSelectedPosition()
            if 0 <= pos < len(self.stations):
                self.chosen = self.stations[pos]
                self.close()

    def onAction(self, action):
        if action.getId() in (xbmcgui.ACTION_NAV_BACK, xbmcgui.ACTION_PREVIOUS_MENU):
            self.close()


def main():
    """RunScript(plugin.audio.0nradio,stations): Kacheln zeigen, gewaehlten Sender spielen, Vollbild oeffnen."""
    monitor, player = xbmc.Monitor(), xbmc.Player()
    stations = app.load_stations()
    current = session.station_for_url(stations, player.getPlayingFile()) if player.isPlayingAudio() else None
    window = StationsWindow("radio_stations.xml", app.ADDON_PATH, "default", "1080i")
    window.configure(stations, current["slug"] if current else "", app.ADDON.getLocalizedString(30000))
    for attempt in range(fullscreen.OPEN_ATTEMPTS):
        fullscreen.wait_for_free_screen(monitor)  # Kodi lehnt Fenster ab, solange ein modaler Dialog (z. B. "Bitte warten") offen ist
        window.doModal()
        if window.opened or monitor.abortRequested():
            break
        app.log(f"Kacheln wurden abgelehnt (Versuch {attempt + 1}), neuer Versuch", xbmc.LOGWARNING)
        monitor.waitForAbort(1)
    chosen = window.chosen
    del window
    fullscreen.mark_closed()
    if chosen:
        quality = config.load(app.ADDON).quality
        app.log(f"Kachel gewaehlt: {chosen['name']}")
        url = config.stream_url(chosen, quality)
        player.play(url, items.playable(chosen, quality), True)   # windowed: Kodi schaltet nicht selbst auf seine Wiedergabeansicht
        fullscreen.wait_for_stream(player, monitor, url)   # erst wenn der neue Sender spielt: Kodis "Bitte warten"-Dialog lehnt sonst das Fenster ab
        fullscreen.main(["fullscreen", chosen["slug"]])
