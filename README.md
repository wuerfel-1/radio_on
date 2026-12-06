# radio_on – Kodi-Repository für 0N Radio

Inoffizielles Kodi-Repository mit dem Audio-Addon **0N Radio** (`plugin.audio.0nradio`).
Alle Sender-, Titel- und Coverdaten stammen aus öffentlichen Quellen im Internet.
Das Addon speichert seine Daten nur lokal in Kodi (Addon-Datenordner) und sendet nichts an Dritte außer den Abfragen an diese Quellen.

> Status: in Entwicklung. Das Repository ist noch nicht öffentlich.

## Installation in Kodi (nach der Veröffentlichung)

1. Einstellungen → System → Addons → „Unbekannte Quellen" erlauben.
2. Direkt-Download der Repository-ZIP: <https://wuerfel-1.github.io/radio_on/repository.radio_on-1.0.0.zip>
3. In Kodi: Addons → Aus ZIP-Datei installieren → `repository.radio_on-x.y.z.zip` wählen.
4. Addons → Aus Repository installieren → *radio_on Repository* → Musik-Addons → *0N Radio*.

Alternativ als Dateiquelle: Einstellungen → Dateimanager → Quelle hinzufügen → `https://wuerfel-1.github.io/radio_on/`.

## Entwicklung

```
python tools/build_repo.py --target local                       # Test im Heimnetz
python tools/build_repo.py --target github --github-user NAME   # Veröffentlichung
```

- `--target local` baut nach `dist/` mit der LAN-IP des PCs. Auslieferung: `python -m http.server 8080 --directory dist`.
- `--target github` prüft vorher auf private Daten (IP-Adressen, Token, E-Mail) und baut nach `docs/` (GitHub Pages).

## Rechtliches

0N Radio gehört dem jeweiligen Betreiber. Dieses Projekt ist nicht mit ihm verbunden. Logos und Streams werden direkt von dessen Servern geladen und nicht weitergegeben.
