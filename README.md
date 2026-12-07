# radio_on – Kodi-Repository für 0N Radio

Inoffizielles Kodi-Repository mit dem Audio-Addon **0N Radio** (`plugin.audio.0nradio`).
Alle Sender-, Titel- und Coverdaten stammen aus öffentlichen Quellen im Internet.
Das Addon speichert seine Daten nur lokal in Kodi (Addon-Datenordner) und sendet nichts an Dritte außer den Abfragen an diese Quellen.

## Download

**Repository-ZIP für Kodi:** <https://wuerfel-1.github.io/radio_on/repository.radio_on-1.0.0.zip>

Quelle für den Kodi-Dateimanager: `https://wuerfel-1.github.io/radio_on/`

## Installation in Kodi 21 (auch Fire TV)

Getestet wird auf einem Fire TV Cube mit Kodi 21. Das Addon ist ab Kodi 20 lauffähig.

1. **Unbekannte Quellen erlauben:** Einstellungen → System → Add-ons → *Unbekannte Quellen* einschalten und die Warnung bestätigen.
2. **Repository-ZIP bereitstellen** – einer der beiden Wege:
   - *Dateimanager (empfohlen für Fire TV, keine Tipparbeit mit Dateien):* Einstellungen → Dateimanager → *Quelle hinzufügen* → `https://wuerfel-1.github.io/radio_on/` eingeben, Name `radio_on`.
   - *Datei auf dem Gerät:* die ZIP über den Link oben herunterladen und auf das Gerät legen.
3. **Repository installieren:** Add-ons → *Aus ZIP-Datei installieren* → Quelle `radio_on` (bzw. die heruntergeladene Datei) → `repository.radio_on-1.0.0.zip`. Kodi meldet „Add-on installiert".
4. **Addon installieren:** Add-ons → *Aus Repository installieren* → *radio_on Repository* → *Musik-Add-ons* → *0N Radio* → *Installieren*.
5. **Starten:** Add-ons → Musik-Add-ons → *0N Radio*. Ein Sender startet mit OK, danach öffnet sich die Vollbildansicht von selbst.

**Update per Dateiquelle:** Im Hauptordner der Quelle `radio_on` liegt immer die neueste Fassung als `plugin.audio.0nradio-aktuell.zip` (Add-ons → Aus ZIP-Datei installieren → `radio_on` → diese Datei).

**Auto-Update:** Das Add-on fragt beim Start von Kodi und danach alle 12 Stunden das Repository nach einer neuen Version (Einstellung *Updates → Beim Start nach Updates suchen*, standardmäßig an). Installiert wird sie von Kodi selbst, wenn dort *Einstellungen → System → Add-ons → Updates → Updates automatisch installieren* aktiv ist (Kodi-Standard).

**Updates** kommen automatisch: Kodi prüft das Repository regelmäßig. Sofort geht es über Add-ons → Meine Add-ons → Musik-Add-ons → *0N Radio* → *Aktualisieren* bzw. im Repository-Eintrag *Nach Updates suchen*.

## Bedienung

Beim Öffnen des Add-ons erscheint die Senderauswahl als **Kacheln** (Logo + Name, sechs pro Reihe, mit der Fernbedienung wählen, OK startet den Sender samt Vollbild). In den Einstellungen unter *Anzeige → Senderauswahl* lässt sich stattdessen die normale Kodi-Liste einstellen. Die Liste ist flach (kein Unterordner). Reihenfolge: *0N Radio*, dann die Jahrzehnte 50er bis 2010er, danach alphabetisch.

In der Vollbildansicht:

| Taste | Wirkung |
|---|---|
| Links / Rechts, Skip-Tasten | vorheriger / nächster Sender |
| Hoch / Runter | Lautstärke (wie in Kodis eigener Musikansicht) |
| OK | Senderauswahl (Kacheln) öffnen; dort Zurück = zurück ins Vollbild |
| Info / Menü | Sender- und Tonangaben 5 Sekunden einblenden |
| Play/Pause | Wiedergabe anhalten / fortsetzen |
| Stop | Wiedergabe beenden und Ansicht schließen |
| Zurück | Ansicht schließen und zurück zu Kodi, die Musik läuft weiter (ein Druck genügt, auch wenn Kodis Wiedergabeansicht darunter lag) |

Beim Öffnen steht fünf Sekunden lang ein Tastenhinweis am unteren Rand. Aus Kodis Menü geöffnet: Kacheln → Sender → Vollbild; Zurück in den Kacheln führt zu Kodi.

Meldet die Quelle Werbung (Stichworte wie „Werbung", „Spot"), zeigt die Vollbildansicht das Senderlogo mit dem Text „Werbung". Bei jedem Wechsel zwischen Musik, Werbung und Jingle schreibt das Add-on eine Zeile mit den rohen Quelldaten ins Kodi-Log (`[0nradio] Quelle …`).

Die Vollbildansicht lässt sich später wieder öffnen: im Kontextmenü eines Senders *Vollbild öffnen* (Taste „Menü" bzw. lange OK-Taste auf dem Sender).

**Anzeige:** Cover, Titel, Interpret und Erscheinungsdatum stehen mittig. Nur das Senderlogo wechselt in unregelmäßigen Abständen die Ecke, mit Abstand zum Rand (Schutz vor Einbrennen und Overscan). Läuft Werbung oder ein Jingle, zeigt die Ansicht nur Logo und Sendername.

## Einstellungen

Add-ons → Musik-Add-ons → *0N Radio* → *Konfigurieren*:

| Einstellung | Standard | Bereich / Auswahl |
|---|---|---|
| Logo wechselt die Ecke alle … Sekunden | 120 (±20) | 60 bis 600 |
| Senderauswahl | Kacheln | Kacheln mit Logos oder Kodi-Liste |
| Titeldaten abfragen alle … Sekunden | 12 | 5 bis 60 |
| Verzögerung der Titelanzeige (Sekunden) | 30 (gemessen: Titeldaten laufen dem Ton ca. 30 s voraus) | 0 bis 60 (Stream hinkt den Titeldaten hinterher) |
| Quellen für Cover und Erscheinungsdatum | iTunes, MusicBrainz, Deezer an | jede einzeln abschaltbar |
| Erscheinungsdatum | vollständig (TT.MM.JJJJ) | vollständig oder nur Jahr |
| Streamqualität | MP3 (128 kbit/s) | MP3 oder AAC |

Änderungen gelten ab dem nächsten Sendestart.

## Woher kommen die Daten?

Titel und Interpret holt das Addon der Reihe nach aus: der Titelanzeige des Senders (0nradio.com), den ICY-Tags im Stream selbst, danach – für Cover und Erscheinungsdatum – iTunes, MusicBrainz mit Cover Art Archive und Deezer. Ein Treffer gilt nur, wenn Interpret und Titel ausreichend übereinstimmen; sonst bleibt das Feld leer, statt zu raten. Bei mehreren Veröffentlichungen gewinnt die älteste, also meist das Original.

Das Repository enthält ausschließlich Programmcode und aus dem Netz stammende Senderdaten. Gemerkte Treffer liegen nur im Addon-Datenordner von Kodi (`cache.json`); es gibt keine eigenen Server, kein Konto und keine Nutzungsstatistik.

## Bildschirmschoner (Fire TV)

Während die Vollbildansicht offen ist, sperrt das Addon den Kodi-eigenen Bildschirmschoner. Der Systembildschirmschoner von Fire OS lässt sich aus Kodi nicht abschalten. Wenn er trotzdem erscheint: Fire-TV-Einstellungen → Anzeige & Töne → Bildschirmschoner → Startzeit auf *Nie* (oder die längste Dauer) stellen.

## Probleme

- **Schrift fehlt oder Kästchen:** bitte als Issue auf GitHub melden mit Gerät und Kodi-Version.
- **Kein Cover / kein Datum:** Das ist gewollt, wenn keine sichere Übereinstimmung gefunden wurde, oder bei Jingles. Quellen lassen sich in den Einstellungen einzeln abschalten.
- **Kein Ton / Sender startet nicht:** In den Einstellungen die Streamqualität auf MP3 stellen und den Sender neu starten.
- **Logdatei:** Meldungen des Addons beginnen mit `[0nradio]` in der `kodi.log`.

## Entwicklung

```
python tools/build_repo.py --target local                       # Test im Heimnetz
python tools/build_repo.py --target github --github-user NAME   # Veröffentlichung
```

- `--target local` baut nach `dist/` mit der LAN-IP des PCs. Auslieferung: `python -m http.server 8080 --directory dist`.
- `--target github` prüft vorher auf private Daten (IP-Adressen, Token, E-Mail) und baut nach `docs/` (GitHub Pages).

## Rechtliches

0N Radio gehört dem jeweiligen Betreiber. Dieses Projekt ist nicht mit ihm verbunden. Logos und Streams werden direkt von dessen Servern geladen und nicht weitergegeben.
