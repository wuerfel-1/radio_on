# Platzhalter: das eigentliche Addon folgt in Schritt 4.
import sys

import xbmcgui
import xbmcplugin

handle = int(sys.argv[1])
xbmcplugin.addDirectoryItem(handle, "", xbmcgui.ListItem(label="0N Radio (in Arbeit)"), False)
xbmcplugin.endOfDirectory(handle)
