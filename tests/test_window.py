import importlib
import random

import pytest

from conftest import ADDON, FakePlayer, install_kodi_stubs
from resources.lib import session, source, stations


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


def test_remote_up_down_switch_station_and_play(win):
    start = win.nav.current["slug"]
    assert win.handle_action(4) == "next"  # unten
    assert win.nav.current["slug"] != start
    url, item = win.player.played[-1]
    assert url == win.nav.current["stream"] and item.path == url
    assert win.props["StationLogo"] == win.nav.current["logo"]
    assert win.handle_action(3) == "previous" and win.nav.current["slug"] == start


def test_remote_back_closes_but_keeps_playing(win):
    assert win.handle_action(92) == "close" and win.closed and win.player.stopped == 0


def test_remote_stop_stops_and_closes(win):
    assert win.handle_action(13) == "stop" and win.closed and win.player.stopped == 1


def test_remote_play_pause_toggles(win):
    assert win.handle_action(79) == "pause" and win.handle_action(229) == "pause" and win.player.paused == 2


def test_remote_ok_shows_info_for_5_seconds(win):
    assert win.handle_action(7) == "info"
    assert win.props["ShowInfo"] == "1" and win.props["InfoLine"].startswith(win.nav.current["name"])
    assert 4.5 < win._info_until - __import__("time").monotonic() <= 5.0


def test_unknown_action_is_ignored(win):
    assert win.handle_action(999) is None


def test_logo_moves_to_other_corner_with_fade(win):
    before = win.corners.corner
    win._move_logo()
    assert win.corners.corner != before
    assert win._logo.pos == session.CORNERS[win.corners.corner] and win.props["LogoHidden"] == ""


def test_poll_shows_track_text_with_station_logo_as_cover(win, monkeypatch):
    monkeypatch.setattr(source, "fetch_now_playing", lambda api: ("2 Eivissa", "Oh La La La"))
    win._poll_busy = True
    win._poll_once(win.nav.current)
    assert (win.props["Title"], win.props["Artist"]) == ("Oh La La La", "2 Eivissa")
    assert win.props["CoverImage"] == win.nav.current["logo"] and not win._poll_busy
    assert win.props["Changing"] == ""  # Ausblenden wieder aufgehoben


def test_poll_empty_title_falls_back_to_station(win, monkeypatch):
    monkeypatch.setattr(source, "fetch_now_playing", lambda api: ("", ""))
    win._poll_once(win.nav.current)
    assert win.props["Title"] == win.nav.current["name"] and win.props["Artist"] == ""


def test_poll_error_keeps_display(win, monkeypatch):
    def boom(api):
        raise OSError("offline")
    monkeypatch.setattr(source, "fetch_now_playing", boom)
    win._poll_busy = True
    win._poll_once(win.nav.current)
    assert win.props["Title"] == win.nav.current["name"] and not win._poll_busy


def test_poll_result_for_old_station_is_dropped(win, monkeypatch):
    old = win.nav.current
    monkeypatch.setattr(source, "fetch_now_playing", lambda api: ("A", "B"))
    win.nav.step(1)
    win._poll_once(old)
    assert win.props["Title"] != "B"


def test_station_without_api_stays_on_logo(win, monkeypatch):
    edm = next(s for s in win.nav.stations if s["slug"] == "0n-edm")
    win.nav.select("0n-edm")
    monkeypatch.setattr(source, "fetch_now_playing", lambda api: pytest.fail("darf nicht abgefragt werden"))
    win._poll_once(edm)
    assert win.props["Title"] != "" and win.nav.current["slug"] == "0n-edm"
