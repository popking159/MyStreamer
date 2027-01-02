# config.py
import os
from Components.config import config, ConfigSubsection, ConfigSelection, ConfigYesNo, ConfigText
try:
    from Components.config import ConfigDirectory
except ImportError:
    from Components.config import ConfigText as ConfigDirectory
from datetime import datetime

config.plugins.mystreamer = ConfigSubsection()
config.plugins.mystreamer.show_in_mainmenu = ConfigYesNo(default=False)
config.plugins.mystreamer.download_location = ConfigDirectory(
    default="/media/hdd/movie/")
config.plugins.mystreamer.download_enabled = ConfigYesNo(default=True)
config.plugins.mystreamer.player = ConfigSelection(default="4097", choices=[
    ("4097", "Default (GStreamer - 4097)"),
    ("5001", "GSTPlayer (5001)"),
    ("5002", "Exteplayer3 (5002)")
])

# Screen Resolution (FHD / WQHD)
config.plugins.mystreamer.resolution_mode = ConfigSelection(default="auto", choices=[
    ("auto", "Auto Detect (Desktop Resolution)"),
    ("fhd", "Full HD (1920x1080)"),
    ("wqhd", "WQHD (2560x1440)")
])
config.plugins.mystreamer.player_resolution = config.plugins.mystreamer.resolution_mode

# NEW: View Style Selection
config.plugins.mystreamer.view_style = ConfigSelection(default="grid", choices=[
    ("list", "Simple List"),
    ("grid", "Grid Layout (Cards)"),
    ("backdrop_row", "Single Row + Backdrop (VSTREAM)")
])

# Grid Highlight Effect & Animation Selection
config.plugins.mystreamer.highlight_effect = ConfigSelection(default="glow_pulse", choices=[
    ("glow_pulse", "Outer Glow Pulse (Breathing)"),
    ("glow_expand", "Outer Glow Expand (Animation)"),
    ("glow", "Outer Glow (Static Halo)"),
    ("border", "Subtle Thin Border"),
    ("zoom", "Zoom Card (Scale)"),
    ("none", "None")
])

config.plugins.mystreamer.glow_color = ConfigSelection(default="purple", choices=[
    ("purple", "Stremio Purple (#735DF3)"),
    ("cyan", "Cyan (#15DBD4)"),
    ("gold", "Golden Amber (#FFB800)"),
    ("red", "Neon Red (#E50914)"),
    ("blue", "Electric Blue (#0084FF)"),
    ("green", "Emerald Green (#00E676)"),
    ("white", "Pure White (#FFFFFF)")
])

config.plugins.mystreamer.image_quality = ConfigSelection(default="original", choices=[
    ("original", "Original"), ("90", "High (90%)"), ("80", "Medium (80%)"),
    ("70", "Low (70%)"), ("60", "Very Low (60%)")
])

USER_AGENTS = [
    ("mozilla_win", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/154.0.0.0 Safari/537.36"),
    ("android_chrome", "Mozilla/5.0 (Linux; Android 14; SM-S928B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/154.0.0.0 Mobile Safari/537.36"),
    ("samsung_tizen", "Mozilla/5.0 (SMART-TV; Linux; Tizen 8.0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 TV Safari/537.36"),
    ("mag_box", "Mozilla/5.0 (QtEmbedded; U; Linux; C) AppleWebKit/533.3 (KHTML, like Gecko) MAG200 stbapp ver: 2 rev: 250 Safari/533.3")
]

config.plugins.mystreamer.user_agent = ConfigSelection(default="mozilla_win", choices=[
    (ua[0], ua[0].replace("_", " ").title()) for ua in USER_AGENTS
])
config.plugins.mystreamer.debug = ConfigYesNo(default=True)
LOG_FILE = "/tmp/mystreamer.log"


def write_log(msg):
    if config.plugins.mystreamer.debug.value:
        try:
            with open(LOG_FILE, "a", encoding="utf-8", errors="replace") as f:
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                f.write(f"[{timestamp}] [MyStreamer] {msg}\n")
        except Exception:
            pass


def read_subdl_api_key():
    plugin_dir = os.path.dirname(__file__)
    candidate_files = [
        os.path.join(plugin_dir, "mystreamer_subdl_api.txt"),
        "/etc/enigma2/mystreamer/mystreamer_subdl_api.txt",
        os.path.join(plugin_dir, "subdl_key"),
        "/etc/enigma2/mystreamer/subdl_key",
        "/etc/enigma2/mystreamer/subdl.key",
        "/etc/enigma2/mystreamer/subdl_key.txt",
        "/etc/enigma2/mystreamer/subdl_api.txt",
        "/etc/enigma2/lukatv/lukatv_subdl_api.txt",
        "/etc/enigma2/lukatv/subdl.key",
        "/etc/enigma2/subdl.key",
        "/etc/enigma2/subdl_key",
        "/etc/enigma2/subdl_key.txt",
        "/etc/enigma2/subdl_api.txt",
        "/etc/enigma2/subdl_api_key.txt",
    ]
    for file_path in candidate_files:
        if os.path.exists(file_path):
            try:
                with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        s = line.strip()
                        if not s or s.startswith("#"):
                            continue
                        if ":" in s or "=" in s:
                            sep = ":" if ":" in s else "="
                            parts = s.split(sep, 1)
                            tag = parts[0].strip().lower()
                            valid_tags = [
                                "subdl", "subdl_key", "subdl_api",
                                "subdl_api_key", "api", "api_key", "key"
                            ]
                            if tag in valid_tags:
                                val = parts[1].strip().strip('"').strip("'")
                                if len(val) >= 6:
                                    return val
                        else:
                            val = s.strip('"').strip("'")
                            if len(val) >= 6:
                                return val
            except Exception:
                pass

    try:
        if hasattr(config.plugins, "mystreamer") and hasattr(config.plugins.mystreamer, "subdl_api_key"):
            val = config.plugins.mystreamer.subdl_api_key.value
            if val and str(val).strip():
                return str(val).strip()
    except Exception:
        pass

    try:
        for sec_name in ("SubsSupport", "SubsSupportPro", "LukaTV"):
            sec = getattr(config.plugins, sec_name, None)
            if sec:
                for k in ("subdl_api_key", "Subdl_API_KEY", "subdl_key"):
                    opt = getattr(sec, k, None)
                    if opt and getattr(opt, "value", None):
                        v = str(opt.value).strip()
                        if len(v) >= 6:
                            return v
    except Exception:
        pass

    return "G1p_22732cGgGPoSsKtutVeprwM1EuZH"


def save_subdl_api_key(key):
    key = str(key or "").strip()
    if not key:
        return False
    saved = False
    plugin_file = os.path.join(os.path.dirname(__file__), "mystreamer_subdl_api.txt")
    etc_dir = "/etc/enigma2/mystreamer"
    etc_file = os.path.join(etc_dir, "mystreamer_subdl_api.txt")

    try:
        with open(plugin_file, "w", encoding="utf-8") as f:
            f.write(f"{key}\n")
        saved = True
    except Exception:
        pass

    try:
        if not os.path.exists(etc_dir):
            os.makedirs(etc_dir, exist_ok=True)
        with open(etc_file, "w", encoding="utf-8") as f:
            f.write(f"{key}\n")
        saved = True
    except Exception:
        pass

    return saved


# SubDL Subtitle Settings
config.plugins.mystreamer.subdl_enabled = ConfigYesNo(default=True)
config.plugins.mystreamer.subdl_language = ConfigSelection(default="ar", choices=[
    ("ar", "Arabic"),
    ("en", "English"),
    ("fr", "French"),
    ("es", "Spanish"),
    ("tr", "Turkish"),
    ("pt", "Portuguese")
])
default_subdl_key = read_subdl_api_key()
config.plugins.mystreamer.subdl_api_key = ConfigText(
    default=default_subdl_key, visible_width=50, fixed_size=False)


def get_current_user_agent():
    selected_key = config.plugins.mystreamer.user_agent.value
    for key, ua_string in USER_AGENTS:
        if key == selected_key:
            return ua_string
    return USER_AGENTS[0][1]
