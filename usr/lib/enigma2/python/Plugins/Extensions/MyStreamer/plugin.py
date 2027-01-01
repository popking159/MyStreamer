# plugin.py
from Plugins.Plugin import PluginDescriptor
from .config import config
from .ui import MainProvidersScreen
from .version import PLUGIN_NAME, PLUGIN_VERSION


def main(session, *args, **kwargs):
    session.open(MainProvidersScreen)


def menu(menuid, **kwargs):
    if menuid == "mainmenu":
        try:
            if hasattr(config.plugins, "mystreamer") and hasattr(config.plugins.mystreamer, "show_in_mainmenu"):
                if config.plugins.mystreamer.show_in_mainmenu.value:
                    return [(PLUGIN_NAME, main, "mystreamer_mainmenu", 45)]
        except Exception:
            pass
    return []


def Plugins(**kwargs):
    descriptors = [
        PluginDescriptor(
            name=PLUGIN_NAME,
            description=f"Modern streaming for Movies and Series (v{PLUGIN_VERSION})",
            where=PluginDescriptor.WHERE_PLUGINMENU,
            icon="plugin.png",
            fnc=main
        ),
        PluginDescriptor(
            name=PLUGIN_NAME,
            description=f"Modern streaming for Movies and Series (v{PLUGIN_VERSION})",
            where=PluginDescriptor.WHERE_MENU,
            needsRestart=False,
            fnc=menu
        )
    ]
    return descriptors
