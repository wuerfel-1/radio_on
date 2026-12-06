"""ListItems fuer Sender (Senderliste, Wiedergabe, Senderwechsel im Vollbild)."""
import xbmcgui

from . import config


def station_item(s, with_context=False, addon_id="plugin.audio.0nradio", open_label="Vollbild öffnen"):
    """ListItem eines Senders: Logo als Icon/Thumb, Genre als Beschreibung."""
    item = xbmcgui.ListItem(label=s["name"], offscreen=True)
    item.setLabel2(s.get("genre", ""))
    item.setArt({"thumb": s["logo"], "icon": s["logo"], "poster": s["logo"]})
    tag = item.getMusicInfoTag()
    tag.setTitle(s["name"])
    tag.setComment(s.get("genre", ""))
    if s.get("genre"):
        tag.setGenres([s["genre"]])
    tag.setMediaType("song")
    item.setProperty("IsPlayable", "true")
    if with_context:  # Eintrag im Kontextmenue: Vollbild des laufenden Senders oeffnen
        item.addContextMenuItems([(open_label, f"RunScript({addon_id},fullscreen,{s['slug']})")])
    return item


def playable(s, quality="mp3"):
    """ListItem mit Stream-Pfad, fuer setResolvedUrl und xbmc.Player().play()."""
    item = station_item(s)
    item.setPath(config.stream_url(s, quality))
    item.setProperty("mimetype", "audio/aacp" if quality == "aac" else "audio/mpeg")
    item.setContentLookup(False)  # Webradio: kein vorheriger Abruf, ICY-Metadaten bleiben erhalten
    return item
