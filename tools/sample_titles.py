#!/usr/bin/env python3
"""Echte Stichprobe der Titelkette: je Sender die Titel prev/current/next aus der Now-Playing-JSON
durch lookup.find() (echtes Netz, ohne Cache) und als Tabelle ausgeben.

  python tools/sample_titles.py [slug ...]      (Standard: 5 Sender)
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "plugin.audio.0nradio"))

from resources.lib import lookup, nowplaying, source  # noqa: E402

DEFAULT = ["0n-radio", "0n-90s", "0n-schlager", "0n-rock", "0n-dance"]


def main(slugs):
    rows = []
    for slug in slugs:
        data = json.loads(source.decode(source.fetch(f"{source.BASE}/now_playing/{slug}.json")))
        station = {"slug": slug, "name": data.get("title", slug)}
        for pos in ("prev", "current", "next"):
            item = (data.get("items") or {}).get(pos) or {}
            artist, title = (item.get("artist") or "").strip(), (item.get("title") or "").strip()
            if not title or nowplaying.is_filler(artist, title, station):
                rows.append((slug, pos, artist, title, "-", "Jingle/leer", "", ""))
                continue
            t0 = time.time()
            res = lookup.find(artist, title, nowplaying.duration_seconds(item.get("duration")))
            rows.append((slug, pos, artist, title, f"{time.time() - t0:.1f}s",
                         res["source"] if res else "nicht gefunden",
                         lookup.format_date(res["date"]) if res else "",
                         (f"{res['score']:.2f}" if res else "")) + (("Cover" if res and res["cover"] else "kein Cover",)))
    print("| Sender | Pos. | Interpret - Titel | Dauer | Quelle | Datum | Score | Cover |")
    print("|---|---|---|---|---|---|---|---|")
    for r in rows:
        r = list(r) + [""] * (9 - len(r))
        print(f"| {r[0]} | {r[1]} | {r[2]} - {r[3]} | {r[4]} | {r[5]} | {r[6]} | {r[7]} | {r[8]} |")


if __name__ == "__main__":
    main(sys.argv[1:] or DEFAULT)
