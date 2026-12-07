"""Gemeinsame Testhilfen: Addon-Ordner in den Suchpfad, kleine Stubs fuer die Kodi-Module."""
import sys
import types
from pathlib import Path

ADDON = Path(__file__).resolve().parent.parent / "plugin.audio.0nradio"
sys.path.insert(0, str(ADDON))

LOCAL_STRINGS = {30001: "Vollbild öffnen", 30002: "Es läuft kein Sender"}


class FakeTag:
    def __init__(self):
        self.data = {}

    def setTitle(self, v): self.data["title"] = v
    def setComment(self, v): self.data["comment"] = v
    def setGenres(self, v): self.data["genres"] = v
    def setMediaType(self, v): self.data["mediatype"] = v


class FakeListItem:
    def __init__(self, label="", label2="", path="", offscreen=False):
        self.label, self.label2, self.path = label, label2, path
        self.art, self.props, self.tag, self.context = {}, {}, FakeTag(), []
        self.content_lookup = True

    def setLabel2(self, v): self.label2 = v
    def setArt(self, v): self.art = v
    def getMusicInfoTag(self): return self.tag
    def setProperty(self, k, v): self.props[k] = v
    def setPath(self, v): self.path = v
    def setContentLookup(self, v): self.content_lookup = v
    def addContextMenuItems(self, entries): self.context = entries


class FakeControl:
    def __init__(self):
        self.pos = None

    def setPosition(self, x, y): self.pos = (x, y)


class FakeListControl:
    def __init__(self):
        self.items, self.selected = [], 0

    def addItems(self, items): self.items.extend(items)
    def selectItem(self, i): self.selected = i
    def getSelectedPosition(self): return self.selected


class FakeWindowXML:
    """Ersatz fuer xbmcgui.WindowXML: merkt sich Properties und close()."""

    def __init__(self, *args, **kwargs):
        self.props, self.closed, self.controls = {}, False, {100: FakeControl(), 50: FakeListControl()}
        self.focus = None

    def setProperty(self, k, v): self.props[k] = v
    def getControl(self, cid): return self.controls[cid]
    def close(self): self.closed = True
    def setFocusId(self, cid): self.focus = cid
    def doModal(self): pass


class FakePlayer:
    def __init__(self):
        self.played, self.paused, self.stopped, self.playing = [], 0, 0, True
        self.file = ""

    def play(self, url, item=None, windowed=False):
        self.played.append((url, item))
        self.windowed = windowed
    def pause(self): self.paused += 1
    def stop(self): self.stopped += 1
    def isPlaying(self): return self.playing
    def isPlayingAudio(self): return self.playing
    def getPlayingFile(self): return self.file


def install_kodi_stubs(profile, settings=None):
    """Legt Fake-Module xbmc, xbmcgui, xbmcplugin, xbmcaddon, xbmcvfs in sys.modules an."""
    calls = {"dirs": [], "resolved": [], "ended": [], "builtin": []}

    xbmc = types.ModuleType("xbmc")
    xbmc.LOGINFO, xbmc.LOGWARNING = 1, 2
    xbmc.log = lambda msg, level=1: None
    xbmc.executebuiltin = lambda cmd: calls["builtin"].append(cmd)
    xbmc.getInfoLabel = lambda label: ""
    xbmc.getCondVisibility = lambda cond: False
    xbmc.Player = FakePlayer

    class Monitor:
        def abortRequested(self): return False
        def waitForAbort(self, t=0): return False
    xbmc.Monitor = Monitor

    gui = types.ModuleType("xbmcgui")
    gui.ListItem = FakeListItem
    gui.WindowXML = FakeWindowXML
    gui.NOTIFICATION_INFO = "info"
    home_props = {}

    class FakeHome:
        def __init__(self, wid=0): pass
        def getProperty(self, k): return home_props.get(k, "")
        def setProperty(self, k, v): home_props[k] = v
        def clearProperty(self, k): home_props.pop(k, None)
    gui.Window = FakeHome
    for name, value in (("ACTION_NAV_BACK", 92), ("ACTION_PREVIOUS_MENU", 10), ("ACTION_MOVE_UP", 3),
                        ("ACTION_MOVE_DOWN", 4), ("ACTION_SELECT_ITEM", 7), ("ACTION_PLAYER_PLAY", 79),
                        ("ACTION_PAUSE", 12), ("ACTION_STOP", 13), ("ACTION_MOVE_LEFT", 1), ("ACTION_MOVE_RIGHT", 2), ("ACTION_SHOW_INFO", 11), ("ACTION_CONTEXT_MENU", 117)):
        setattr(gui, name, value)

    plugin = types.ModuleType("xbmcplugin")
    plugin.setContent = lambda h, c: None
    plugin.addDirectoryItem = lambda h, url, item, isFolder=False: calls["dirs"].append((url, item, isFolder))
    plugin.endOfDirectory = lambda h, succeeded=True, cacheToDisc=True: calls["ended"].append(h) if succeeded else calls.setdefault("cancelled", []).append(h)
    plugin.setResolvedUrl = lambda h, ok, item: calls["resolved"].append((ok, item))

    class FakeAddon:
        def getAddonInfo(self, key):
            return {"id": "plugin.audio.0nradio", "path": str(ADDON), "profile": str(profile)}[key]

        def getSettingInt(self, key):
            return (settings or {})[key]   # fehlt der Schluessel: KeyError -> Standardwert

        def getLocalizedString(self, sid):
            return LOCAL_STRINGS.get(sid, "")

    addon = types.ModuleType("xbmcaddon")
    addon.Addon = FakeAddon

    vfs = types.ModuleType("xbmcvfs")
    vfs.translatePath = lambda p: p
    vfs.exists = lambda p: Path(p).exists()
    vfs.mkdirs = lambda p: Path(p).mkdir(parents=True, exist_ok=True) or True

    for name, mod in (("xbmc", xbmc), ("xbmcgui", gui), ("xbmcplugin", plugin), ("xbmcaddon", addon), ("xbmcvfs", vfs)):
        sys.modules[name] = mod
    for mod in ("app", "items", "plugin", "window", "fullscreen", "tiles"):  # frisch importieren (Stubs/Profilordner)
        sys.modules.pop(f"resources.lib.{mod}", None)
    return calls
