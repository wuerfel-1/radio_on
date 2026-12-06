import json
import os
import time

from resources.lib import source, stations

HTML = """
<div class='tile'><a href='#' data-stream='https://www.0nradio.com/now_playing/0n-90s.json' data-img='/images/stationen/thumb2/0-n-90s-2-1.jpg' class='play'>
<div class='tile-content'><img width='220' height='120' src='/x.jpg' alt='- 0 N - 90s'/></div></a></div>
<div class='tile'><a href='#' data-stream='https://www.0nradio.com/now_playing/burnfm.json' data-img='/images/stationen/thumb2/burnfm-63-1.jpg' class='play'>
<div class='tile-content'><img src='/y.jpg' alt='BurnFM'/></div></a></div>
"""


def test_parse_homepage_and_names():
    tiles = source.parse_homepage(HTML)
    assert [t[2] for t in tiles] == ["0N 90s", "BurnFM"]
    assert source.slug_from_api(tiles[0][0]) == "0n-90s"


def test_decode_falls_back_to_latin1():
    raw = '{"t":"Bernd Clüver"}'.encode("latin-1")
    assert "Clüver" in source.decode(raw)
    assert "Clüver" in source.decode(raw.decode("latin-1").encode("utf-8"))


def test_make_station_derives_fallback_only_when_possible():
    tile = ("https://www.0nradio.com/now_playing/0n-90s.json", "/img/a.jpg", "0N 90s")
    s = source.make_station(tile, {"mp3SSL": "https://h/0n-90s_web.mp3"})
    assert s["fallback"] == "https://h/0n-90s.mp3" and s["logo"] == "https://www.0nradio.com/img/a.jpg"
    assert source.make_station(tile, {"mp3SSL": "https://h/other.mp3"})["fallback"] == ""


def test_unknown_genre_stays_empty():
    tile = ("https://www.0nradio.com/now_playing/0n-gay.json", "/i.jpg", "0N Gay")
    assert source.make_station(tile, {"mp3": "http://h/a.mp3"})["genre"] == ""


def mk(slug, name):
    return {"slug": slug, "name": name, "stream": "s", "logo": "l"}


def test_sort_main_then_decades_then_alphabetical():
    items = [mk("0n-jazz", "0N Jazz"), mk("0n-2010s", "0N 2010s"), mk("0n-blues", "0N Blues"),
             mk("0n-radio", "0N Radio"), mk("0n-50s", "0N 50s"), mk("0n-90s", "0N 90s"), mk("0n-edm", "0N EDM")]
    got = [s["slug"] for s in stations.sort_stations(items)]
    assert got == ["0n-radio", "0n-50s", "0n-90s", "0n-2010s", "0n-blues", "0n-edm", "0n-jazz"]


def test_bundled_file_is_complete_and_sorted():
    path = os.path.join(os.path.dirname(source.__file__), "..", "data", "stations.json")
    data = stations.read_json(path)
    assert data and len(data) == 58
    assert [s["slug"] for s in data] == [s["slug"] for s in stations.sort_stations(data)]
    assert "0n-edm" in {s["slug"] for s in data}
    assert all(s["stream"].startswith("https://") and "600x600" in s["logo"] or "burnfm" in s["logo"] for s in data)


def test_load_uses_bundled_when_collector_fails(tmp_path):
    bundled = tmp_path / "b.json"
    stations.write_json(str(bundled), [mk("0n-radio", "0N Radio")])
    cache = tmp_path / "p" / "c.json"

    def boom():
        raise OSError("offline")

    got = stations.load(str(bundled), str(cache), collector=boom)
    assert [s["slug"] for s in got] == ["0n-radio"]


def test_load_refresh_merges_and_keeps_missing_station(tmp_path):
    bundled = tmp_path / "b.json"
    old = [dict(mk("0n-radio", "0N Radio"), logo="https://x/logos/0n-radio_600x600.jpg"), mk("0n-jazz", "0N Jazz")]
    stations.write_json(str(bundled), old)
    cache = tmp_path / "c.json"
    fresh = [dict(mk("0n-radio", "0N Radio NEU"), logo="https://x/thumb.jpg")]
    got = stations.load(str(bundled), str(cache), collector=lambda: fresh)
    by = {s["slug"]: s for s in got}
    assert by["0n-radio"]["name"] == "0N Radio NEU"
    assert by["0n-radio"]["logo"].endswith("600x600.jpg")  # geprueftes Logo bleibt
    assert "0n-jazz" in by                                   # fehlender Kanal bleibt erhalten
    assert stations.read_json(str(cache))


def test_load_does_not_refresh_within_24h(tmp_path):
    bundled = tmp_path / "b.json"
    stations.write_json(str(bundled), [mk("0n-radio", "0N Radio")])
    cache = tmp_path / "c.json"
    stations.write_json(str(cache), [mk("0n-radio", "0N Radio"), mk("0n-jazz", "0N Jazz")])
    called = []
    got = stations.load(str(bundled), str(cache), collector=lambda: called.append(1) or [])
    assert not called and len(got) == 2


def test_load_refreshes_after_24h(tmp_path):
    bundled = tmp_path / "b.json"
    stations.write_json(str(bundled), [mk("0n-radio", "0N Radio")])
    cache = tmp_path / "c.json"
    stations.write_json(str(cache), [mk("0n-radio", "0N Radio")])
    old = time.time() - 2 * 24 * 3600
    os.utime(cache, (old, old))
    called = []
    stations.load(str(bundled), str(cache), collector=lambda: called.append(1) or [mk("0n-radio", "0N Radio")])
    assert called


def test_broken_cache_falls_back(tmp_path):
    bundled = tmp_path / "b.json"
    stations.write_json(str(bundled), [mk("0n-radio", "0N Radio")])
    cache = tmp_path / "c.json"
    cache.write_text("{kaputt", encoding="utf-8")
    assert [s["slug"] for s in stations.load(str(bundled), str(cache), refresh=False)] == ["0n-radio"]
