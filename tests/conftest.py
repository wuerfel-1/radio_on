"""Gemeinsame Testhilfen: Addon-Ordner in den Suchpfad, kleine Stubs fuer die Kodi-Module."""
import sys
import types
from pathlib import Path

ADDON = Path(__file__).resolve().parent.parent / "plugin.audio.0nradio"
sys.path.insert(0, str(ADDON))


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
        self.art, self.props, self.tag = {}, {}, FakeTag()
        self.content_lookup = True

    def setLabel2(self, v): self.label2 = v
    def setArt(self, v): self.art = v
    def getMusicInfoTag(self): return self.tag
    def setProperty(self, k, v): self.props[k] = v
    def setPath(self, v): self.path = v
    def setContentLookup(self, v): self.content_lookup = v


def install_kodi_stubs(profile):
    """Legt Fake-Module xbmc, xbmcgui, xbmcplugin, xbmcaddon, xbmcvfs in sys.modules an."""
    calls = {"dirs": [], "resolved": [], "ended": []}

    xbmc = types.ModuleType("xbmc")
    xbmc.LOGINFO, xbmc.LOGWARNING = 1, 2
    xbmc.log = lambda msg, level=1: None

    gui = types.ModuleType("xbmcgui")
    gui.ListItem = FakeListItem

    plugin = types.ModuleType("xbmcplugin")
    plugin.setContent = lambda h, c: None
    plugin.addDirectoryItem = lambda h, url, item, isFolder=False: calls["dirs"].append((url, item, isFolder))
    plugin.endOfDirectory = lambda h, cacheToDisc=True: calls["ended"].append(h)
    plugin.setResolvedUrl = lambda h, ok, item: calls["resolved"].append((ok, item))

    class FakeAddon:
        def getAddonInfo(self, key):
            return {"id": "plugin.audio.0nradio", "path": str(ADDON), "profile": str(profile)}[key]

    addon = types.ModuleType("xbmcaddon")
    addon.Addon = FakeAddon

    vfs = types.ModuleType("xbmcvfs")
    vfs.translatePath = lambda p: p
    vfs.exists = lambda p: Path(p).exists()
    vfs.mkdirs = lambda p: Path(p).mkdir(parents=True, exist_ok=True) or True

    for name, mod in (("xbmc", xbmc), ("xbmcgui", gui), ("xbmcplugin", plugin), ("xbmcaddon", addon), ("xbmcvfs", vfs)):
        sys.modules[name] = mod
    sys.modules.pop("resources.lib.plugin", None)  # frisch importieren, damit der Profilordner stimmt
    return calls
