import random
import xml.etree.ElementTree as ET
from pathlib import Path

from resources.lib import session

SKIN = Path(__file__).resolve().parent.parent / "plugin.audio.0nradio" / "resources" / "skins" / "default"


# ---- Ecken-Logik ----
def test_corner_never_repeats():
    rng = random.Random(42)
    cur = "tl"
    for _ in range(2000):
        nxt = session.next_corner(cur, rng)
        assert nxt != cur and nxt in session.CORNERS
        cur = nxt


def test_all_corners_are_reachable():
    rng = random.Random(1)
    seen, cur = set(), "tl"
    for _ in range(200):
        cur = session.next_corner(cur, rng)
        seen.add(cur)
    assert seen == {"tr", "bl", "br", "tl"}


def test_interval_between_100_and_140_seconds():
    rng = random.Random(7)
    values = [session.next_interval(rng) for _ in range(2000)]
    assert 100 <= min(values) and max(values) <= 140
    assert max(values) - min(values) > 30  # wirklich zufaellig verteilt


def test_scheduler_due_and_advance():
    now = [1000.0]
    sch = session.CornerScheduler(rng=random.Random(3), clock=lambda: now[0], start="tl")
    assert not sch.due()
    now[0] += 141
    assert sch.due()
    old = sch.corner
    new = sch.advance()
    assert new != old and sch.position == session.CORNERS[new] and not sch.due()


# ---- Geometrie ----
def test_zones_do_not_overlap_and_keep_margin():
    center = session.CENTER
    for name in session.CORNERS:
        rect = session.corner_rect(name)
        assert not session.overlaps(rect, center), name
        x, y, w, h = rect
        assert x >= session.MARGIN and y >= session.MARGIN
        assert x + w <= session.SCREEN_W - session.MARGIN and y + h <= session.SCREEN_H - session.MARGIN
    rects = [session.corner_rect(n) for n in session.CORNERS]
    assert not any(session.overlaps(a, b) for i, a in enumerate(rects) for b in rects[i + 1:])


# ---- Senderwahl ----
def test_station_nav_wraps_and_selects():
    stations = [{"slug": s} for s in ("a", "b", "c")]
    nav = session.StationNav(stations, "a")
    assert nav.step(-1)["slug"] == "c" and nav.step(+1)["slug"] == "a"
    assert nav.select("b") and nav.current["slug"] == "b" and not nav.select("zzz")


def test_station_for_url_matches_stream_and_fallback():
    stations = [{"slug": "a", "stream": "https://h/a_web.mp3", "fallback": "https://h/a.mp3"}]
    assert session.station_for_url(stations, "https://h/a.mp3?x=1")["slug"] == "a"
    assert session.station_for_url(stations, "https://h/other.mp3") is None


# ---- Skin-XML ----
def controls(root):
    for c in root.iter("control"):
        def num(tag):
            e = c.find(tag)
            return int(e.text) if e is not None and e.text else None
        yield c, (num("left"), num("top"), num("width"), num("height"))


def test_skin_texts_and_cover_stay_inside_center_zone():
    root = ET.parse(SKIN / "1080i" / "radio_fullscreen.xml").getroot()
    cx, cy, cw, ch = session.CENTER
    checked = 0
    for c, (x, y, w, h) in controls(root):
        if c.get("type") in ("textbox", "label") or c.find("texture") is not None and "CoverImage" in (c.find("texture").text or ""):
            assert cx <= x and x + w <= cx + cw and cy <= y and y + h <= cy + ch, (c.get("type"), x, y, w, h)
            checked += 1
    assert checked == 5  # Cover, Titel, Interpret, Datum, Info-Zeile


def test_skin_logo_starts_in_a_corner_and_info_fits():
    root = ET.parse(SKIN / "1080i" / "radio_fullscreen.xml").getroot()
    logo = next(r for c, r in controls(root) if c.get("id") == "100")
    assert logo[:2] in session.CORNERS.values() and logo[2:] == (session.LOGO_SIZE, session.LOGO_SIZE)


def test_skin_vertical_order_cover_title_artist_date():
    root = ET.parse(SKIN / "1080i" / "radio_fullscreen.xml").getroot()
    tops = [r[1] for c, r in controls(root) if c.get("type") in ("textbox", "label") and r[1] < 900]
    assert tops == sorted(tops) and len(tops) == 3
    cover_top = next(r[1] for c, r in controls(root) if c.find("texture") is not None and "CoverImage" in (c.find("texture").text or ""))
    assert cover_top < tops[0]


def test_skin_references_existing_media_and_fonts():
    root = ET.parse(SKIN / "1080i" / "radio_fullscreen.xml").getroot()
    media = {p.name for p in (SKIN / "media").iterdir()}
    for tex in root.iter("texture"):
        text = (tex.text or "").strip()
        if text and "$INFO" not in text:
            assert text in media, text
        diffuse = tex.get("diffuse")
        if diffuse:
            assert diffuse in media, diffuse
    fonts = {f.findtext("name") for f in ET.parse(SKIN / "1080i" / "Font.xml").getroot().iter("font")}
    used = {e.text for e in root.iter("font")}
    assert used and used <= fonts
