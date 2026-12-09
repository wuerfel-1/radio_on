import pytest

from resources.lib import lookup, net, nowplaying
from resources.lib.cache import TrackCache


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(net, "musicbrainz_wait", lambda: None)


def fake_json(mapping):
    """net.get_json-Ersatz: erste passende Teil-URL liefert die Antwort."""
    def get_json(url, *a, **k):
        for part, data in mapping.items():
            if part in url:
                return data
        raise OSError("unerwartete URL " + url)
    return get_json


ITUNES = {"results": [
    {"artistName": "Sheryl Crow", "trackName": "The First Cut Is The Deepest", "collectionName": "The Very Best Of",
     "releaseDate": "2003-09-12T07:00:00Z", "artworkUrl100": "https://x/100x100bb.jpg", "trackTimeMillis": 239000},
    {"artistName": "Sheryl Crow", "trackName": "The First Cut Is The Deepest", "collectionName": "Original",
     "releaseDate": "1994-08-30T07:00:00Z", "artworkUrl100": "https://x/orig/100x100bb.jpg", "trackTimeMillis": 239000},
    {"artistName": "Rod Stewart", "trackName": "The First Cut Is The Deepest", "collectionName": "Other",
     "releaseDate": "1977-01-01T07:00:00Z", "artworkUrl100": "https://x/rod/100x100bb.jpg"},
]}


def test_itunes_prefers_earliest_original_and_upscales_cover(monkeypatch):
    monkeypatch.setattr(net, "get_json", fake_json({"itunes.apple.com": ITUNES}))
    monkeypatch.setattr(net, "image_ok", lambda url: True)
    r = lookup.find("Sheryl Crow", "The First Cut Is The Deepest", 239)
    assert r["date"] == "1994-08-30" and r["cover"] == "https://x/orig/600x600bb.jpg" and r["source"] == "itunes"


def test_cover_that_does_not_load_falls_to_next_candidate(monkeypatch):
    monkeypatch.setattr(net, "get_json", fake_json({"itunes.apple.com": ITUNES}))
    monkeypatch.setattr(net, "image_ok", lambda url: "orig" not in url)
    r = lookup.find("Sheryl Crow", "The First Cut Is The Deepest")
    assert r["cover"] == "https://x/600x600bb.jpg" and r["date"] == "1994-08-30"  # Datum vom Original, Bild vom naechsten


MB = {"recordings": [{
    "title": "Oh La La La", "length": 209000, "first-release-date": "1999-05-03",
    "artist-credit": [{"name": "2 Eivissa", "artist": {"name": "2 Eivissa"}}],
    "releases": [{"id": "rel-2", "title": "Later", "date": "2001-01-01"}, {"id": "rel-1", "title": "First", "date": "1999-05-03"}],
}]}


def test_falls_back_to_musicbrainz_with_cover_archive(monkeypatch):
    monkeypatch.setattr(net, "get_json", fake_json({"itunes.apple.com": {"results": []}, "musicbrainz.org": MB}))
    monkeypatch.setattr(net, "image_ok", lambda url: True)
    r = lookup.find("2 Eivissa", "Oh La La La", 209)
    assert r["source"] == "musicbrainz" and r["date"] == "1999-05-03"
    assert r["cover"] == "https://coverartarchive.org/release/rel-1/front-500"  # frueheste Veroeffentlichung


DEEZER = {"data": [{"title": "Photograph", "duration": 258, "artist": {"name": "Nickelback"},
                    "album": {"id": 77, "title": "All The Right Reasons", "cover_big": "https://cdn/1000x1000-000000-80-0-0.jpg"}}]}


def test_deezer_as_last_resort_loads_album_date(monkeypatch):
    monkeypatch.setattr(net, "get_json", fake_json({
        "itunes.apple.com": {"results": []}, "musicbrainz.org": {"recordings": []},
        "api.deezer.com/album/77": {"release_date": "2005-10-04"}, "api.deezer.com/search": DEEZER}))
    monkeypatch.setattr(net, "image_ok", lambda url: True)
    r = lookup.find("Nickelback", "Photograph")
    assert r["source"] == "deezer" and r["date"] == "2005-10-04" and r["cover"].startswith("https://cdn/")


def test_sources_can_be_switched_off(monkeypatch):
    seen = []
    monkeypatch.setattr(net, "get_json", lambda url, *a, **k: seen.append(url) or {"results": []})
    assert lookup.find("A", "B", 0, enabled=("itunes",)) is None
    assert seen and all("itunes" in u for u in seen)


def test_nothing_found_and_network_errors_give_none(monkeypatch):
    def boom(*a, **k):
        raise OSError("offline")
    monkeypatch.setattr(net, "get_json", boom)
    assert lookup.find("A", "B") is None
    assert lookup.find("", "") is None


def test_partial_results_merge_across_sources(monkeypatch):
    """iTunes-Treffer ohne ladbares Bild: Datum bleibt, Cover kommt von der naechsten Quelle."""
    monkeypatch.setattr(net, "get_json", fake_json({"itunes.apple.com": ITUNES, "musicbrainz.org": {"recordings": [{
        "title": "The First Cut Is The Deepest", "artist-credit": [{"name": "Sheryl Crow"}],
        "releases": [{"id": "rel-9", "date": "1994-08-30", "title": "Tuesday Night Music Club"}]}]}}))
    monkeypatch.setattr(net, "image_ok", lambda url: "coverartarchive" in url)
    r = lookup.find("Sheryl Crow", "The First Cut Is The Deepest")
    assert r["date"] == "1994-08-30" and r["cover"].endswith("rel-9/front-500")


# ----- Kette -----
STATION = {"slug": "0n-90s", "name": "0N 90s", "api": "https://api/0n-90s.json", "logo": "L", "stream": "S"}


def engine(tmp_path, json_result=None, icy=(), finder=None, json_error=False):
    def fetch(api):
        if json_error:
            raise OSError("offline")
        return json_result or {"artist": "", "title": "", "duration": ""}
    return nowplaying.NowPlaying(TrackCache(str(tmp_path / "c.json")), fetch_current=fetch, icy_providers=list(icy),
                                 finder=finder or (lambda a, t, d, s: None))


FOUND = {"cover": "https://is1-ssl.mzstatic.com/x/600x600bb.jpg", "date": "1994-08-30", "album": "A", "source": "itunes", "score": 1}


def test_json_source_wins_and_result_is_cached(tmp_path):
    calls = []
    eng = engine(tmp_path, {"artist": "2 Eivissa", "title": "Oh La La La", "duration": "03:29"},
                 icy=[lambda s: pytest.fail("ICY darf nicht gefragt werden")],
                 finder=lambda a, t, d, s: calls.append((a, t, d)) or FOUND)
    t = eng.current(STATION)
    assert (t.kind, t.artist, t.title, t.date, t.source) == ("track", "2 Eivissa", "Oh La La La", "1994-08-30", "json")
    assert t.background.endswith("60x60bb.jpg") and calls == [("2 Eivissa", "Oh La La La", 209)]
    eng.current(STATION)
    assert len(calls) == 1  # zweiter Aufruf kommt aus dem Cache


def test_failed_lookup_is_cached_too(tmp_path):
    calls = []
    eng = engine(tmp_path, {"artist": "A", "title": "B", "duration": ""}, finder=lambda *a: calls.append(1))
    t = eng.current(STATION)
    assert (t.kind, t.cover, t.date) == ("track", "", "") and eng.current(STATION).cover == "" and len(calls) == 1


def test_icy_used_when_json_fails_or_is_empty(tmp_path):
    prov = lambda s: ("", "Queen - We Will Rock You")
    for eng in (engine(tmp_path, json_error=True, icy=[prov], finder=lambda *a: FOUND),
                engine(tmp_path, {"artist": "", "title": "", "duration": ""}, icy=[prov], finder=lambda *a: FOUND)):
        t = eng.current(STATION)
        assert (t.artist, t.title, t.source) == ("Queen", "We Will Rock You", "icy")


def test_station_without_api_uses_icy_chain_in_order(tmp_path):
    edm = dict(STATION, slug="0n-edm", name="0N EDM", api="")
    eng = engine(tmp_path, icy=[lambda s: ("", "0N EDM"), lambda s: ("EDX", "Anthem")], finder=lambda *a: FOUND)
    t = eng.current(edm)  # erster Anbieter liefert nur den Sendernamen -> zaehlt nicht, zweiter liefert
    assert (t.artist, t.title) == ("EDX", "Anthem")


@pytest.mark.parametrize("artist,title", [
    ("", ""), ("0N 90s", "Jingle"), ("", "0 N - 90s"), ("0N Radio", "Das Beste der 90er"), ("x", "Nachrichten"),
])
def test_jingles_ads_and_station_names_show_only_station(tmp_path, artist, title):
    eng = engine(tmp_path, {"artist": artist, "title": title, "duration": ""}, finder=lambda *a: pytest.fail("keine Suche"))
    assert eng.current(STATION).kind == "station"


def test_title_without_artist_is_shown_but_not_searched(tmp_path):
    eng = engine(tmp_path, json_error=True, icy=[lambda s: ("", "Nur ein Text")], finder=lambda *a: pytest.fail("keine Suche"))
    t = eng.current(STATION)
    assert (t.kind, t.title, t.artist) == ("title", "Nur ein Text", "")


def test_everything_fails_gives_station(tmp_path):
    def boom(s):
        raise OSError
    assert engine(tmp_path, json_error=True, icy=[boom]).current(STATION).kind == "station"


def test_finder_exception_does_not_break_display(tmp_path):
    def bad(*a):
        raise RuntimeError("kaputt")
    t = engine(tmp_path, {"artist": "A", "title": "B", "duration": ""}, finder=bad).current(STATION)
    assert t.kind == "track" and t.cover == ""


@pytest.mark.parametrize("text,sec", [("03:29", 209), ("1:02:03", 3723), ("", 0), ("kaputt", 0)])
def test_duration_seconds(text, sec):
    assert nowplaying.duration_seconds(text) == sec


@pytest.mark.parametrize("artist,title", [("Werbung", "Spot"), ("", "Werbung"), ("Werbepause", "x"), ("0N", "AdBreak"), ("", "Advertisement")])
def test_ads_are_reported_as_ad(tmp_path, artist, title):
    eng = engine(tmp_path, {"artist": artist, "title": title, "duration": ""}, finder=lambda *a: pytest.fail("keine Suche"))
    assert eng.current(STATION).kind == "ad"


def test_ad_via_icy_and_real_song_with_ad_word_is_no_ad(tmp_path):
    eng = engine(tmp_path, json_error=True, icy=[lambda s: ("", "Werbung")], finder=lambda *a: pytest.fail("keine Suche"))
    assert eng.current(STATION).kind == "ad"
    assert not nowplaying_is_ad("Bad Company", "Ads Of Love")  # nur ganze Stichwort-Felder zaehlen


def nowplaying_is_ad(a, t):
    from resources.lib import nowplaying
    return nowplaying.is_ad(a, t)


def test_source_changes_are_logged_once_per_change(tmp_path):
    lines = []
    eng = engine(tmp_path, {"artist": "A", "title": "B", "duration": ""}, finder=lambda *a: FOUND)
    eng.log = lines.append
    eng.current(STATION); eng.current(STATION)
    assert len(lines) == 1 and "None -> music" in lines[0] and "('json', 'A', 'B')" in lines[0]
    eng.fetch_current = lambda api: {"artist": "", "title": "Werbung", "duration": ""}
    eng.current(STATION)
    assert len(lines) == 2 and "music -> ad" in lines[1]


# ----- vollstaendiges Datum statt nur Jahr -----
MB_YEAR_ONLY = {"recordings": [{
    "title": "Oh La La La", "length": 209000, "first-release-date": "1999",
    "artist-credit": [{"name": "2 Eivissa", "artist": {"name": "2 Eivissa"}}],
    "releases": [{"id": "rel-y", "title": "First", "date": "1999"}, {"id": "rel-d", "title": "Single", "date": "1999-05-03"}],
}]}


def test_musicbrainz_year_only_is_upgraded_to_full_date_of_same_year(monkeypatch):
    monkeypatch.setattr(net, "get_json", fake_json({"itunes.apple.com": {"results": []}, "musicbrainz.org": MB_YEAR_ONLY}))
    monkeypatch.setattr(net, "image_ok", lambda url: True)
    r = lookup.find("2 Eivissa", "Oh La La La", 209)
    assert r["date"] == "1999-05-03"


def test_year_only_from_one_source_upgraded_by_next_source_same_year(monkeypatch):
    mb = {"recordings": [{"title": "Photograph", "first-release-date": "2005", "artist-credit": [{"name": "Nickelback"}],
                          "releases": [{"id": "r1", "title": "All The Right Reasons", "date": "2005"}]}]}
    monkeypatch.setattr(net, "get_json", fake_json({
        "itunes.apple.com": {"results": []}, "musicbrainz.org": mb,
        "api.deezer.com/album/77": {"release_date": "2005-10-04"}, "api.deezer.com/search": DEEZER}))
    monkeypatch.setattr(net, "image_ok", lambda url: True)
    r = lookup.find("Nickelback", "Photograph")
    assert r["date"] == "2005-10-04" and r["source"] == "musicbrainz"


def test_full_date_of_other_year_does_not_replace_earlier_year(monkeypatch):
    mb = {"recordings": [{"title": "Photograph", "first-release-date": "2004", "artist-credit": [{"name": "Nickelback"}],
                          "releases": [{"id": "r1", "title": "Promo", "date": "2004"}]}]}
    monkeypatch.setattr(net, "get_json", fake_json({
        "itunes.apple.com": {"results": []}, "musicbrainz.org": mb,
        "api.deezer.com/album/77": {"release_date": "2005-10-04"}, "api.deezer.com/search": DEEZER}))
    monkeypatch.setattr(net, "image_ok", lambda url: True)
    assert lookup.find("Nickelback", "Photograph")["date"] == "2004"


def test_cache_retries_year_only_entries_after_ttl(tmp_path):
    from resources.lib import cache as cache_mod
    now = [1000.0]
    c = TrackCache(str(tmp_path / "c.json"), clock=lambda: now[0])
    c.put("A", "B", {"date": "1999", "cover": "x"})
    c.put("C", "D", {"date": "1999-05-03", "cover": "x"})
    assert c.get("A", "B") is not None
    now[0] += cache_mod.NEGATIVE_TTL + 1
    assert c.get("A", "B") is None and c.get("C", "D") is not None
