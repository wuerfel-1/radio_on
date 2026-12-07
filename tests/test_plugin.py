import importlib
from urllib.parse import parse_qs, urlparse

from conftest import install_kodi_stubs


def run_plugin(tmp_path, monkeypatch, query="", settings=None):
    from resources.lib import source
    monkeypatch.setattr(source, "collect", lambda: (_ for _ in ()).throw(OSError("offline")))  # kein Netz im Test
    calls = install_kodi_stubs(tmp_path / "profile", {"menu_view": 1, **(settings or {})})  # Listenansicht, wenn nicht anders verlangt
    plugin = importlib.import_module("resources.lib.plugin")  # frisch, mit den Stubs dieses Tests
    plugin.run(["plugin://plugin.audio.0nradio/", "7", query])
    return calls


def test_main_page_lists_all_stations_flat(tmp_path, monkeypatch):
    calls = run_plugin(tmp_path, monkeypatch)
    assert len(calls["dirs"]) == 58
    assert all(not folder for _, _, folder in calls["dirs"])  # keine Unterordner
    assert calls["ended"] == [7]


def test_order_logo_and_genre(tmp_path, monkeypatch):
    calls = run_plugin(tmp_path, monkeypatch)
    items = [i for _, i, _ in calls["dirs"]]
    assert [i.label for i in items[:3]] == ["0N Radio", "0N 50s", "0N 60s"]
    first = items[0]
    assert first.art["thumb"] == first.art["icon"] and first.art["thumb"].startswith("https://")
    assert first.label2 == "Hauptprogramm" and first.tag.data["comment"] == "Hauptprogramm"
    assert first.props["IsPlayable"] == "true"


def test_urls_are_favourite_friendly(tmp_path, monkeypatch):
    url = run_plugin(tmp_path, monkeypatch)["dirs"][0][0]
    q = parse_qs(urlparse(url).query)
    assert q == {"action": ["play"], "slug": ["0n-radio"]}


def test_play_resolves_stream(tmp_path, monkeypatch):
    calls = run_plugin(tmp_path, monkeypatch, "?action=play&slug=0n-edm")
    ok, item = calls["resolved"][0]
    assert ok and item.path == "https://0n-edm.radionetz.de/0n-edm.mp3"
    assert item.content_lookup is False
    assert calls["builtin"] == ["RunScript(plugin.audio.0nradio,fullscreen,0n-edm)"]  # Vollbild startet


def test_play_unknown_slug_fails_cleanly(tmp_path, monkeypatch):
    ok, _ = run_plugin(tmp_path, monkeypatch, "?action=play&slug=gibt-es-nicht")["resolved"][0]
    assert ok is False


def test_station_has_fullscreen_context_entry(tmp_path, monkeypatch):
    item = run_plugin(tmp_path, monkeypatch)["dirs"][0][1]
    assert item.context == [("Vollbild öffnen", "RunScript(plugin.audio.0nradio,fullscreen,0n-radio)")]


def test_tiles_view_opens_tile_window_instead_of_list(tmp_path, monkeypatch):
    calls = run_plugin(tmp_path, monkeypatch, settings={"menu_view": 0})
    assert calls["dirs"] == [] and calls["ended"] == [] and calls["cancelled"] == [7]
    assert calls["builtin"] == ["RunScript(plugin.audio.0nradio,stations)"]


def test_default_menu_is_tiles(tmp_path, monkeypatch):
    from resources.lib import config
    assert config.DEFAULTS.menu_view == "tiles"
