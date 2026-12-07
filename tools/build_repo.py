#!/usr/bin/env python3
"""Baut das Kodi-Repository: addons.xml, addons.xml.md5, versionierte ZIPs, index.html.

Beispiele:
  python tools/build_repo.py --target local
  python tools/build_repo.py --target github --github-user NAME

--target local   Basis-URL = http://<PC-IP>:8080/  (Ausgabe in dist/, mit
                 `python -m http.server 8080 --directory dist` ausliefern)
--target github  Basis-URL = GitHub Pages (https://NAME.github.io/radio_on/)
                 oder mit --hosting raw die Raw-Adresse (Ausgabe in docs/).
"""
import argparse
import hashlib
import html
import re
import socket
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO_ADDON = "repository.radio_on"
ADDON_IDS = [REPO_ADDON, "plugin.audio.0nradio"]
PLACEHOLDER = "@BASE_URL@"
SKIP_DIRS = {"__pycache__", ".git", ".pytest_cache"}
SKIP_SUFFIXES = {".pyc", ".pyo"}

# Muster fuer private Daten, die nicht in ein oeffentliches Repository gehoeren
PRIVATE_PATTERNS = [
    (re.compile(r"\b192\.168\.\d{1,3}\.\d{1,3}\b"), "private IP-Adresse (192.168.x.x)"),
    (re.compile(r"\b10\.\d{1,3}\.\d{1,3}\.\d{1,3}\b"), "private IP-Adresse (10.x.x.x)"),
    (re.compile(r"\b172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}\b"), "private IP-Adresse (172.16-31.x.x)"),
    (re.compile(r"eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}"), "JWT/Token"),
    (re.compile(r"(?i)(api[_-]?key|access[_-]?token|password|passwort)\s*[:=]\s*['\"][^'\"]{6,}"), "Zugangsdaten"),
    (re.compile(r"(?i)\b[\w.+-]+@(?!users\.noreply\.github\.com)[\w-]+\.[a-z]{2,}\b"), "E-Mail-Adresse"),
]
TEXT_SUFFIXES = {".py", ".xml", ".json", ".po", ".md", ".txt", ".html", ".yaml", ".yml", ".cfg"}


def local_ip() -> str:
    """Ermittelt die LAN-IP dieses PCs (kein Verbindungsaufbau, nur Routenwahl)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def base_url(args) -> str:
    if args.base_url:
        url = args.base_url
    elif args.target == "local":
        url = f"http://{args.host or local_ip()}:{args.port}/"
    else:
        if not args.github_user:
            sys.exit("--github-user fehlt (fuer --target github noetig)")
        if args.hosting == "raw":
            url = f"https://raw.githubusercontent.com/{args.github_user}/{args.repo}/{args.branch}/docs/"
        else:
            url = f"https://{args.github_user}.github.io/{args.repo}/"
    return url if url.endswith("/") else url + "/"


def addon_files(addon_dir: Path):
    for f in sorted(addon_dir.rglob("*")):
        if not f.is_file() or f.suffix in SKIP_SUFFIXES:
            continue
        if SKIP_DIRS & set(f.relative_to(addon_dir).parts):
            continue
        yield f


def check_private(paths) -> list:
    """Sucht in Textdateien nach privaten Daten; liefert eine Liste von Fundstellen."""
    hits = []
    for f in paths:
        if f.suffix.lower() not in TEXT_SUFFIXES:
            continue
        # Platzhalter ersetzen (sonst wirkt "@BASE_URL@addons.xml" wie eine E-Mail-Adresse)
        text = f.read_text(encoding="utf-8", errors="replace").replace(PLACEHOLDER, "https://x.invalid/")
        for pattern, label in PRIVATE_PATTERNS:
            for m in pattern.finditer(text):
                line = text.count("\n", 0, m.start()) + 1
                hits.append(f"{f.relative_to(ROOT)}:{line}: {label}")
    return hits


def read_addon_xml(addon_id: str, url: str) -> bytes:
    raw = (ROOT / addon_id / "addon.xml").read_text(encoding="utf-8")
    return raw.replace(PLACEHOLDER, url).encode("utf-8")


def build_zip(addon_id: str, version: str, addon_xml: bytes, out: Path) -> Path:
    target = out / addon_id
    target.mkdir(parents=True, exist_ok=True)
    zip_path = target / f"{addon_id}-{version}.zip"
    addon_dir = ROOT / addon_id
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in addon_files(addon_dir):
            rel = f.relative_to(addon_dir)
            arc = f"{addon_id}/{rel.as_posix()}"
            if rel.as_posix() == "addon.xml":
                zf.writestr(arc, addon_xml)  # mit eingesetzter Basis-URL
            else:
                zf.write(f, arc)
    for name in ("icon.png", "fanart.jpg"):
        src = addon_dir / "resources" / name if (addon_dir / "resources" / name).exists() else addon_dir / name
        if src.exists():
            (target / name).write_bytes(src.read_bytes())
    return zip_path


def write_index(out: Path, entries: list) -> None:
    """Schlichte index.html ohne JavaScript: nur normale <a href>-Links (fuer Kodi-Dateiquelle)."""
    def page(title, links):
        items = "\n".join(f'<li><a href="{html.escape(h)}">{html.escape(t)}</a></li>' for t, h in links)
        return ('<!DOCTYPE html>\n<html lang="de"><head><meta charset="utf-8">'
                f"<title>{html.escape(title)}</title></head><body>\n<h1>{html.escape(title)}</h1>\n"
                f"<ul>\n{items}\n</ul>\n</body></html>\n")
    root_links = []
    for addon_id, version, zip_path in entries:
        # ZIP des Repository-Addons liegt zusaetzlich direkt im Hauptordner (einfachste Installation)
        if addon_id == REPO_ADDON:
            top = out / zip_path.name
            top.write_bytes(zip_path.read_bytes())
            root_links.append((zip_path.name, zip_path.name))
        else:
            # Aktuelle Fassung des Addons mit festem Namen direkt im Hauptordner: in der Dateiquelle immer die neueste Version
            latest = out / f"{addon_id}-aktuell.zip"
            latest.write_bytes(zip_path.read_bytes())
            root_links.append((latest.name, latest.name))
        sub = [(zip_path.name, zip_path.name)]
        (out / addon_id / "index.html").write_text(page(addon_id, sub), encoding="utf-8")
        root_links.append((f"{addon_id}/", f"{addon_id}/"))
    root_links += [("addons.xml", "addons.xml"), ("addons.xml.md5", "addons.xml.md5")]
    (out / "index.html").write_text(page("radio_on Kodi-Repository", root_links), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--target", choices=["local", "github"], required=True)
    ap.add_argument("--base-url", help="Basis-URL von Hand setzen (ueberschreibt --target)")
    ap.add_argument("--host", help="local: IP/Host statt Auto-Erkennung")
    ap.add_argument("--port", type=int, default=8080, help="local: Port (Standard 8080)")
    ap.add_argument("--github-user", help="github: Benutzername")
    ap.add_argument("--repo", default="radio_on", help="github: Repository-Name")
    ap.add_argument("--branch", default="main", help="github: Branch (nur bei --hosting raw)")
    ap.add_argument("--hosting", choices=["pages", "raw"], default="pages")
    ap.add_argument("--out", help="Ausgabeordner (Standard: dist bei local, docs bei github)")
    ap.add_argument("--skip-private-check", action="store_true", help="Pruefung auf private Daten ueberspringen")
    args = ap.parse_args()

    out = Path(args.out) if args.out else ROOT / ("dist" if args.target == "local" else "docs")
    url = base_url(args)

    # Vor dem Veroeffentlichen: keine privaten Daten in den Quellen
    if args.target == "github" and not args.skip_private_check:
        sources = [f for a in ADDON_IDS for f in addon_files(ROOT / a)]
        sources += [p for p in (ROOT / "README.md",) if p.exists()]
        hits = check_private(sources)
        if hits:
            print("ABBRUCH: private Daten gefunden:", *hits, sep="\n  ")
            return 1

    out.mkdir(parents=True, exist_ok=True)
    print(f"Basis-URL: {url}\nAusgabe:   {out}")
    root = ET.Element("addons")
    entries = []
    for addon_id in ADDON_IDS:
        xml_bytes = read_addon_xml(addon_id, url)
        elem = ET.fromstring(xml_bytes)
        version = elem.get("version")
        root.append(elem)
        zip_path = build_zip(addon_id, version, xml_bytes, out)
        entries.append((addon_id, version, zip_path))
        print(f"  {addon_id} {version} -> {zip_path.relative_to(out)}")
    ET.indent(root)
    addons_xml = ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"
    (out / "addons.xml").write_bytes(addons_xml)
    (out / "addons.xml.md5").write_text(hashlib.md5(addons_xml).hexdigest(), encoding="ascii")
    write_index(out, entries)
    print("addons.xml.md5 =", (out / "addons.xml.md5").read_text())
    return 0


if __name__ == "__main__":
    sys.exit(main())
