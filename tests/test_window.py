import importlib
import random

import pytest

from conftest import ADDON, FakePlayer, install_kodi_stubs
from resources.lib import nowplaying, session, stations


@pytest.fixture
def win(tmp_path):
    install_kodi_stubs(tmp_path / "profile")
    window = importlib.import_module("resources.lib.window")
    data = stations.read_json(str(ADDON / "resources" / "data" / "stations.json"))
    w = window.RadioWindow()
    w.configure(stations.sort_stations(data), "0n-90s", FakePlayer(), rng=random.Random(5))
    w._logo = w.getControl(100)
    w._apply_station()
    return w


def test_station_start_shows_logo_and_name(win):
    s = win.nav.current
    assert win.props["Title"] == s["name"] and win.props["Artist"] == "" and win.props["Date"] == ""
    assert win.props["CoverImage"] == s["logo"] == win.props["StationLogo"]
    assert win.props["BackgroundImage"] == ""


def test_remote_left_right_switch_station_and_play(win):
    start = win.nav.current["slug"]
    assert win.handle_action(2) == "next"  # rechts
    assert win.nav.current["slug"] != start
    url, item = win.player.played[-1]
    assert url == win.nav.current["stream"] and item.path == url
    assert win.props["StationLogo"] == win.nav.current["logo"]
    assert win.handle_action(1) == "previous" and win.nav.current["slug"] == start


def test_remote_up_down_change_volume_like_kodi(win, monkeypatch):
    import xbmc
    sent = []
    monkeypatch.setattr(xbmc, "executebuiltin", sent.append)
    assert win.handle_action(3) == "volume_up" and win.handle_action(4) == "volume_down"
    assert sent == ["Action(VolumeUp)", "Action(VolumeDown)"]


def test_remote_back_closes_but_keeps_playing(win):
    assert win.handle_action(92) == "close" and win.closed and win.player.stopped == 0


def test_remote_stop_stops_and_closes(win):
    assert win.handle_action(13) == "stop" and win.closed and win.player.stopped == 1


def test_remote_play_pause_is_left_to_kodi(win):
    assert win.handle_action(79) == "pause" and win.handle_action(229) == "pause" and win.player.paused == 0   # sonst doppelt umgeschaltet


def test_remote_info_and_menu_show_info_for_5_seconds(win):
    for action in (11, 117):
        win.props["ShowInfo"] = ""
        assert win.handle_action(action) == "info"
        assert win.props["ShowInfo"] == "1" and win.props["InfoLine"].startswith(win.nav.current["name"])
        assert 4.5 < win._info_until - __import__("time").monotonic() <= 5.0


def test_open_shows_key_hint(win):
    win.hint = "Tastenhinweis"
    win.onInit()
    assert win.props["InfoLine"] == "Tastenhinweis" and win.props["ShowInfo"] == "1"


def test_unknown_action_is_ignored(win):
    assert win.handle_action(999) is None


def test_logo_moves_to_other_corner_with_fade(win):
    before = win.corners.corner
    win._move_logo()
    assert win.corners.corner != before
    assert win._logo.pos == session.CORNERS[win.corners.corner] and win.props["LogoHidden"] == ""


class FakeEngine:
    def __init__(self, track=None, error=None):
        self.track, self.error, self.calls = track, error, []

    def current(self, station):
        self.calls.append(station["slug"])
        if self.error:
            raise self.error
        return self.track


def track(kind="track", artist="2 Eivissa", title="Oh La La La", date="1999-05-03", cover="C", background="B"):
    return nowplaying.Track(kind, artist, title, date, cover, background, "json")


def test_poll_shows_cover_text_date_and_blur_background(win):
    win.engine = FakeEngine(track())
    win._poll_busy = True
    win._poll_once(win.nav.current)
    assert (win.props["Title"], win.props["Artist"]) == ("Oh La La La", "2 Eivissa")
    assert win.props["Date"] == "03.05.1999" and win.props["CoverImage"] == "C" and win.props["BackgroundImage"] == "B"
    assert win.props["Changing"] == "" and not win._poll_busy


def test_poll_date_format_year_only(win):
    win.engine, win.date_mode = FakeEngine(track()), "year"
    win._poll_once(win.nav.current)
    assert win.props["Date"] == "1999"


def test_poll_without_cover_shows_station_logo_large(win):
    win.engine = FakeEngine(track(cover="", background="", date=""))
    win._poll_once(win.nav.current)
    assert win.props["CoverImage"] == win.nav.current["logo"] and win.props["BackgroundImage"] == "" and win.props["Date"] == ""


def test_poll_jingle_shows_only_logo_and_station_name(win):
    win.engine = FakeEngine(nowplaying.STATION_TRACK)
    win._poll_once(win.nav.current)
    assert win.props["Title"] == win.nav.current["name"] and win.props["Artist"] == "" and win.props["Date"] == ""


def test_poll_title_only_has_no_artist_or_date(win):
    win.engine = FakeEngine(track("title", artist="", date="", cover="", background=""))
    win._poll_once(win.nav.current)
    assert win.props["Title"] == "Oh La La La" and win.props["Artist"] == "" and win.props["CoverImage"] == win.nav.current["logo"]


def test_poll_error_keeps_display(win):
    win.engine = FakeEngine(error=OSError("offline"))
    win._poll_busy = True
    win._poll_once(win.nav.current)
    assert win.props["Title"] == win.nav.current["name"] and not win._poll_busy


def test_poll_result_for_old_station_is_dropped(win):
    old = win.nav.current
    win.engine = FakeEngine(track())
    win.nav.step(1)
    win._poll_once(old)
    assert win.props["Title"] != "Oh La La La"


def test_station_switch_polls_immediately_and_resets_display(win):
    win.engine = FakeEngine(track())
    win._poll_once(win.nav.current)
    win.handle_action(2)  # naechster Sender
    assert win._next_poll == 0.0 and win.props["Title"] == win.nav.current["name"] and win.props["Date"] == ""
    assert win.props["BackgroundImage"] == ""


def test_same_state_does_not_fade_again(win):
    win.engine = FakeEngine(track())
    win._poll_once(win.nav.current)
    changes = []
    orig = win.setProperty
    win.setProperty = lambda k, v: (changes.append(k), orig(k, v))
    win._poll_once(win.nav.current)
    assert "Changing" not in changes  # keine neue Ueberblendung ohne Aenderung


# ----- Anzeige-Verzoegerung: Stream hinkt den Titeldaten hinterher -----
def test_track_change_waits_for_display_delay(win, monkeypatch):
    from resources.lib import window as wmod
    now = [100.0]
    monkeypatch.setattr(wmod.time, "monotonic", lambda: now[0])
    win.cfg = win.cfg._replace(display_delay=15)
    win.engine = FakeEngine(track(title="Erstes"))
    win._poll_once(win.nav.current)
    assert win.props["Title"] == "Erstes"                 # erster Titel nach Sendersuche: sofort
    win.engine = FakeEngine(track(title="Zweites", cover="C2"))
    win._poll_once(win.nav.current)
    assert win.props["Title"] == "Erstes" and win.props["CoverImage"] == "C"   # noch nicht
    now[0] += 14
    win._flush_pending(now[0])
    assert win.props["Title"] == "Erstes"
    now[0] += 2
    win._flush_pending(now[0])
    assert win.props["Title"] == "Zweites" and win.props["CoverImage"] == "C2"


def test_delay_zero_changes_immediately_and_station_switch_clears_pending(win, monkeypatch):
    win.engine = FakeEngine(track(title="Erstes"))
    win._poll_once(win.nav.current)
    win.cfg = win.cfg._replace(display_delay=15)
    win.engine = FakeEngine(track(title="Zweites"))
    win._poll_once(win.nav.current)
    assert win._pending is not None
    win.handle_action(2)                                   # Senderwechsel verwirft den wartenden Wechsel
    assert win._pending is None and win._fresh
    win.cfg = win.cfg._replace(display_delay=0)
    win.engine = FakeEngine(track(title="Drittes"))
    win._poll_once(win.nav.current)
    assert win.props["Title"] == "Drittes"


def test_ad_shows_logo_and_werbung(win):
    win.engine = FakeEngine(nowplaying.AD_TRACK)
    win._poll_once(win.nav.current)
    assert win.props["Title"] == "Werbung" and win.props["Artist"] == "" and win.props["CoverImage"] == win.nav.current["logo"]


def test_closed_window_gives_no_more_heartbeat(win):
    import xbmcgui
    home = xbmcgui.Window(10000)
    win._beat()
    assert home.getProperty("0nradio.window")
    win.handle_action(92)                      # Zurueck: Fenster schliesst
    home.clearProperty("0nradio.window")       # wie fullscreen.main nach doModal()
    win._beat()                                # Nachzuegler aus dem Hintergrundtakt
    assert home.getProperty("0nradio.window") == ""


def test_stop_ends_heartbeat_and_loop_stops_when_window_gone(win, monkeypatch):
    import xbmc, xbmcgui
    win.stop()
    xbmcgui.Window(10000).clearProperty("0nradio.window")
    win._beat()
    assert xbmcgui.Window(10000).getProperty("0nradio.window") == ""
    # Fenster wird nicht mehr als aktiv gemeldet: Takt beendet sich nach 3 Durchlaeufen von selbst
    win._stop.clear()
    win._win_id = 13000
    monkeypatch.setattr(xbmc, "getCondVisibility", lambda c: False)
    win._monitor.waitForAbort = lambda t=0: False
    win._loop()
    assert win._stop.is_set() and xbmcgui.Window(10000).getProperty("0nradio.window") == ""


def test_ok_asks_for_station_selection_but_back_and_stop_do_not(win):
    assert win.want_stations is False
    win.handle_action(13)                      # Stop: Wiedergabe beendet, keine Auswahl
    assert win.want_stations is False
    win.handle_action(92)                      # Zurueck: Fenster zu, Kodi darunter
    assert win.want_stations is False
    assert win.handle_action(7) == "stations" and win.want_stations is True and win.closed   # OK: Senderauswahl


def test_media_skip_keys_switch_station(win):
    start = win.nav.current["slug"]
    assert win.handle_action(14) == "next" and win.nav.current["slug"] != start
    assert win.handle_action(15) == "previous" and win.nav.current["slug"] == start


def test_back_waits_for_running_heartbeat_so_guard_cannot_come_back(win):
    """Zurueck waehrend eines Lebenszeichens: danach darf keins mehr die Doppelstart-Sperre neu setzen
    (sonst oeffnet der naechste Senderstart bis zu 10 s lang kein Vollbild)."""
    import threading
    import xbmcgui
    window = importlib.import_module("resources.lib.window")
    home = xbmcgui.Window(10000)
    entered, release = threading.Event(), threading.Event()
    real_set = home.__class__.setProperty

    def slow_set(self, k, v):           # Lebenszeichen haengt mitten im Setzen
        entered.set()
        release.wait(2)
        real_set(self, k, v)
    home.__class__.setProperty = slow_set
    try:
        beat = threading.Thread(target=win._beat)
        beat.start()
        assert entered.wait(2)
        closer = threading.Thread(target=win.handle_action, args=(xbmcgui.ACTION_NAV_BACK,))
        closer.start()
        closer.join(0.2)
        assert closer.is_alive()        # Zurueck wartet, bis das laufende Lebenszeichen fertig ist
        release.set()
        beat.join(2)
        closer.join(2)
    finally:
        home.__class__.setProperty = real_set
    home.clearProperty(window.GUARD_PROPERTY)   # wie fullscreen.main() nach dem Schliessen
    win._beat()                                  # ein spaeterer Takt darf die Sperre nicht neu setzen
    assert home.getProperty(window.GUARD_PROPERTY) == ""
