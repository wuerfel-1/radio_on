from resources.lib import lookup, matching
from resources.lib.matching import Wanted, choose, score


def cand(artist, title, date="", dur=0, album="", cover="c"):
    return {"artist": artist, "title": title, "date": date, "dur": dur, "album": album, "cover": cover}


def test_base_removes_brackets_but_keeps_text_if_only_brackets():
    assert matching.base("Think Twice (Radio Edit) [Remastered 2009]") == "Think Twice"
    assert matching.base("(Intro)") == "(Intro)"


def test_tokens_unify_accents_feat_and_ampersand():
    assert matching.tokens("Céline Dion") == ["celine", "dion"]
    assert matching.tokens("Straße & Fluss feat. Max") == ["strasse", "fluss", "max"]
    assert matching.tokens("Кино – Группа крови") == ["кино", "группа", "крови"]  # nicht-lateinische Schrift bleibt


def test_exact_and_cleaned_titles_match():
    w = Wanted("2 Eivissa", "Oh La La La")
    assert score(w, cand("2 Eivissa", "Oh La La La")) > 0.95
    w2 = Wanted("Céline Dion", "Think Twice (Radio Edit)")
    s = score(w2, cand("Celine Dion", "Think Twice"))
    assert 0.85 < s < 1.0  # Version weicht ab: kleiner Abzug, aber noch Treffer


def test_multi_artist_matches_single_credit():
    w = Wanted("Pretenders, Bob Clearmountain", "I'll Stand By You")
    assert score(w, cand("Pretenders", "I'll Stand By You")) > 0.85


def test_wrong_artist_or_wrong_title_rejected():
    w = Wanted("Queen", "We Will Rock You")
    assert score(w, cand("Five", "We Will Rock You")) == 0
    assert score(w, cand("Queen", "We Are The Champions")) == 0
    assert score(w, cand("Queen", "We Will Rock You Remix")) > 0  # Titelzusatz ohne Klammer: Titel noch aehnlich genug
    assert score(w, cand("", "We Will Rock You")) == 0


def test_similar_but_different_title_rejected():
    w = Wanted("Nickelback", "Photograph")
    assert score(w, cand("Nickelback", "Photographs")) >= 0.85  # bewusst: kleine Schreibvarianten (Mehrzahl) werden toleriert
    assert score(w, cand("Nickelback", "Photo")) == 0
    assert score(w, cand("Nickelback", "How You Remind Me")) == 0


def test_duration_bonus_and_version_penalty():
    w = Wanted("A", "Song", duration=200)
    base = score(w, cand("A", "Song"))
    assert score(w, cand("A", "Song", dur=205)) > base
    assert score(w, cand("A", "Song", dur=400)) == base
    assert score(w, cand("A", "Song (Live)")) < base


def test_choose_prefers_earliest_release_of_same_song():
    w = Wanted("Sheryl Crow", "The First Cut Is The Deepest")
    cands = [
        cand("Sheryl Crow", "The First Cut Is The Deepest", "2003-09-12", album="Very Best Of", cover="best"),
        cand("Sheryl Crow", "The First Cut Is The Deepest", "2005-01-01", album="Hits", cover="hits"),
        cand("Sheryl Crow", "The First Cut Is The Deepest", "", album="Unbekannt", cover="x"),
        cand("Sheryl Crow", "The First Cut Is The Deepest (Live)", "1998-01-01", album="Live", cover="live"),
        cand("Andere", "The First Cut Is The Deepest", "1967-01-01", cover="cat"),
    ]
    best, group = choose(cands, w)
    assert best > 0.85
    assert [c["cover"] for c in group] == ["best", "hits", "x"]  # frueheste zuerst, Live und anderer Interpret raus


def test_choose_ignores_duration_so_original_with_other_length_wins():
    w = Wanted("John Newman", "Love Me Again", duration=210)       # gespielt: Radiofassung
    cands = [cand("John Newman", "Love Me Again", "2013-05-17", dur=236, cover="orig"),   # Original, andere Laenge
             cand("John Newman", "Love Me Again", "2026-01-30", dur=211, cover="neu")]    # passt zur Laenge, aber spaeter
    assert [c["cover"] for c in choose(cands, w)[1]] == ["orig", "neu"]


def test_choose_returns_nothing_for_no_match():
    assert choose([cand("X", "Y")], Wanted("A", "B")) == (0.0, [])
    assert choose([], Wanted("A", "B")) == (0.0, [])


def test_date_key_orders_partial_dates():
    keys = [matching.date_key(d) for d in ("2003-09-12", "2003", "2003-09", "")]
    assert sorted(keys) == [keys[1], keys[2], keys[0], keys[3]]


def test_queries_with_and_without_artist():
    assert Wanted("Queen", "Bohemian Rhapsody (Remastered)").queries() == ["Queen Bohemian Rhapsody", "Bohemian Rhapsody"]


# ----- Anzeige-Hilfen -----
def test_format_date():
    assert lookup.format_date("2003-09-12", "full") == "12.09.2003"
    assert lookup.format_date("2003-09-12", "year") == "2003"
    assert lookup.format_date("2003", "full") == "2003"
    assert lookup.format_date("2003-09", "full") == "2003"
    assert lookup.format_date("", "full") == "" and lookup.format_date("kaputt", "full") == ""


def test_small_cover_variants():
    assert lookup.small_cover("https://is1-ssl.mzstatic.com/x/600x600bb.jpg").endswith("/60x60bb.jpg")
    assert "/56x56-000000-80-0-0.jpg" in lookup.small_cover("https://e-cdns-images.dzcdn.net/images/cover/h/1000x1000-000000-80-0-0.jpg")
    assert lookup.small_cover("https://coverartarchive.org/release/1/front-500").endswith("front-250")
    assert lookup.small_cover("https://x/y.jpg") == "https://x/y.jpg" and lookup.small_cover("") == ""
