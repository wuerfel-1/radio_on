import importlib
import json
import re
import xml.etree.ElementTree as ET

import pytest

from conftest import ADDON, FakePlayer, install_kodi_stubs
from resources.lib import config, session, stations


class Addon:
    def __init__(self, **values):
        self.values = values

    def getSettingInt(self, key):
        return self.values[key]

    def getSettingBool(self, key):
        return self.values[key]


def station(stream="https://x.radionetz.de/x_web.mp3"):
    return {"slug": "x", "name": "X", "stream": stream, "fallback": stream.replace("_web", ""), "logo": "l"}


def test_defaults_when_settings_missing():
    assert config.load(Addon()) == config.DEFAULTS
    assert config.DEFAULTS.logo_interval == 120 and config.DEFAULTS.poll_interval == 12


def test_values_are_read_and_clamped():
    cfg = config.load(Addon(logo_interval=9999, poll_interval=1, date_format=1, stream_quality=1,
                            source_itunes=True, source_musicbrainz=False, source_deezer=True))
    assert cfg.logo_interval == 600 and cfg.poll_interval == 5
    assert cfg.date_mode == "year" and cfg.quality == "aac" and cfg.sources == ("itunes", "deezer")
    assert config.load(Addon(logo_interval=1)).logo_interval == 60
    assert config.load(Addon(display_delay=999)).display_delay == config.DELAY_MAX
    assert config.load(Addon(display_delay=-5)).display_delay == config.DELAY_MIN


def test_invalid_choice_falls_back_to_default():
    cfg = config.load(Addon(date_format=7, stream_quality=-9))
    assert cfg.date_mode == "full" and cfg.quality == "mp3"


def test_jitter_never_exceeds_a_third_of_interval():
    assert config.load(Addon(logo_interval=120)).logo_jitter == 20
    assert config.load(Addon(logo_interval=60)).logo_jitter == 20
    assert 0 < config.LOGO_MIN - 2 * config.LOGO_JITTER


def test_stream_url_by_quality():
    s = station()
    assert config.stream_url(s) == s["stream"] == config.stream_url(s, "mp3")
    assert config.stream_url(s, "aac") == "https://x.radionetz.de/x.aac"
    assert config.stream_url(station("https://x.radionetz.de/x.mp3"), "aac") == "https://x.radionetz.de/x.aac"
    assert config.stream_url(station("https://x/stream"), "aac") == "https://x/stream"  # unbekanntes Muster: unveraendert


def test_every_bundled_station_has_an_aac_url():
    data = json.loads((ADDON / "resources" / "data" / "stations.json").read_text(encoding="utf-8"))["stations"]
    assert all(config.stream_url(s, "aac").endswith(".aac") for s in data)


def test_running_aac_stream_is_recognised_as_station():
    data = stations.sort_stations(json.loads((ADDON / "resources" / "data" / "stations.json").read_text(encoding="utf-8"))["stations"])
    s = data[5]
    assert session.station_for_url(data, config.stream_url(s, "aac"))["slug"] == s["slug"]


def test_settings_xml_matches_code_and_strings():
    root = ET.parse(ADDON / "resources" / "settings.xml").getroot()
    ids = {s.get("id"): s for s in root.iter("setting")}
    assert set(ids) == {"logo_interval", "date_format", "poll_interval", "source_itunes", "source_musicbrainz",
                        "source_deezer", "stream_quality", "display_delay", "menu_view", "auto_update"}
    defaults = {k: s.findtext("default") for k, s in ids.items()}
    assert defaults["logo_interval"] == str(config.DEFAULTS.logo_interval)
    assert defaults["poll_interval"] == str(config.DEFAULTS.poll_interval)
    assert defaults["date_format"] == "0" and defaults["stream_quality"] == "0"
    assert ids["logo_interval"].findtext("constraints/minimum") == str(config.LOGO_MIN)
    assert ids["logo_interval"].findtext("constraints/maximum") == str(config.LOGO_MAX)
    assert ids["poll_interval"].findtext("constraints/minimum") == str(config.POLL_MIN)
    assert ids["poll_interval"].findtext("constraints/maximum") == str(config.POLL_MAX)
    assert defaults["display_delay"] == str(config.DEFAULTS.display_delay)
    assert ids["display_delay"].findtext("constraints/maximum") == str(config.DELAY_MAX)
    labels = {int(x) for el in root.iter() for x in (el.get("label"), el.get("help")) if x}
    for lang in ("de_de", "en_gb"):
        po = (ADDON / "resources" / "language" / f"resource.language.{lang}" / "strings.po").read_text(encoding="utf-8")
        have = {int(n) for n in re.findall(r'msgctxt "#(\d+)"', po)}
        assert labels <= have, (lang, labels - have)


@pytest.fixture
def win(tmp_path):
    install_kodi_stubs(tmp_path / "profile")
    window = importlib.import_module("resources.lib.window")
    data = stations.sort_stations(json.loads((ADDON / "resources" / "data" / "stations.json").read_text(encoding="utf-8"))["stations"])
    return window, data


def test_window_uses_config_for_polling_corner_and_stream(win):
    window, data = win
    cfg = config.Config(200, 20, 30, ("deezer",), "year", "aac", 0, "list", True)
    w = window.RadioWindow()
    player = FakePlayer()
    w.configure(data, "0n-90s", player, cfg=cfg)
    w._logo = w.getControl(100)
    w._apply_station()
    w.handle_action(2)  # naechster Sender: spielt mit der eingestellten Qualitaet
    assert w.date_mode == "year" and w.corners.base == 200 and w.corners.jitter == 20 and w.cfg.poll_interval == 30
    url, item = player.played[-1]
    assert url.endswith(".aac") and item.path == url and item.props["mimetype"] == "audio/aacp"


def test_all_sources_off_still_works():
    from resources.lib import lookup
    assert lookup.find("A", "B", 0, ()) is None


# ----- Fenster oeffnen: Kodi lehnt es bei offenem modalem Dialog still ab -----
class FlakyWindow:
    """doModal() oeffnet erst beim n-ten Versuch (onInit setzt opened)."""

    def __init__(self, opens_on):
        self.opens_on, self.calls, self.opened = opens_on, 0, False

    def doModal(self):
        self.calls += 1
        if self.calls >= self.opens_on:
            self.opened = True


def fullscreen_module(tmp_path):
    install_kodi_stubs(tmp_path / "profile")
    return importlib.import_module("resources.lib.fullscreen")


class QuickMonitor:
    waits = 0

    def abortRequested(self): return False

    def waitForAbort(self, t=0):
        QuickMonitor.waits += 1
        return False


def test_window_is_retried_when_kodi_refuses_it(tmp_path):
    fs = fullscreen_module(tmp_path)
    w = FlakyWindow(opens_on=3)
    assert fs.show_window(w, QuickMonitor(), FakePlayer()) is True and w.calls == 3


def test_window_gives_up_after_all_attempts(tmp_path):
    fs = fullscreen_module(tmp_path)
    w = FlakyWindow(opens_on=99)
    assert fs.show_window(w, QuickMonitor(), FakePlayer()) is False and w.calls == fs.OPEN_ATTEMPTS


def test_no_retry_when_playback_ended(tmp_path):
    fs = fullscreen_module(tmp_path)
    player = FakePlayer()
    player.playing = False
    w = FlakyWindow(opens_on=99)
    fs.show_window(w, QuickMonitor(), player)
    assert w.calls == 1


def test_waits_while_modal_dialog_is_open(tmp_path):
    fs = fullscreen_module(tmp_path)
    states = iter([True, True, False])
    fs.xbmc.getCondVisibility = lambda cond: next(states)
    QuickMonitor.waits = 0
    assert fs.wait_for_free_screen(QuickMonitor()) == 0.5 and QuickMonitor.waits == 2


def test_window_flag_set_by_oninit(win):
    window, data = win
    w = window.RadioWindow()
    w.configure(data, "0n-90s", FakePlayer())
    assert w.opened is False
    w.onInit()
    assert w.opened is True


# ----- Doppelstart-Sperre mit Lebenszeichen -----
def test_guard_is_active_only_while_heartbeat_is_fresh(tmp_path):
    fs = fullscreen_module(tmp_path)
    assert fs.guard_active("1000.0", now=1005.0) is True
    assert fs.guard_active("1000.0", now=1000.0 + fs.GUARD_STALE + 1) is False  # haengengebliebenes Fenster
    assert fs.guard_active("") is False and fs.guard_active("1") is False and fs.guard_active(None) is False


def test_window_loop_tick_writes_heartbeat(win):
    window, data = win
    w = window.RadioWindow()
    w.configure(data, "0n-90s", FakePlayer())
    w._beat()
    import xbmcgui
    assert float(xbmcgui.Window(10000).getProperty(window.GUARD_PROPERTY)) > 0


# ----- Dienst: Wiedergabeansicht -> eigene Vollbildansicht -----
def service_module(tmp_path):
    install_kodi_stubs(tmp_path / "profile")
    import sys
    sys.modules.pop("resources.lib.service", None)
    return importlib.import_module("resources.lib.service")


def test_trigger_fires_only_on_entering_the_playback_view(tmp_path):
    t = service_module(tmp_path).Trigger()
    assert t.should_open(False, True, False) is False
    assert t.should_open(True, True, False) is True        # Player angeklickt / Sender gestartet
    assert t.should_open(True, True, False) is False       # bleibt sichtbar: nicht erneut (sonst oeffnet "Zurueck" sofort wieder)
    assert t.should_open(False, True, False) is False
    assert t.should_open(True, True, False) is True        # erneut angeklickt


def test_trigger_ignores_other_media_and_open_window(tmp_path):
    t = service_module(tmp_path).Trigger()
    assert t.should_open(True, False, False) is False      # fremde Musik
    t = service_module(tmp_path).Trigger()
    assert t.should_open(True, True, True) is False        # Fenster ist schon offen


def test_service_declared_in_addon_xml():
    root = ET.parse(ADDON / "addon.xml").getroot()
    ext = {e.get("point"): e.get("library") for e in root.iter("extension")}
    assert ext["xbmc.service"] == "service_main.py" and (ADDON / "service_main.py").exists()


def test_icon_and_fanart_declared_and_present():
    root = ET.parse(ADDON / "addon.xml").getroot()
    assets = {e.tag: e.text for e in root.find(".//assets")}
    assert assets == {"icon": "resources/icon.png", "fanart": "resources/fanart.png"}
    for rel in assets.values():
        assert (ADDON / rel).read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    assert (ADDON.parent / "repository.radio_on" / "icon.png").exists()


# ----- Senderliste: Netz-Erneuerung blockiert nie Plugin/Vollbild -----
def test_plugin_never_waits_for_network_refresh(tmp_path, monkeypatch):
    from resources.lib import source
    called = []
    monkeypatch.setattr(source, "collect", lambda: called.append(1) or [])
    install_kodi_stubs(tmp_path / "profile")
    import sys
    sys.modules.pop("resources.lib.app", None)
    app = importlib.import_module("resources.lib.app")
    assert len(app.load_stations()) == 58 and called == []   # ohne Netzabfrage sofort da
    app.load_stations(refresh=True)
    assert called == [1]                                     # nur der Dienst erneuert


def test_refresh_loop_survives_errors_and_repeats(tmp_path):
    svc = service_module(tmp_path)

    class M:
        def __init__(self): self.waits = []
        def waitForAbort(self, t):
            self.waits.append(t)
            return len(self.waits) > 3

    m, runs = M(), []

    def load():
        runs.append(1)
        raise OSError("offline")

    svc.refresh_loop(m, load)
    assert runs == [1, 1, 1] and m.waits == [svc.REFRESH_FIRST, svc.REFRESH_EVERY, svc.REFRESH_EVERY, svc.REFRESH_EVERY]


def test_station_file_with_bom_is_still_read(tmp_path):
    src = (ADDON / "resources" / "data" / "stations.json").read_text(encoding="utf-8")
    p = tmp_path / "stations.json"
    p.write_bytes(b"\xef\xbb\xbf" + src.encode("utf-8"))
    assert len(stations.read_json(str(p))) == 58


# ----- Kacheln -----
def test_tiles_window_fills_grid_selects_current_and_returns_choice(tmp_path):
    install_kodi_stubs(tmp_path / "profile")
    tiles = importlib.import_module("resources.lib.tiles")
    data = stations.sort_stations(json.loads((ADDON / "resources" / "data" / "stations.json").read_text(encoding="utf-8"))["stations"])
    w = tiles.StationsWindow()
    w.configure(data, data[4]["slug"], "Sender")
    w.onInit()
    grid = w.getControl(50)
    assert len(grid.items) == len(data) and grid.selected == 4 and w.focus == 50 and w.props["HeaderTitle"] == "Sender"
    w.onClick(9999)
    assert w.chosen is None
    grid.selected = 7
    started = []
    w.starter = started.append
    w.onClick(50)
    w.worker.join(2)
    assert w.chosen["slug"] == data[7]["slug"] and w.closed and started == [w.chosen]   # Sender startet, solange die Kacheln offen sind
    w.onClick(50)                                                                       # zweiter Klick waehrend/nach dem Start: ignoriert
    assert started == [w.chosen]


def test_flow_ok_opens_tiles_back_returns_to_fullscreen_and_back_leaves(tmp_path, monkeypatch):
    install_kodi_stubs(tmp_path / "profile")
    tiles = importlib.import_module("resources.lib.tiles")
    calls, answers, picks = [], iter([True, True, False]), iter([{"slug": "a"}, None])
    monkeypatch.setattr(tiles.fullscreen, "main", lambda args: calls.append(list(args)) or next(answers))
    monkeypatch.setattr(tiles, "pick", lambda: next(picks))
    tiles.main(["fullscreen", "x"])
    # Vollbild x -OK-> Auswahl a -> Vollbild a -OK-> Auswahl Zurueck -> Vollbild (selber Sender) -Zurueck-> Kodi
    assert calls == [["fullscreen", "x"], ["fullscreen", "a"], ["fullscreen"]]
    calls.clear()
    monkeypatch.setattr(tiles, "pick", lambda: None)
    tiles.main(["stations"])                  # aus Kodis Menue: Zurueck in der Auswahl = Kodi
    assert calls == []


def test_tile_skin_has_list_control_and_fonts():
    skin = (ADDON / "resources" / "skins" / "default" / "1080i")
    xml = (skin / "radio_stations.xml").read_text(encoding="utf-8")
    ET.fromstring(xml.split("?>", 1)[1])
    assert 'id="50"' in xml
    fonts = (skin / "Font.xml").read_text(encoding="utf-8")
    for name in re.findall(r"<font>(radio_\w+)</font>", xml):
        assert f"<name>{name}</name>" in fonts


def test_trigger_does_not_reopen_right_after_window_was_closed(tmp_path):
    t = service_module(tmp_path).Trigger()
    assert t.should_open(False, True, True, now=100.0) is False    # eigenes Fenster offen (Kodi-Ansicht dahinter nicht aktiv)
    assert t.should_open(True, True, False, now=101.0) is False    # "Zurueck": Kodi-Ansicht erscheint, Fenster gerade zu
    assert t.should_open(False, True, False, now=110.0) is False
    assert t.should_open(True, True, False, now=111.0) is True     # spaeter bewusst die Wiedergabeansicht geoeffnet


def test_wait_for_stream_waits_for_new_url_then_continues(tmp_path):
    fs = fullscreen_module(tmp_path)
    p = FakePlayer()
    p.file = "alt"
    seen = []

    class M(QuickMonitor):
        def waitForAbort(self, t=0):
            seen.append(t)
            if len(seen) == 3:
                p.file = "neu"
            return False
    assert fs.wait_for_stream(p, M(), "neu") is True and len(seen) == 3
    p.file = "alt"
    assert fs.wait_for_stream(p, QuickMonitor(), "neu", limit=1.0) is True   # Limit: es geht trotzdem weiter


def test_refused_window_waits_for_playback_before_retry(tmp_path):
    fs = fullscreen_module(tmp_path)
    p = FakePlayer()
    p.playing = False
    n = {"i": 0}

    class M(QuickMonitor):
        def waitForAbort(self, t=0):
            n["i"] += 1
            if n["i"] == 2:
                p.playing = True   # Player startet nach kurzer Pause (Senderwechsel)
            return False
    w = FlakyWindow(opens_on=2)
    assert fs.show_window(w, M(), p) is True and w.calls == 2


# ----- Auto-Update -----
def test_update_loop_checks_at_start_then_every_12h_and_respects_setting(tmp_path):
    sv = service_module(tmp_path)
    waits, calls = [], []

    class M:
        def waitForAbort(self, t=0):
            waits.append(t)
            return len(waits) > 3          # nach drei Runden beenden
    flags = iter([True, False, True])
    sv.update_loop(M(), enabled=lambda: next(flags), trigger=lambda: calls.append(1))
    assert waits[:3] == [sv.UPDATE_FIRST, sv.UPDATE_EVERY, sv.UPDATE_EVERY] and len(calls) == 2


def test_update_loop_survives_errors(tmp_path):
    sv = service_module(tmp_path)

    class M:
        n = 0
        def waitForAbort(self, t=0):
            M.n += 1
            return M.n > 2
    def boom():
        raise RuntimeError("kaputt")
    sv.update_loop(M(), enabled=lambda: True, trigger=boom)   # darf nicht abstuerzen


def test_closed_marker_and_trigger_quiet_after_tiles(tmp_path):
    fs = fullscreen_module(tmp_path)
    assert fs.seconds_since_closed() is None
    fs.mark_closed()
    assert 0 <= fs.seconds_since_closed() < 2
    t = service_module(tmp_path).Trigger()
    assert t.should_open(True, True, False, now=50.0, closed_ago=1.0) is False   # Senderauswahl gerade geschlossen: Kodi-Ansicht ignorieren
    t.should_open(False, True, False, now=51.0, closed_ago=2.0)
    assert t.should_open(True, True, False, now=60.0, closed_ago=60.0) is True


def test_leave_visualisation_presses_back_once_only_when_kodi_view_is_underneath(tmp_path, monkeypatch):
    calls = install_kodi_stubs(tmp_path / "profile")
    fullscreen = importlib.import_module("resources.lib.fullscreen")
    import xbmc
    monitor = xbmc.Monitor()
    monkeypatch.setattr(xbmc, "getCondVisibility", lambda c: True)
    calls["builtin"].clear()
    assert fullscreen.leave_visualisation(monitor) is True and calls["builtin"] == ["Action(Back)"]
    monkeypatch.setattr(xbmc, "getCondVisibility", lambda c: False)
    calls["builtin"].clear()
    assert fullscreen.leave_visualisation(monitor, wait=0.3) is False and calls["builtin"] == []
