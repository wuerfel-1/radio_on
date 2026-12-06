import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from resources.lib import icy
from resources.lib.cache import NEGATIVE_TTL, TrackCache, make_key


def icy_block(text, encoding="utf-8"):
    raw = f"StreamTitle='{text}';".encode(encoding)
    pad = (-len(raw)) % 16
    return bytes([(len(raw) + pad) // 16]) + raw + b"\0" * pad


@pytest.mark.parametrize("raw,expected", [
    (b"StreamTitle='2 Eivissa - Oh La La La ';\0\0", "2 Eivissa - Oh La La La"),
    (b"StreamTitle='';", ""),
    (b"StreamTitle='Don't Stop - Me Now';\0", "Don't Stop - Me Now"),   # Apostroph im Titel
    ("StreamTitle='Bernd Clüver - Prinz';".encode("latin-1"), "Bernd Clüver - Prinz"),
    (b"", ""),
])
def test_parse_block(raw, expected):
    assert icy.parse_block(raw) == expected


def test_split_artist_title():
    assert icy.split_artist_title("A - B - C") == ("A", "B - C")
    assert icy.split_artist_title("Nur Text") == ("", "Nur Text")
    assert icy.split_artist_title("A – B") == ("A", "B")


class IcyHandler(BaseHTTPRequestHandler):
    metaint = 16
    blocks = [icy_block("Queen - We Will Rock You")]

    def do_GET(self):
        self.send_response(200)
        self.send_header("icy-metaint", str(self.metaint))
        self.end_headers()
        for block in self.blocks:
            self.wfile.write(b"\x01" * self.metaint + block)

    def log_message(self, *a):
        pass


@pytest.fixture
def icy_server():
    srv = HTTPServer(("127.0.0.1", 0), IcyHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/stream"
    srv.shutdown()


def test_read_stream_title_from_live_icy_server(icy_server):
    assert icy.read_stream_title(icy_server) == "Queen - We Will Rock You"


def test_read_stream_title_skips_empty_first_block(icy_server, monkeypatch):
    monkeypatch.setattr(IcyHandler, "blocks", [b"\x00", icy_block("A - B")])
    assert icy.read_stream_title(icy_server) == "A - B"


def test_read_stream_title_unreachable_returns_empty():
    assert icy.read_stream_title("http://127.0.0.1:9/none", timeout=1) == ""


# ----- Cache -----
def test_key_is_case_accent_and_bracket_insensitive():
    assert make_key("Céline DION", "Think Twice (Radio Edit)") == make_key("celine dion", "think twice")


def test_cache_roundtrip_and_persistence(tmp_path):
    path = str(tmp_path / "p" / "cache.json")
    c = TrackCache(path)
    assert c.get("A", "B") is None
    c.put("A", "B", {"cover": "x", "date": "2000-01-01", "album": "", "source": "itunes", "score": 1})
    assert TrackCache(path).get("a", "b")["cover"] == "x"  # neu geladen aus der Datei


def test_cache_keeps_at_most_limit_dropping_oldest(tmp_path):
    clock = [1000]
    c = TrackCache(str(tmp_path / "c.json"), limit=3, clock=lambda: clock[0])
    for i in range(5):
        clock[0] += 1
        c.put("Artist", f"Song {i}", {"cover": str(i)})
    assert len(c.data) == 3
    assert c.get("Artist", "Song 0") is None and c.get("Artist", "Song 1") is None
    assert c.get("Artist", "Song 4")["cover"] == "4"


def test_cache_put_again_moves_entry_to_newest(tmp_path):
    c = TrackCache(str(tmp_path / "c.json"), limit=2)
    c.put("A", "1", {"cover": "1"})
    c.put("A", "2", {"cover": "2"})
    c.put("A", "1", {"cover": "1b"})  # 1 ist jetzt der juengste
    c.put("A", "3", {"cover": "3"})
    assert c.get("A", "2") is None and c.get("A", "1")["cover"] == "1b"


def test_cache_negative_entries_expire(tmp_path):
    clock = [0]
    c = TrackCache(str(tmp_path / "c.json"), clock=lambda: clock[0])
    c.put("A", "B", None)
    assert c.get("A", "B")["found"] is False
    clock[0] = NEGATIVE_TTL + 1
    assert c.get("A", "B") is None  # darf erneut gesucht werden


def test_cache_survives_corrupt_file_and_unwritable_path(tmp_path):
    bad = tmp_path / "c.json"
    bad.write_text("{kaputt", encoding="utf-8")
    c = TrackCache(str(bad))
    assert c.data == {}
    blocked = tmp_path / "file"
    blocked.write_text("x", encoding="utf-8")
    TrackCache(str(blocked / "sub" / "c.json")).put("A", "B", None)  # Speichern schlaegt fehl, aber ohne Ausnahme
