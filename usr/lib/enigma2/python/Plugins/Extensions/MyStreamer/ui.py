# ui.py
import os
import re
import ssl
import json
import queue
import logging
import hashlib
import threading
import urllib.parse
import urllib.request
import requests
import time
from datetime import datetime
from twisted.internet import reactor  # type: ignore
from enigma import eServiceReference, ePicLoad, eTimer, eListboxPythonMultiContent, gFont, iPlayableService, RT_HALIGN_LEFT, RT_HALIGN_RIGHT, RT_HALIGN_CENTER, RT_VALIGN_CENTER, ePoint, eSize  # type: ignore
try:
    from enigma import gRGB  # type: ignore
except ImportError:
    gRGB = None
try:
    from enigma import loadPNG  # type: ignore
except ImportError:
    loadPNG = None
try:
    from enigma import iServiceInformation  # type: ignore
except ImportError:
    iServiceInformation = None
from Screens.Screen import Screen
from Screens.MessageBox import MessageBox
from Components.ActionMap import ActionMap
from Components.ServiceEventTracker import ServiceEventTracker
from Components.Label import Label
from Components.MenuList import MenuList
from Components.Pixmap import Pixmap
from Components.Slider import Slider
try:
    from Components.ProgressBar import ProgressBar
except ImportError:
    ProgressBar = Slider
from Components.ConfigList import ConfigListScreen
from Components.config import configfile, getConfigListEntry
from Tools.LoadPixmap import LoadPixmap

from . import scraper
from . import backdrop_resolver
from .config import write_log, config, get_current_user_agent, read_subdl_api_key, save_subdl_api_key

logging.getLogger("PIL").setLevel(logging.WARNING)


SERVICEAPP_GUARD_FILE = "/etc/enigma2/mystreamer/serviceapp_guard.json"


def _load_serviceapp_guard():
    try:
        if os.path.isfile(SERVICEAPP_GUARD_FILE):
            with open(SERVICEAPP_GUARD_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
    except Exception:
        pass
    return {}


def _save_serviceapp_guard(data):
    try:
        folder = os.path.dirname(SERVICEAPP_GUARD_FILE)
        if folder and not os.path.exists(folder):
            os.makedirs(folder, exist_ok=True)
        with open(SERVICEAPP_GUARD_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
            f.flush()
            try:
                os.fsync(f.fileno())
            except Exception:
                pass
    except Exception:
        pass


def _is_serviceapp_blocked():
    data = _load_serviceapp_guard()
    if data.get("disabled"):
        return True
    in_flight = data.get("in_flight")
    if in_flight in (5001, 5002):
        _save_serviceapp_guard({
            "disabled": True,
            "in_flight": 0,
            "crashed_player": int(in_flight),
        })
        write_log(
            f"ServiceApp crash guard triggered: previous playService({in_flight}) crashed; disabling 5001/5002 and forcing 4097."
        )
        return True
    return False


def _mark_serviceapp_in_flight(player_type):
    if player_type in (5001, 5002):
        _save_serviceapp_guard({
            "disabled": False,
            "in_flight": int(player_type),
        })


def _clear_serviceapp_in_flight():
    data = _load_serviceapp_guard()
    if data.get("in_flight"):
        data["in_flight"] = 0
        data["disabled"] = bool(data.get("disabled", False))
        _save_serviceapp_guard(data)


def _reset_serviceapp_guard():
    try:
        if os.path.exists(SERVICEAPP_GUARD_FILE):
            os.remove(SERVICEAPP_GUARD_FILE)
    except Exception:
        _save_serviceapp_guard({"disabled": False, "in_flight": 0})


def _get_available_players():
    """Return available Enigma2 player service IDs without triggering ServiceApp null-options crash."""
    available = {4097}
    if _is_serviceapp_blocked():
        write_log("_get_available_players: ServiceApp disabled by crash guard; using 4097 only.")
        return available
    try:
        from Plugins.SystemPlugins.ServiceApp import serviceapp as _sa_mod  # noqa: F401
        from Plugins.SystemPlugins.ServiceApp import serviceapp_client
        if not hasattr(config.plugins, "serviceapp"):
            write_log("_get_available_players: config.plugins.serviceapp missing; using 4097 only.")
            return available
        if serviceapp_client.isExtEplayer3Available():
            available.add(5002)
        if serviceapp_client.isGstPlayerAvailable():
            available.add(5001)
        return available
    except Exception as e:
        write_log(f"_get_available_players: ServiceApp unavailable ({type(e).__name__}: {e})")
        return available
from .res_utils import get_adapted_skin, scale_coord, is_wqhd
from .version import PLUGIN_NAME, PLUGIN_VERSION, PLUGIN_AUTHOR, PLUGIN_DESCRIPTION
from .favorites import is_favorite, toggle_favorite, get_favorites
from .download_manager import DownloadEngine, DownloaderScreen

POSTER_CACHE_DIR = "/tmp/mystreamer_cache"
if not os.path.exists(POSTER_CACHE_DIR):
    os.makedirs(POSTER_CACHE_DIR, exist_ok=True)

MYSTREAMER_DIR = "/etc/enigma2/mystreamer"
if not os.path.exists(MYSTREAMER_DIR):
    os.makedirs(MYSTREAMER_DIR, exist_ok=True)

CATEGORY_ICON_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "img")
FAV_HEART_PATH = os.path.join(CATEGORY_ICON_DIR, "fav_heart.png")
_fav_pixmap_cached = None


def get_fav_heart_pixmap():
    global _fav_pixmap_cached
    if _fav_pixmap_cached is None and loadPNG and os.path.exists(FAV_HEART_PATH):
        try:
            _fav_pixmap_cached = loadPNG(FAV_HEART_PATH)
        except Exception:
            _fav_pixmap_cached = None
    return _fav_pixmap_cached


SEL_PIXMAP_PATH = os.path.join(CATEGORY_ICON_DIR, "sel60050.png")
SEL_WQHD_PIXMAP_PATH = os.path.join(CATEGORY_ICON_DIR, "sel60050_wqhd.png")
SEL_PROVIDER_LIST_PIXMAP_PATH = os.path.join(
    CATEGORY_ICON_DIR, "sel_provider_list.png")
SEL_PROVIDER_LIST_WQHD_PIXMAP_PATH = os.path.join(
    CATEGORY_ICON_DIR, "sel_provider_list_wqhd.png")
SEL_PROVIDER_INFO_PIXMAP_PATH = os.path.join(
    CATEGORY_ICON_DIR, "sel_provider_info.png")
SEL_PROVIDER_INFO_WQHD_PIXMAP_PATH = os.path.join(
    CATEGORY_ICON_DIR, "sel_provider_info_wqhd.png")
SEL_SETTINGS_PIXMAP_PATH = os.path.join(CATEGORY_ICON_DIR, "sel_settings.png")
SEL_SETTINGS_WQHD_PIXMAP_PATH = os.path.join(
    CATEGORY_ICON_DIR, "sel_settings_wqhd.png")
SEL_MATCH_PIXMAP_PATH = os.path.join(CATEGORY_ICON_DIR, "sel_match_card.png")
SEL_MATCH_WQHD_PIXMAP_PATH = os.path.join(
    CATEGORY_ICON_DIR, "sel_match_card_wqhd.png")
SEL_QUALITIES_PIXMAP_PATH = os.path.join(
    CATEGORY_ICON_DIR, "sel_qualities.png")
SEL_QUALITIES_WQHD_PIXMAP_PATH = os.path.join(
    CATEGORY_ICON_DIR, "sel_qualities_wqhd.png")
NEXT_PAGE_PIXMAP_PATH = os.path.join(CATEGORY_ICON_DIR, "next_page.png")
PREV_PAGE_PIXMAP_PATH = os.path.join(CATEGORY_ICON_DIR, "prev_page.png")
BACKGROUND_PATH = os.path.join(CATEGORY_ICON_DIR, "background.png")
KNOB_PIXMAP_PATH = os.path.join(CATEGORY_ICON_DIR, "knob.png")
KNOB_WQHD_PIXMAP_PATH = os.path.join(CATEGORY_ICON_DIR, "knob_wqhd.png")
UPDATE_JSON_URL = "https://raw.githubusercontent.com/popking159/MyStreamer/main/update.json"


def get_sel_pixmap_path(base_path):
    if is_wqhd() and base_path:
        root, ext = os.path.splitext(base_path)
        wqhd_p = f"{root}_wqhd{ext}"
        if os.path.exists(wqhd_p):
            return wqhd_p
    return base_path


def parse_version(v_str):
    if not v_str:
        return (0,)
    v_clean = str(v_str).lstrip("vV").strip()
    parts = []
    for num in re.findall(r"\d+", v_clean):
        try:
            parts.append(int(num))
        except ValueError:
            pass
    return tuple(parts) if parts else (0,)


CATEGORY_ICON_FILES = {
    "mix": "cat_mix.png",
    "movies": "cat_movies.png",
    "series": "cat_series.png",
    "tvshow": "cat_tvshow.png",
    "live": "cat_live.png",
    "anime": "cat_anime.png",
}
CATEGORY_ICON_CACHE = {}
WORKING_PLAYER_CACHE = {
    "cloudatacdn.com": {"player": 5002, "use_clean": False},
    "streamruby.net": {"player": 5002, "use_clean": False},
    "dramiyos-cdn.com": {"player": 5002, "use_clean": False},
    "byseraguci.com": {"player": 5002, "use_clean": False},
}
PLUGIN_DIR = os.path.dirname(os.path.abspath(__file__))
PLUGIN_WORKING_PLAYERS_FILE = os.path.join(
    PLUGIN_DIR, "working_players.json")
USER_WORKING_PLAYERS_FILE = os.path.join(
    MYSTREAMER_DIR, "working_players.json")
WORKING_PLAYER_CACHE_FILE = USER_WORKING_PLAYERS_FILE


def load_working_player_cache():
    # 1. Load packaged candidate players from plugin directory
    try:
        if os.path.exists(PLUGIN_WORKING_PLAYERS_FILE):
            with open(PLUGIN_WORKING_PLAYERS_FILE, "r") as f:
                saved = json.load(f)
                if isinstance(saved, dict):
                    WORKING_PLAYER_CACHE.update(saved)
    except Exception:
        pass
    # 2. Merge user overrides or newly discovered players from /etc/enigma2/mystreamer/
    try:
        if os.path.exists(USER_WORKING_PLAYERS_FILE):
            with open(USER_WORKING_PLAYERS_FILE, "r") as f:
                saved = json.load(f)
                if isinstance(saved, dict):
                    WORKING_PLAYER_CACHE.update(saved)
    except Exception:
        pass


def save_working_player_cache():
    try:
        with open(USER_WORKING_PLAYERS_FILE, "w") as f:
            json.dump(WORKING_PLAYER_CACHE, f, indent=2)
    except Exception:
        pass
    try:
        with open(PLUGIN_WORKING_PLAYERS_FILE, "w") as f:
            json.dump(WORKING_PLAYER_CACHE, f, indent=2)
    except Exception:
        pass


def get_root_domain(host):
    if not host:
        return ""
    h = host.lower().split(":")[0]
    parts = h.split(".")
    if len(parts) >= 2:
        return ".".join(parts[-2:])
    return h


def scale_team_logo(raw_bytes, target_size=None):
    if not raw_bytes:
        return raw_bytes
    if target_size is None:
        target_size = (scale_coord(68), scale_coord(68))
    try:
        from PIL import Image
        import io
        im = Image.open(io.BytesIO(raw_bytes)).convert("RGBA")
        bbox = im.getbbox()
        if bbox:
            im = im.crop(bbox)
        im.thumbnail(target_size, Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA", target_size, (0, 0, 0, 0))
        offset = ((target_size[0] - im.width) // 2,
                  (target_size[1] - im.height) // 2)
        canvas.paste(im, offset, im)
        out_buf = io.BytesIO()
        canvas.save(out_buf, format="PNG")
        return out_buf.getvalue()
    except Exception:
        return raw_bytes


_WEBP_CONVERT_SEM = threading.Semaphore(2)
_POSTER_DL_SEM = threading.Semaphore(4)
_POSTER_LOCKS_GUARD = threading.Lock()
_POSTER_PATH_LOCKS = {}
_POSTER_HTTP_SESSION = None
_POSTER_HTTP_SESSION_LOCK = threading.Lock()


def _fetch_poster_response(url, timeout=10):
    global _POSTER_HTTP_SESSION
    with _POSTER_HTTP_SESSION_LOCK:
        if _POSTER_HTTP_SESSION is None:
            s = requests.Session()
            s.verify = False
            adapter = requests.adapters.HTTPAdapter(
                pool_connections=12, pool_maxsize=12, max_retries=2)
            s.mount("http://", adapter)
            s.mount("https://", adapter)
            _POSTER_HTTP_SESSION = s
        sess = _POSTER_HTTP_SESSION

    with _POSTER_DL_SEM:
        hdrs = dict(scraper.get_headers() or {})
        try:
            parsed = urllib.parse.urlsplit(url)
            if parsed.scheme and parsed.netloc and "wsrv.nl" not in parsed.netloc:
                hdrs["Referer"] = f"{parsed.scheme}://{parsed.netloc}/"
        except Exception:
            pass
        r = sess.get(url, headers=hdrs, timeout=timeout)
        if r.status_code != 200 and "wsrv.nl/?url=" in url:
            try:
                orig_u = urllib.parse.parse_qs(
                    urllib.parse.urlsplit(url).query).get("url", [""])[0]
                if orig_u:
                    orig_parsed = urllib.parse.urlsplit(orig_u)
                    if orig_parsed.scheme and orig_parsed.netloc:
                        hdrs["Referer"] = f"{orig_parsed.scheme}://{orig_parsed.netloc}/"
                    r = sess.get(orig_u, headers=hdrs, timeout=timeout)
            except Exception:
                pass
        return r


def _get_poster_path_lock(path):
    with _POSTER_LOCKS_GUARD:
        lock = _POSTER_PATH_LOCKS.get(path)
        if lock is None:
            if len(_POSTER_PATH_LOCKS) > 512:
                _POSTER_PATH_LOCKS.clear()
            lock = threading.Lock()
            _POSTER_PATH_LOCKS[path] = lock
        return lock


def convert_webp_to_jpeg_fallback(input_path, output_path):
    """Fallback converter using ffmpeg or dwebp if PIL fails or is unavailable."""
    import subprocess
    with _WEBP_CONVERT_SEM:
        for cmd in [
            ["ffmpeg", "-y", "-i", input_path, "-q:v", "2", output_path],
            ["/usr/bin/ffmpeg", "-y", "-i", input_path, "-q:v", "2", output_path],
            ["dwebp", input_path, "-o", output_path],
            ["/usr/bin/dwebp", input_path, "-o", output_path],
        ]:
            try:
                res = subprocess.run(
                    cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=12)
                if res.returncode == 0 and os.path.exists(output_path) and os.path.getsize(output_path) > 100:
                    # dwebp outputs PNG even when output_path ends with .jpg; convert PNG to JPEG via PIL if needed
                    try:
                        with open(output_path, "rb") as f_chk:
                            head = f_chk.read(16)
                        if head.startswith(b"\x89PNG\r\n\x1a\n"):
                            from PIL import Image
                            with Image.open(output_path) as im_png:
                                im_rgb = im_png.convert("RGB")
                                im_rgb.save(output_path, "JPEG", quality=92)
                    except Exception:
                        pass
                    return True
            except Exception:
                continue
    return False


def ensure_file_is_valid_jpeg(path):
    """
    Checks if a cached image file on disk is an unsupported format (like WebP or AVIF).
    If so, converts it in-place to standard JPEG so Enigma2's ePicLoad can decode it properly.
    """
    if not path or not os.path.exists(path) or os.path.getsize(path) < 16:
        return False
    try:
        with open(path, "rb") as f:
            head = f.read(16)
        if head.startswith(b"\xff\xd8"):
            return True
        is_webp = (head[:4] == b"RIFF" and b"WEBP" in head[:16])
        is_avif = (b"ftypavif" in head[:16] or b"ftypavis" in head[:16])
        is_png = head.startswith(b"\x89PNG\r\n\x1a\n")

        if is_webp or is_avif or (not is_png and not head.startswith(b"\xff\xd8")):
            tmp_path = f"{path}.{threading.get_ident()}.tmp.jpg"
            try:
                from PIL import Image
                with Image.open(path) as im:
                    im_rgb = im.convert("RGB")
                    im_rgb.save(tmp_path, "JPEG", quality=92)
                    os.replace(tmp_path, path)
                    return True
            except Exception as pe:
                write_log(f"ensure_file_is_valid_jpeg PIL error for {path}: {pe}")
                if convert_webp_to_jpeg_fallback(path, tmp_path):
                    os.replace(tmp_path, path)
                    return True
            finally:
                if os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except Exception:
                        pass
    except Exception as e:
        write_log(f"ensure_file_is_valid_jpeg error for {path}: {e}")
    return False


def ensure_solid_poster(raw_bytes, target_size=None, bg_color=(22, 25, 34)):
    """
    If image has transparency (such as channel picons) or is WebP/AVIF format,
    composite/convert it to a solid JPEG card so Enigma2's ePicLoad can display it without issue.
    """
    if not raw_bytes:
        return raw_bytes
    if target_size is None:
        target_size = (scale_coord(300), scale_coord(450))

    is_webp = (raw_bytes[:4] == b"RIFF" and b"WEBP" in raw_bytes[:16])
    is_avif = (b"ftypavif" in raw_bytes[:16] or b"ftypavis" in raw_bytes[:16])

    try:
        from PIL import Image
        import io
        im = Image.open(io.BytesIO(raw_bytes))
        fmt = (im.format or "").upper()
        needs_convert = is_webp or is_avif or fmt in ("WEBP", "AVIF", "TIFF")

        has_alpha = False
        if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
            im_rgba = im.convert("RGBA")
            extrema = im_rgba.getextrema()
            if extrema and len(extrema) >= 4 and extrema[3][0] < 250:
                has_alpha = True

        if has_alpha:
            im_rgba = im.convert("RGBA")
            bbox = im_rgba.getbbox()
            if bbox:
                im_rgba = im_rgba.crop(bbox)
            w, h = target_size
            card = Image.new("RGB", (w, h), bg_color)
            max_lw = int(w * 0.85)
            max_lh = int(h * 0.70)
            im_rgba.thumbnail((max_lw, max_lh), Image.Resampling.LANCZOS)
            px = (w - im_rgba.width) // 2
            py = (h - im_rgba.height) // 2
            card.paste(im_rgba, (px, py), im_rgba)
            out_buf = io.BytesIO()
            card.save(out_buf, format="JPEG", quality=92)
            return out_buf.getvalue()

        if needs_convert or im.mode not in ("RGB", "L"):
            im_rgb = im.convert("RGB")
            out_buf = io.BytesIO()
            im_rgb.save(out_buf, format="JPEG", quality=92)
            return out_buf.getvalue()

        return raw_bytes
    except Exception as e:
        write_log(f"ensure_solid_poster error: {e}")
        if is_webp or is_avif:
            try:
                import tempfile
                with tempfile.NamedTemporaryFile(suffix=".webp", delete=False) as in_f:
                    in_f.write(raw_bytes)
                    in_path = in_f.name
                out_path = in_path + ".jpg"
                if convert_webp_to_jpeg_fallback(in_path, out_path):
                    with open(out_path, "rb") as out_f:
                        res = out_f.read()
                    try:
                        os.remove(in_path)
                        os.remove(out_path)
                    except Exception:
                        pass
                    return res
                try:
                    os.remove(in_path)
                    if os.path.exists(out_path):
                        os.remove(out_path)
                except Exception:
                    pass
            except Exception as e2:
                write_log(f"ensure_solid_poster fallback error: {e2}")
        return raw_bytes


def get_active_provider_title():
    try:
        p_id = scraper.get_provider_id()
        for p in scraper.get_providers():
            if p["id"] == p_id:
                return p["title"]
        return str(p_id or "").upper()
    except Exception:
        return ""


load_working_player_cache()


def get_background_pixmap():
    if os.path.exists(BACKGROUND_PATH):
        return BACKGROUND_PATH
    fallback = "/usr/lib/enigma2/python/Plugins/Extensions/MyStreamer/img/background.png"
    return fallback if os.path.exists(fallback) else ""


GLOW_HEX = {
    "purple": "#735df3",
    "cyan": "#15dbd4",
    "gold": "#ffb800",
    "red": "#e50914",
    "blue": "#0084ff",
    "green": "#00e676",
    "white": "#ffffff",
}

GLOW_RGB = {
    "purple": (0x73, 0x5d, 0xf3),
    "cyan": (0x15, 0xdb, 0xd4),
    "gold": (0xff, 0xb8, 0x00),
    "red": (0xe5, 0x09, 0x14),
    "blue": (0x00, 0x84, 0xff),
    "green": (0x00, 0xe6, 0x76),
    "white": (0xff, 0xff, 0xff),
}


def get_glow_hex():
    cfg = getattr(config.plugins.mystreamer, "glow_color", None)
    return GLOW_HEX.get(cfg.value if cfg else "purple", "#735df3")


def get_glow_rgb():
    cfg = getattr(config.plugins.mystreamer, "glow_color", None)
    return GLOW_RGB.get(cfg.value if cfg else "purple", (0x73, 0x5d, 0xf3))


def _classify_category(category):
    source = "{} {}".format(category.get("title", ""),
                            category.get("url", "")).lower()
    if is_live_matches_category(category.get("title"), category.get("url")):
        return "live"
    if any(term in source for term in (
        "anime", "cartoon", "animation", "أنمي", "انمي", "كرتون", "كارتون", "انميشن", "أنيميشن"
    )):
        return "anime"
    if any(term in source for term in ("tvshow", "tv-show", "tv_show", "برامج")):
        return "tvshow"
    if any(term in source for term in ("series", "مسلسل", "مسلسلات")):
        return "series"
    if any(term in source for term in ("movie", "movies", "film", "أفلام", "فيلم")):
        return "movies"
    return "mix"


def get_category_icon(category):
    icon_name = _classify_category(category)
    icon_path = os.path.join(CATEGORY_ICON_DIR, CATEGORY_ICON_FILES[icon_name])
    if not os.path.exists(icon_path):
        return None
    if icon_path not in CATEGORY_ICON_CACHE:
        CATEGORY_ICON_CACHE[icon_path] = LoadPixmap(
            path=icon_path, cached=True)
    return CATEGORY_ICON_CACHE[icon_path]


def get_category_logo_path(category):
    if category.get("logo"):
        return os.path.join(CATEGORY_ICON_DIR, category["logo"])
    icon_key = _classify_category(category)
    return os.path.join(CATEGORY_ICON_DIR, f"cat_{icon_key}_logo.png")


def build_category_item(category):
    title = category["title"]
    item = (title, category["url"])
    icon = get_category_icon(category)
    row = [("category", item)]
    if icon:
        row.append(
            (eListboxPythonMultiContent.TYPE_PIXMAP_ALPHATEST, scale_coord(5), scale_coord(5), scale_coord(40), scale_coord(40), icon))
    row.append((eListboxPythonMultiContent.TYPE_TEXT, scale_coord(55), 0, scale_coord(540), scale_coord(50),
               0, RT_HALIGN_LEFT | RT_VALIGN_CENTER, title, 0xFFFFFF))
    return row


def is_live_matches_category(title, url):
    if not title and not url:
        return False
    t = str(title or "").lower()
    u = str(url or "").lower()
    match_keywords = (
        "مباريات", "مباراة", "match", "matches",
        "matches-today", "matches-yesterday", "matches-tomorrow",
        "today-matches", "yesterday-matches", "tomorrow-matches",
        "live-match", "live-events", "live-hd", "kora-online", "hes-goals", "tvsiir"
    )
    return any(k in t or k in u for k in match_keywords)


def set_label_wrap(widget, wrap=True):
    instance = getattr(widget, "instance", None)
    if instance is not None:
        if hasattr(instance, "setWrap"):
            try:
                instance.setWrap(1 if wrap else 0)
            except Exception:
                pass
        if hasattr(instance, "setNoWrap"):
            try:
                instance.setNoWrap(0 if wrap else 1)
            except Exception:
                pass


def set_label_align(widget, halign=RT_HALIGN_RIGHT):
    instance = getattr(widget, "instance", None)
    if instance is not None and hasattr(instance, "setHAlign"):
        try:
            instance.setHAlign(halign)
        except Exception:
            pass


def render_lukatv_button(name, color_hex, x, y, w=250, h=50, font="Regular;24", z_base=1):
    bar_y = y + h - 6
    text_h = h - 6
    return (
        f'<eLabel position="{x},{y}" size="{w},{h}" backgroundColor="#1a222c" cornerRadius="8" zPosition="{z_base}" />\n'
        f'<eLabel position="{x},{bar_y}" size="{w},6" backgroundColor="{color_hex}" cornerRadius="3" zPosition="{z_base + 1}" />\n'
        f'<widget name="{name}" position="{x},{y}" size="{w},{text_h}" font="{font}" halign="center" valign="center" foregroundColor="#FFFFFF" transparent="1" zPosition="{z_base + 2}" />\n'
    )


def generate_settings_skin():
    glow_hex = get_glow_hex()
    sel_pix = get_sel_pixmap_path(SEL_SETTINGS_PIXMAP_PATH) if os.path.exists(
        SEL_SETTINGS_PIXMAP_PATH) else get_sel_pixmap_path(SEL_PIXMAP_PATH)
    skin = f"""
    <screen name="MyStreamerSettings" position="center,center" size="1300,780" title="Settings" backgroundColor="#10131A" flags="wfNoBorder">
        <!-- Solid background to prevent underlying screen from showing through -->
        <eLabel position="0,0" size="1300,780" backgroundColor="#10131A" zPosition="-1" />
        <eLabel position="0,0" size="1300,4" backgroundColor="{glow_hex}" zPosition="10" />

        <!-- Header -->
        <widget name="header" position="50,25" size="800,45" font="Regular;32" foregroundColor="#E50914" transparent="1" />
        <widget name="version" position="850,30" size="400,35" font="Regular;22" foregroundColor="#888888" halign="right" transparent="1" />
        <eLabel position="50,75" size="1200,2" backgroundColor="#232736" zPosition="1" />

        <!-- Config List with Custom Solid Red Selection Bar (1200px full width) -->
        <eLabel position="44,89" size="1212,462" backgroundColor="#1e1e26" cornerRadius="10" zPosition="1" />
        <widget name="config" position="50,95" size="1200,450" font="Regular;26" itemHeight="50" scrollbarMode="showOnDemand" scrollbarWidth="6" scrollbarBorderWidth="1" scrollbarForegroundColor="#E50914" scrollbarBackgroundColor="#232736" transparent="0" backgroundColor="#1e1e26" zPosition="2" selectionPixmap="{sel_pix}" />

        <!-- Help / Explanation Card -->
        <eLabel position="50,565" size="1200,90" backgroundColor="#181B26" cornerRadius="10" zPosition="1" />
        <widget name="help_title" position="75,575" size="1150,28" font="Regular;20" foregroundColor="{glow_hex}" transparent="1" zPosition="2" />
        <widget name="help_text" position="75,605" size="1150,42" font="Regular;20" foregroundColor="#CCCCCC" transparent="1" zPosition="2" />

        <!-- Bottom Buttons in LukaTV Style: Red, Green, Yellow -->
        <eLabel position="80,695" size="250,50" backgroundColor="#1a222c" cornerRadius="8" zPosition="1" />
        <eLabel position="80,739" size="250,6" backgroundColor="#e53935" cornerRadius="3" zPosition="2" />
        <widget name="key_red" position="80,695" size="250,44" font="Regular;24" halign="center" valign="center" foregroundColor="#FFFFFF" transparent="1" zPosition="3" />

        <eLabel position="360,695" size="250,50" backgroundColor="#1a222c" cornerRadius="8" zPosition="1" />
        <eLabel position="360,739" size="250,6" backgroundColor="#43a047" cornerRadius="3" zPosition="2" />
        <widget name="key_green" position="360,695" size="250,44" font="Regular;24" halign="center" valign="center" foregroundColor="#FFFFFF" transparent="1" zPosition="3" />

        <eLabel position="640,695" size="250,50" backgroundColor="#1a222c" cornerRadius="8" zPosition="1" />
        <eLabel position="640,739" size="250,6" backgroundColor="#fdd835" cornerRadius="3" zPosition="2" />
        <widget name="key_yellow" position="640,695" size="250,44" font="Regular;24" halign="center" valign="center" foregroundColor="#FFFFFF" transparent="1" zPosition="3" />
    </screen>
    """
    return get_adapted_skin(skin)


class MyStreamerSettings(ConfigListScreen, Screen):
    def __init__(self, session):
        self.skin = generate_settings_skin()
        Screen.__init__(self, session)

        file_key = read_subdl_api_key()
        if file_key and hasattr(config.plugins.mystreamer, "subdl_api_key") and config.plugins.mystreamer.subdl_api_key.value != file_key:
            config.plugins.mystreamer.subdl_api_key.value = file_key

        ConfigListScreen.__init__(self, self.build_config_list())

        self["header"] = Label("MyStreamer — Preferences & Settings")
        self["version"] = Label(f"v{PLUGIN_VERSION}")
        self["help_title"] = Label("")
        self["help_text"] = Label("")
        self["key_red"] = Label("Cancel")
        self["key_green"] = Label("Save Changes")
        self["key_yellow"] = Label("Reset Defaults")

        self["setupActions"] = ActionMap(["SetupActions", "ColorActions"], {
            "green": self.saveConfig,
            "ok": self.keySelect,
            "red": self.cancelConfig,
            "cancel": self.cancelConfig,
            "yellow": self.resetDefaults,
        }, -2)

        self["config"].onSelectionChanged.append(self.update_help)
        self.onLayoutFinish.append(self.update_help)
        self.onLayoutFinish.append(self._apply_selection_pixmap)

    def _apply_selection_pixmap(self):
        try:
            sel_pix_path = get_sel_pixmap_path(SEL_SETTINGS_PIXMAP_PATH if os.path.exists(
                SEL_SETTINGS_PIXMAP_PATH) else SEL_PIXMAP_PATH)
            if os.path.exists(sel_pix_path):
                pix = LoadPixmap(sel_pix_path)
                if pix and hasattr(self["config"].instance, "setSelectionPixmap"):
                    self["config"].instance.setSelectionPixmap(pix)
                    self["config"].instance.setSelectionEnable(1)
        except Exception:
            pass

    def build_config_list(self):
        lst = []
        if hasattr(config.plugins.mystreamer, "show_in_mainmenu"):
            lst.append(getConfigListEntry(
                "Show in Main Menu", config.plugins.mystreamer.show_in_mainmenu))
        lst.extend([
            getConfigListEntry(
                "View Style", config.plugins.mystreamer.view_style),
            getConfigListEntry(
                "Highlight Animation Effect", config.plugins.mystreamer.highlight_effect),
            getConfigListEntry(
                "Highlight Glow Color", config.plugins.mystreamer.glow_color),
            getConfigListEntry(
                "Default Player", config.plugins.mystreamer.player),
            getConfigListEntry(
                "Screen Resolution", config.plugins.mystreamer.resolution_mode),
            getConfigListEntry(
                "User-Agent", config.plugins.mystreamer.user_agent),
        ])
        if hasattr(config.plugins.mystreamer, "download_location"):
            lst.append(getConfigListEntry(
                "Download Location", config.plugins.mystreamer.download_location))
        if hasattr(config.plugins.mystreamer, "subdl_enabled"):
            lst.append(getConfigListEntry(
                "Enable SubDL Subtitles", config.plugins.mystreamer.subdl_enabled))
            if config.plugins.mystreamer.subdl_enabled.value:
                lst.append(getConfigListEntry(
                    "SubDL Subtitle Language", config.plugins.mystreamer.subdl_language))
                lst.append(getConfigListEntry(
                    "SubDL API Key", config.plugins.mystreamer.subdl_api_key))
        lst.append(getConfigListEntry(
            "Enable Debug Logging", config.plugins.mystreamer.debug))
        return lst

    def keySelect(self):
        curr = self["config"].getCurrent()
        if curr and len(curr) > 1 and "Download Location" in str(curr[0]):
            try:
                from Screens.LocationBox import LocationBox
                curr_dir = config.plugins.mystreamer.download_location.value if hasattr(
                    config.plugins.mystreamer, "download_location") else "/media/hdd/movie/"
                self.session.openWithCallback(
                    self.location_chosen,
                    LocationBox,
                    text="Select Download Location",
                    currDir=curr_dir,
                    windowTitle="Select Directory Browser"
                )
                return
            except Exception as e:
                write_log(f"LocationBox error: {e}")
        elif curr and len(curr) > 1 and hasattr(config.plugins.mystreamer, "subdl_api_key") and curr[1] == config.plugins.mystreamer.subdl_api_key:
            try:
                from .keyboard import MyStreamerKeyboard
                self.session.openWithCallback(
                    self.subdl_key_entered,
                    MyStreamerKeyboard,
                    title="Enter SubDL API Key",
                    default=config.plugins.mystreamer.subdl_api_key.value
                )
                return
            except Exception as e:
                write_log(f"Keyboard open error: {e}")
        self.saveConfig()

    def subdl_key_entered(self, res):
        if res is not None and hasattr(config.plugins.mystreamer, "subdl_api_key"):
            new_key = str(res).strip()
            config.plugins.mystreamer.subdl_api_key.value = new_key
            try:
                save_subdl_api_key(new_key)
            except Exception:
                pass
            self["config"].setList(self.build_config_list())

    def location_chosen(self, res):
        if res and hasattr(config.plugins.mystreamer, "download_location"):
            config.plugins.mystreamer.download_location.value = res
            self["config"].setList(self.build_config_list())

    def update_help(self):
        curr = self["config"].getCurrent()
        if not curr:
            return
        label_text = curr[0]
        help_map = {
            "Show in Main Menu": (
                "Show in Main Menu",
                "When enabled, an entry for MyStreamer is shown directly in the main Enigma2 menu."
            ),
            "View Style": (
                "View Style (Grid / List / Single Row + Backdrop)",
                "Choose Grid cards, vertical List, or VSTREAM-style Single Row with full-top Backdrop."
            ),
            "Highlight Animation Effect": (
                "Highlight Animation Effect",
                "Choose the selection animation effect: Glow Expand, Glow Pulse, or Static (None)."
            ),
            "Highlight Glow Color": (
                "Highlight Glow Color",
                "Set the primary glowing accent color theme (Red, Cyan, Gold, Green, Orange, Purple)."
            ),
            "Default Player": (
                "Default Media Player Engine",
                "Select player engine: Exteplayer3 (recommended for HLS/M3U8), GstPlayer, or Standard 4097."
            ),
            "Screen Resolution": (
                "Screen & Player Resolution (FHD / WQHD)",
                "Select screen and player resolution: Auto Detect (detect STB desktop), Full HD (1080p), or WQHD (1440p 2K)."
            ),
            "Player Resolution": (
                "Screen & Player Resolution (FHD / WQHD)",
                "Select screen and player resolution: Auto Detect (detect STB desktop), Full HD (1080p), or WQHD (1440p 2K)."
            ),
            "User-Agent": (
                "Custom HTTP User-Agent",
                "Browser identification string sent to web scrapers and media servers."
            ),
            "Download Location": (
                "Download Location Directory",
                "Path on your hard disk or USB storage where downloaded videos (MP4, MKV, TS) are saved."
            ),
            "Enable SubDL Subtitles": (
                "SubDL Subtitles Integration",
                "Enable searching and downloading subtitle (.srt) tracks directly from SubDL."
            ),
            "SubDL Subtitle Language": (
                "SubDL Subtitle Language",
                "Preferred language for subtitle search results (Arabic, English, French, Spanish, etc.)."
            ),
            "SubDL API Key": (
                "SubDL API Key",
                "Your SubDL account API key. Press OK to edit with the on-screen keyboard."
            ),
            "Enable Debug Logging": (
                "Debug Logging",
                "When enabled, detailed troubleshooting and streaming events are written to /tmp/mystreamer.log."
            ),
        }
        title, desc = help_map.get(
            label_text, (label_text, "Press Left / Right to change value, Green to save."))
        self["help_title"].setText(title)
        self["help_text"].setText(desc)

    def resetDefaults(self):
        if hasattr(config.plugins.mystreamer, "show_in_mainmenu"):
            config.plugins.mystreamer.show_in_mainmenu.setValue(False)
        config.plugins.mystreamer.view_style.setValue("grid")
        config.plugins.mystreamer.highlight_effect.setValue("glow_expand")
        config.plugins.mystreamer.glow_color.setValue("red")
        config.plugins.mystreamer.player.setValue("4097")
        if hasattr(config.plugins.mystreamer, "player_resolution"):
            config.plugins.mystreamer.player_resolution.setValue("auto")
        if hasattr(config.plugins.mystreamer, "subdl_enabled"):
            config.plugins.mystreamer.subdl_enabled.setValue(True)
            config.plugins.mystreamer.subdl_language.setValue("ar")
        if hasattr(config.plugins.mystreamer, "subdl_api_key"):
            default_k = read_subdl_api_key()
            config.plugins.mystreamer.subdl_api_key.setValue(default_k)
        config.plugins.mystreamer.debug.setValue(True)
        self["config"].setList(self.build_config_list())
        self.update_help()

    def saveConfig(self):
        old_view = config.plugins.mystreamer.view_style.value
        old_player = config.plugins.mystreamer.player.value
        for x in self["config"].list:
            x[1].save()
        configfile.save()
        new_player = config.plugins.mystreamer.player.value
        if new_player != old_player or (new_player in ("5001", "5002") and _load_serviceapp_guard().get("disabled")):
            _reset_serviceapp_guard()
        if hasattr(config.plugins.mystreamer, "subdl_api_key"):
            try:
                save_subdl_api_key(config.plugins.mystreamer.subdl_api_key.value)
            except Exception:
                pass
        new_view = config.plugins.mystreamer.view_style.value

        if old_view != new_view:
            self.session.openWithCallback(
                self.close, MessageBox, "View style changed.\nPlease restart the plugin to see the changes.", MessageBox.TYPE_INFO, timeout=5)
        else:
            self.close()

    def cancelConfig(self):
        for x in self["config"].list:
            x[1].cancel()
        self.close()

# ==============================================================================
# MAIN PROVIDERS (List & Grid)
# ==============================================================================


def generate_provider_grid_skin():
    glow_hex = get_glow_hex()
    bg_pix = get_background_pixmap()
    skin = '<screen name="MainProvidersScreenGrid" position="center,center" size="1920,1080" title="MyStreamer" backgroundColor="#101015" flags="wfNoBorder">\n'
    if bg_pix:
        skin += f'<ePixmap position="0,0" size="1920,1080" zPosition="-1" pixmap="{bg_pix}" alphatest="off" />\n'
    skin += f'<eLabel position="0,0" size="1920,4" backgroundColor="{glow_hex}" zPosition="10" />\n'
    skin += f'<widget name="header" position="80,45" size="900,55" font="Regular;40" foregroundColor="{glow_hex}" transparent="1" />\n'
    skin += '<widget name="page_info" position="1000,50" size="440,35" font="Regular;26" foregroundColor="#888888" halign="right" transparent="1" />\n'
    skin += '<widget name="version" position="1460,45" size="380,35" font="Regular;26" foregroundColor="#888888" halign="right" transparent="1" />\n'
    skin += '<widget name="update_status" position="1460,82" size="380,30" font="Regular;20" foregroundColor="#00E5FF" halign="right" transparent="1" zPosition="5" />\n'
    skin += '<eLabel position="1860,150" size="6,810" zPosition="2" backgroundColor="#2b2626" cornerRadius="3" />\n'
    skin += f'<widget name="scrollbar_thumb" position="1860,150" size="6,100" backgroundColor="{glow_hex}" zPosition="3" transparent="0" cornerRadius="3" />\n'

    # Bottom Buttons in LukaTV Style: Red, Green, Yellow, Blue
    skin += render_lukatv_button("key_red", "#e53935", 80, 1005, 250, 50, "Regular;24")
    skin += render_lukatv_button("key_green", "#43a047", 350, 1005, 250, 50, "Regular;24")
    skin += render_lukatv_button("key_yellow", "#fdd835", 620, 1005, 250, 50, "Regular;24")
    skin += render_lukatv_button("key_blue", "#1e88e5", 890, 1005, 250, 50, "Regular;24")

    for i in range(15):
        row, col = i // 5, i % 5
        x, y = 80 + col * 340, 150 + row * 260
        skin += f'<eLabel position="{x-6},{y-6}" size="312,246" backgroundColor="#151722" cornerRadius="10" zPosition="0" />\n'
        skin += f'<widget name="sel_{i}" position="{x-7},{y-7}" size="314,194" backgroundColor="{glow_hex}" zPosition="1" cornerRadius="10" />\n'
        skin += f'<widget name="poster_{i}" position="{x},{y}" size="300,180" alphatest="on" zPosition="2" />\n'
        skin += f'<widget name="title_{i}" position="{x-10},{y+188}" size="320,48" font="Regular;22" foregroundColor="#E2E4EC" halign="center" valign="center" transparent="1" zPosition="2" />\n'

    skin += '</screen>'
    return get_adapted_skin(skin)


def generate_provider_list_skin():
    glow_hex = get_glow_hex()
    bg_pix = get_background_pixmap()
    sel_pix = get_sel_pixmap_path(SEL_PROVIDER_LIST_PIXMAP_PATH) if os.path.exists(
        SEL_PROVIDER_LIST_PIXMAP_PATH) else get_sel_pixmap_path(SEL_PIXMAP_PATH)
    skin = '<screen name="MainProvidersScreenList" position="center,center" size="1920,1080" title="MyStreamer" backgroundColor="#101015" flags="wfNoBorder">\n'
    skin += '<eLabel position="0,0" size="1920,1080" backgroundColor="#101015" zPosition="-2" />\n'
    if bg_pix:
        skin += f'<ePixmap position="0,0" size="1920,1080" zPosition="-1" pixmap="{bg_pix}" alphatest="off" />\n'
    skin += f'<eLabel position="0,0" size="1920,4" backgroundColor="{glow_hex}" zPosition="10" />\n'
    skin += '<widget name="header" position="80,45" size="1300,55" font="Regular;40" foregroundColor="#E50914" transparent="1" />\n'
    skin += '<widget name="version" position="1400,45" size="440,35" font="Regular;26" foregroundColor="#888888" halign="right" transparent="1" />\n'
    skin += '<widget name="update_status" position="1400,82" size="440,30" font="Regular;20" foregroundColor="#00E5FF" halign="right" transparent="1" zPosition="5" />\n'
    skin += '<eLabel position="74,152" size="626,816" backgroundColor="#1e1e26" cornerRadius="10" zPosition="1" />\n'
    skin += f'<widget name="menu" position="80,160" size="600,800" font="Regular;28" itemHeight="50" enableWrapAround="1" transparent="0" backgroundColor="#1e1e26" scrollbarMode="showNever" zPosition="3" selectionPixmap="{sel_pix}" />\n'
    skin += '<eLabel position="688,160" size="6,800" zPosition="3" backgroundColor="#2b2626" cornerRadius="3" />\n'
    skin += f'<widget name="scrollbar_thumb" position="688,160" size="6,100" backgroundColor="{glow_hex}" zPosition="4" transparent="0" cornerRadius="3" />\n'

    # Bottom Buttons in LukaTV Style: Red, Green, Yellow, Blue
    skin += render_lukatv_button("key_red", "#e53935", 80, 1005, 250, 50, "Regular;24")
    skin += render_lukatv_button("key_green", "#43a047", 350, 1005, 250, 50, "Regular;24")
    skin += render_lukatv_button("key_yellow", "#fdd835", 620, 1005, 250, 50, "Regular;24")
    skin += render_lukatv_button("key_blue", "#1e88e5", 890, 1005, 250, 50, "Regular;24")

    skin += '</screen>'
    return get_adapted_skin(skin)


class MainProvidersScreen(Screen):
    def __init__(self, session):
        self.is_grid = config.plugins.mystreamer.view_style.value in ("grid", "backdrop_row")
        self.ITEMS_PER_PAGE = 15
        self.cols = 5
        if self.is_grid:
            self.skin = generate_provider_grid_skin()
        else:
            self.skin = generate_provider_list_skin()
        Screen.__init__(self, session)
        self.session = session
        self.setTitle(f"MyStreamer v{PLUGIN_VERSION}")
        self["header"] = Label("Select Provider")
        self["version"] = Label(f"v{PLUGIN_VERSION}")
        self["update_status"] = Label("")
        self["page_info"] = Label("")
        self["key_red"] = Label("Exit")
        self["key_green"] = Label("Favorites")
        self["key_yellow"] = Label("Settings")
        self["key_blue"] = Label("Downloads")
        self["scrollbar_thumb"] = Label()
        self.update_info = None

        base_providers = [
            dict(provider, logo=os.path.join(
                CATEGORY_ICON_DIR, provider["logo"]))
            for provider in scraper.get_providers()
        ]
        fav_entry = {
            "id": "__favorites__",
            "title": "⭐ Favorites",
            "logo": os.path.join(CATEGORY_ICON_DIR, "favorites_provider.png")
        }
        dl_entry = {
            "id": "__downloads__",
            "title": "📥 Downloads",
            "logo": os.path.join(CATEGORY_ICON_DIR, "downloads_provider.png")
        }
        self.providers = [fav_entry, dl_entry] + base_providers
        self.current_index = 0
        self.current_page = 0

        if self.is_grid:
            self.picloads = []
            self.anim_timer = eTimer()
            self.anim_timer.callback.append(self._on_anim_tick)
            self.current_glow_margin = 7
            self.anim_step = 0
            for i in range(self.ITEMS_PER_PAGE):
                self[f"sel_{i}"] = Label()
                self[f"sel_{i}"].hide()
                self[f"poster_{i}"] = Pixmap()
                self[f"title_{i}"] = Label()
                pl = ePicLoad()
                pl.PictureData.get().append(self.make_pic_callback(i))
                self.picloads.append(pl)

            self["actions"] = ActionMap([
                "DirectionActions", "OkCancelActions", "ColorActions",
                "SetupActions", "HelpActions", "EPGSelectActions", "InfobarEPGActions",
                "ChannelSelectBaseActions"
            ], {
                "ok": self.on_ok_grid, "cancel": self.close, "red": self.close,
                "green": self.open_favorites, "yellow": lambda: self.session.open(MyStreamerSettings),
                "blue": self.open_downloads, "info": self.open_providers_info,
                "showEventInfo": self.open_providers_info, "displayHelp": self.show_info, "help": self.show_info,
                "left": lambda: self.move_cursor(-1), "right": lambda: self.move_cursor(1),
                "up": lambda: self.move_cursor(-self.cols), "down": lambda: self.move_cursor(self.cols),
                "nextBouquet": lambda: self.move_cursor(self.ITEMS_PER_PAGE), "prevBouquet": lambda: self.move_cursor(-self.ITEMS_PER_PAGE)
            }, -1)
            self.onLayoutFinish.append(self.render_grid)
        else:
            self["menu"] = ColoredMenuList(
                [build_list_item(p["title"], p["id"], 0xFFFFFF)
                 for p in self.providers],
                item_height=50,
                use_sel_pixmap=True,
                sel_pixmap_path=get_sel_pixmap_path(SEL_PROVIDER_LIST_PIXMAP_PATH)
            )
            self["menu"].onSelectionChanged.append(self.update_scrollbar)
            self["actions"] = ActionMap([
                "OkCancelActions", "ColorActions",
                "SetupActions", "HelpActions", "EPGSelectActions", "InfobarEPGActions",
                "ChannelSelectBaseActions"
            ], {
                "ok": self.on_ok_list, "cancel": self.close, "red": self.close,
                "green": self.open_favorites, "yellow": lambda: self.session.open(MyStreamerSettings),
                "blue": self.open_downloads, "info": self.open_providers_info,
                "showEventInfo": self.open_providers_info, "displayHelp": self.show_info, "help": self.show_info,
                "nextBouquet": lambda: self["menu"].pageDown(), "prevBouquet": lambda: self["menu"].pageUp()
            }, -1)
            self.onLayoutFinish.append(self.update_scrollbar)

        self.onLayoutFinish.append(self.start_online_update_check)

    def start_online_update_check(self):
        self._safe_update_status("Checking update...", (0, 229, 255))
        threading.Thread(target=self._check_online_update, daemon=True).start()

    def _safe_update_status(self, text, rgb=None):
        if not getattr(self, "session", None) or "update_status" not in self:
            return
        try:
            self["update_status"].setText(text)
            if rgb and gRGB and getattr(self["update_status"], "instance", None):
                self["update_status"].instance.setForegroundColor(gRGB(*rgb))
        except Exception:
            pass

    def _check_online_update(self):
        url = UPDATE_JSON_URL
        try:
            ctx = None
            try:
                ctx = ssl.create_default_context()
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
            except Exception:
                pass

            req = urllib.request.Request(url, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                "Cache-Control": "no-cache",
                "Pragma": "no-cache"
            })
            if ctx:
                resp = urllib.request.urlopen(req, timeout=10, context=ctx)
            else:
                resp = urllib.request.urlopen(req, timeout=10)

            raw_text = resp.read().decode("utf-8", "ignore")
            data = json.loads(raw_text)
            reactor.callFromThread(self._handle_update_response, data)
        except Exception as e:
            write_log(f"[MyStreamer] Online update check error: {e}")
            reactor.callFromThread(self._handle_update_error, str(e))

    def _handle_update_response(self, data):
        if not isinstance(data, dict):
            self._safe_update_status("")
            return

        remote_version = str(data.get("version", "")).strip()
        changelog = str(data.get("changelog", "")).strip()
        script_url = str(data.get("script_url", "")).strip()

        self.update_info = {
            "version": remote_version,
            "changelog": changelog,
            "script_url": script_url
        }

        if not remote_version:
            self._safe_update_status("Up to date", (0, 230, 118))
            return

        local_ver = parse_version(PLUGIN_VERSION)
        remote_ver = parse_version(remote_version)

        if remote_ver > local_ver:
            self._safe_update_status(
                f"Update available: v{remote_version}", (255, 214, 0))
            msg = (
                f"New update available for {PLUGIN_NAME}!\n\n"
                f"• Current Version: v{PLUGIN_VERSION}\n"
                f"• Latest Version: v{remote_version}\n\n"
            )
            if changelog:
                msg += f"What's New:\n{changelog}\n\n"
            msg += "Do you want to install this update now?"

            self.session.openWithCallback(
                self._on_update_prompt_answer,
                MessageBox,
                msg,
                MessageBox.TYPE_YESNO
            )
        else:
            self._safe_update_status("Up to date", (0, 230, 118))

    def _on_update_prompt_answer(self, confirmed):
        if confirmed:
            self._install_online_update()
        else:
            # User declined to install once notified: keep widget showing update available
            if self.update_info and self.update_info.get("version"):
                self._safe_update_status(
                    f"Update available: v{self.update_info['version']}", (255, 214, 0))

    def _handle_update_error(self, err_msg):
        self._safe_update_status("")

    def _install_online_update(self):
        script_url = ""
        if self.update_info:
            script_url = self.update_info.get("script_url") or ""
        if not script_url:
            script_url = "https://raw.githubusercontent.com/popking159/MyStreamer/main/myinstaller.sh"

        cmd = f"wget --no-check-certificate -qO - {script_url} | /bin/sh"
        write_log(f"[MyStreamer] Running online update: {cmd}")

        try:
            from Screens.Console import Console
            self.session.openWithCallback(
                self._on_update_finished,
                Console,
                title=f"Updating {PLUGIN_NAME}",
                cmdlist=[cmd],
                closeOnSuccess=False
            )
        except Exception as e:
            write_log(
                f"[MyStreamer] Screens.Console not available, running fallback: {e}")
            self._safe_update_status("Installing update...", (255, 214, 0))

            def _run():
                ret = os.system(cmd)

                def _done():
                    if ret == 0:
                        self.session.open(
                            MessageBox,
                            f"{PLUGIN_NAME} updated successfully!\nPlease restart Enigma2 (GUI).",
                            MessageBox.TYPE_INFO
                        )
                        self._safe_update_status("Up to date", (0, 230, 118))
                    else:
                        self.session.open(
                            MessageBox,
                            "Update installation failed. Please check your internet connection.",
                            MessageBox.TYPE_ERROR
                        )
                        self._safe_update_status(
                            "Update failed", (255, 50, 50))
                reactor.callFromThread(_done)
            threading.Thread(target=_run, daemon=True).start()

    def _on_update_finished(self, *args, **kwargs):
        self.session.open(
            MessageBox,
            f"{PLUGIN_NAME} update finished!\nPlease restart Enigma2 (GUI) to apply changes.",
            MessageBox.TYPE_INFO,
            timeout=10
        )
        self._safe_update_status("Update completed", (0, 230, 118))

    def open_providers_info(self):
        self.session.open(ProvidersInfoScreen)

    def close(self, *args, **kwargs):
        if hasattr(self, "anim_timer"):
            self.anim_timer.stop()
        Screen.close(self, *args, **kwargs)

    def show_info(self):
        if hasattr(self, "update_info") and self.update_info:
            remote_ver = self.update_info.get("version", "")
            if remote_ver and parse_version(remote_ver) > parse_version(PLUGIN_VERSION):
                ch = self.update_info.get("changelog", "")
                msg = (
                    f"Update Available: v{remote_ver} (Current: v{PLUGIN_VERSION})\n\n"
                )
                if ch:
                    msg += f"What's New:\n{ch}\n\n"
                msg += "Do you want to install this update now?"
                self.session.openWithCallback(
                    self._on_update_prompt_answer,
                    MessageBox,
                    msg,
                    MessageBox.TYPE_YESNO
                )
                return

        info_text = (
            f"{PLUGIN_NAME} v{PLUGIN_VERSION}\n\n"
            f"{PLUGIN_DESCRIPTION}\n\n"
            f"Author: {PLUGIN_AUTHOR}\n\n"
            f"Total Active Providers: {len(self.providers)}\n\n"
            "Quick Key Controls:\n"
            "• OK: Open Provider / Category\n"
            "• Green: Open All Providers Directory\n"
            "• Yellow: Plugin Settings\n"
            "• Blue / Info: About & Help\n"
            "• Exit: Close MyStreamer"
        )
        self.session.open(MessageBox, info_text, MessageBox.TYPE_INFO)

    def make_pic_callback(self, i):
        return lambda picInfo=None: self.show_poster(i)

    def show_poster(self, idx):
        ptr = self.picloads[idx].getData()
        if ptr:
            self[f"poster_{idx}"].instance.setPixmap(ptr)

    def apply_glow_colors(self):
        if not gRGB:
            return
        try:
            rgb = get_glow_rgb()
            color = gRGB(*rgb)
            for i in range(self.ITEMS_PER_PAGE):
                if f"sel_{i}" in self and getattr(self[f"sel_{i}"], "instance", None):
                    self[f"sel_{i}"].instance.setBackgroundColor(color)
        except Exception:
            pass

    def render_grid(self):
        self.apply_glow_colors()
        total_pages = max(
            1, (len(self.providers) + self.ITEMS_PER_PAGE - 1) // self.ITEMS_PER_PAGE)
        if "page_info" in self:
            self["page_info"].setText(
                f"Page {self.current_page + 1} / {total_pages}")
        start = self.current_page * self.ITEMS_PER_PAGE
        for i in range(self.ITEMS_PER_PAGE):
            p_idx = start + i
            if p_idx < len(self.providers):
                p = self.providers[p_idx]
                self[f"title_{i}"].setText(p["title"])
                self[f"title_{i}"].show()
                self[f"poster_{i}"].show()
                if os.path.exists(p["logo"]):
                    self.picloads[i].setPara(
                        (scale_coord(300), scale_coord(180), 1, 1, 0, 1, "#00000000"))
                    self.picloads[i].startDecode(p["logo"])
                else:
                    if getattr(self[f"poster_{i}"], "instance", None):
                        self[f"poster_{i}"].instance.setPixmap(None)
            else:
                self[f"title_{i}"].hide()
                self[f"poster_{i}"].hide()
                self[f"sel_{i}"].hide()
                if getattr(self[f"poster_{i}"], "instance", None):
                    self[f"poster_{i}"].instance.setPixmap(None)
        self.update_selection()

    def update_selection(self):
        effect = getattr(config.plugins.mystreamer, "highlight_effect", None)
        effect_val = effect.value if effect else "glow_expand"

        if effect_val == "glow_expand":
            self.current_glow_margin = 3
            self.anim_step = 0
            self.anim_timer.start(30, True)
        elif effect_val == "glow_pulse":
            self.current_glow_margin = 5
            self.anim_step = 0
            self.anim_timer.start(350, False)
        else:
            self.current_glow_margin = 7 if effect_val != "border" else 3
            self.anim_timer.stop()

        self._apply_selection_ui()
        self.update_scrollbar()

    def update_scrollbar(self):
        if not self.get("scrollbar_thumb") or not getattr(self["scrollbar_thumb"], "instance", None):
            return
        total = len(self.providers)
        is_grid = getattr(self, "is_grid", False)
        visible = self.ITEMS_PER_PAGE if is_grid else 16
        if total <= visible:
            self["scrollbar_thumb"].hide()
        else:
            self["scrollbar_thumb"].show()
            track_h = scale_coord(810) if is_grid else scale_coord(800)
            thumb_height = max(scale_coord(40), int(
                track_h * (visible / float(total))))
            scroll_range = track_h - thumb_height
            idx = self.current_index if is_grid else self["menu"].l.getCurrentSelectionIndex(
            )
            percent = float(idx) / float(total - 1) if total > 1 else 0
            thumb_x = scale_coord(1860) if is_grid else scale_coord(688)
            thumb_y = (scale_coord(150) if is_grid else scale_coord(
                160)) + int(percent * scroll_range)
            self["scrollbar_thumb"].instance.move(ePoint(thumb_x, thumb_y))
            self["scrollbar_thumb"].instance.resize(
                eSize(scale_coord(6), thumb_height))

    def _apply_selection_ui(self):
        effect = getattr(config.plugins.mystreamer, "highlight_effect", None)
        effect_val = effect.value if effect else "glow_expand"
        m = self.current_glow_margin if effect_val != "border" else 3
        local_idx = self.current_index % self.ITEMS_PER_PAGE
        start = self.current_page * self.ITEMS_PER_PAGE
        pw, ph = scale_coord(300), scale_coord(180)

        for i in range(self.ITEMS_PER_PAGE):
            p_idx = start + i
            if p_idx < len(self.providers):
                row, col = i // 5, i % 5
                x, y = scale_coord(
                    80) + col * scale_coord(340), scale_coord(150) + row * scale_coord(260)
                if i == local_idx:
                    if effect_val == "zoom":
                        self[f"sel_{i}"].instance.move(
                            ePoint(x - scale_coord(10), y - scale_coord(10)))
                        self[f"sel_{i}"].instance.resize(
                            eSize(pw + scale_coord(20), ph + scale_coord(20)))
                        self[f"sel_{i}"].show()
                        self[f"poster_{i}"].instance.move(
                            ePoint(x - scale_coord(6), y - scale_coord(6)))
                        self[f"poster_{i}"].instance.resize(
                            eSize(pw + scale_coord(12), ph + scale_coord(12)))
                    elif effect_val != "none":
                        self[f"sel_{i}"].instance.move(ePoint(x - m, y - m))
                        self[f"sel_{i}"].instance.resize(
                            eSize(pw + 2 * m, ph + 2 * m))
                        self[f"sel_{i}"].show()
                        self[f"poster_{i}"].instance.move(ePoint(x, y))
                        self[f"poster_{i}"].instance.resize(eSize(pw, ph))
                    else:
                        self[f"sel_{i}"].hide()
                        self[f"poster_{i}"].instance.move(ePoint(x, y))
                        self[f"poster_{i}"].instance.resize(eSize(pw, ph))
                else:
                    self[f"sel_{i}"].hide()
                    self[f"poster_{i}"].instance.move(ePoint(x, y))
                    self[f"poster_{i}"].instance.resize(eSize(pw, ph))
            else:
                self[f"sel_{i}"].hide()
                self[f"poster_{i}"].hide()
                self[f"title_{i}"].hide()

    def _on_anim_tick(self):
        effect = getattr(config.plugins.mystreamer, "highlight_effect", None)
        effect_val = effect.value if effect else "glow_expand"
        if effect_val == "glow_expand":
            self.anim_step += 1
            if self.anim_step == 1:
                self.current_glow_margin = 5
                self._apply_selection_ui()
                self.anim_timer.start(30, True)
            elif self.anim_step == 2:
                self.current_glow_margin = 8
                self._apply_selection_ui()
        elif effect_val == "glow_pulse":
            self.anim_step = 1 if self.anim_step == 0 else 0
            self.current_glow_margin = 8 if self.anim_step == 1 else 4
            self._apply_selection_ui()

    def move_cursor(self, delta):
        if not self.providers:
            return
        new_idx = self.current_index + delta
        if new_idx < 0:
            new_idx = 0
        if new_idx >= len(self.providers):
            new_idx = len(self.providers) - 1

        old_page = self.current_page
        self.current_index = new_idx
        self.current_page = self.current_index // self.ITEMS_PER_PAGE

        if old_page != self.current_page:
            self.render_grid()
        else:
            self.update_selection()

    def open_favorites(self):
        self.session.open(_get_favorites_screen_class())

    def open_downloads(self):
        self.session.open(DownloaderScreen)

    def on_ok_grid(self):
        if not self.providers:
            return
        provider = self.providers[self.current_index]
        if provider["id"] == "__favorites__":
            self.open_favorites()
        elif provider["id"] == "__downloads__":
            self.open_downloads()
        else:
            scraper.set_provider(provider["id"])
            if config.plugins.mystreamer.view_style.value == "backdrop_row":
                self.session.open(VStreamStyleBrowserScreen, provider["title"])
            else:
                self.session.open(CategoriesScreen, provider["title"])

    def on_ok_list(self):
        selected = self["menu"].getCurrent()
        if selected:
            item_id = selected[0][1]
            if item_id == "__favorites__":
                self.open_favorites()
                return
            elif item_id == "__downloads__":
                self.open_downloads()
                return
            provider = next(
                (item for item in self.providers if item["id"] == item_id), None)
            if provider:
                scraper.set_provider(provider["id"])
                if config.plugins.mystreamer.view_style.value == "backdrop_row":
                    self.session.open(VStreamStyleBrowserScreen, provider["title"])
                else:
                    self.session.open(CategoriesScreen, provider["title"])


# ==============================================================================
# PROVIDERS DIRECTORY & INFO SCREEN
# ==============================================================================

PROVIDER_DIRECTORY = {
    "akwam": {
        "url": "https://akwam.ss",
        "type": "أفلام ومسلسلات وعروض ومصارعة (VOD / Shows / WWE)",
        "qualities": "4K UHD, 1080p FHD, 720p HD, 480p SD",
        "features": "مشاهدة مباشرة، تحميل MP4 عالي السرعة، سيرفرات متعددة، 25 قسماً فرعياً.",
        "notes": "أضخم مكتبة عربية للأفلام والمسلسلات الأجنبية والعربية والتركية والأنمي والبرامج الوثائقية والمصارعة الحرة."
    },
    "egydead": {
        "url": "https://egydead.live",
        "type": "أفلام ومسلسلات وأنمي (VOD)",
        "qualities": "1080p FHD, 720p HD, 480p SD",
        "features": "مشاهدة سريعة، أقسام شاملة للأفلام والمسلسلات العالمية.",
        "notes": "منصة مميزة للأعمال السينمائية الأجنبية والعربية والآسيوية والأنمي المترجم."
    },
    "movizland": {
        "url": "https://movizland.vip",
        "type": "أفلام ومسلسلات أجنبية وعربية وهندية (VOD)",
        "qualities": "1080p FHD, 720p HD, 480p SD",
        "features": "سيرفرات تدفق مستقرة، سلاسل سينمائية، تصنيفات فرعية حسب الدولة والنوع.",
        "notes": "منصة موفيز لاند الرائدة في تقديم الأفلام والمسلسلات العالمية المترجمة والمدبلجة."
    },
    "cimalina": {
        "url": "https://cimalina.com",
        "type": "أفلام ومسلسلات وبرامج (VOD)",
        "qualities": "1080p, 720p, 480p",
        "features": "سيرفرات تشغيل مستقرة، روابط سريعة، تصنيفات غنية.",
        "notes": "مكتبة متنوعة للأعمال الدرامية والسينمائية التركية والهندية والعالمية."
    },
    "koorahd": {
        "url": "https://koorahd.live",
        "type": "مباريات كرة القدم وبث حي (Live Football Matches)",
        "qualities": "1080p 50fps FHD, 720p HD, SD",
        "features": "جدول مباريات اليوم والأمس والغد، قنوات متعددة، معلقين متعددين، نتائج حية.",
        "notes": "تغطية شاملة لأبرز الدوريات الأوروبية والبطولات العربية والقارية مع بث حي ومباشر."
    },
    "getkoora": {
        "url": "https://getkoora.com",
        "type": "مباريات وبطولات رياضية حية (Live Football)",
        "qualities": "FHD, HD, Multi-bitrate",
        "features": "جدول مباريات يومي، قنوات وسيرفرات بديلة للبث الحي.",
        "notes": "متابعة حية لنتائج ومباريات كرة القدم العالمية والعربية بجودات متعددة."
    },
    "shooflive": {
        "url": "https://shooflive.com",
        "type": "بث مباشر للمباريات والأحداث الرياضية",
        "qualities": "FHD, HD, SD",
        "features": "سيرفرات موازية للمباريات الهامة، بطاقات تفاعلية للفرق والنتائج.",
        "notes": "بث مباشر للقنوات الرياضية ومباريات اليوم بجودات تناسب جميع سرعات الإنترنت."
    },
    "fivetv": {
        "url": "https://5tv.org",
        "type": "مسلسلات وأفلام وبرامج (VOD)",
        "qualities": "1080p FHD, 720p HD",
        "features": "سيرفرات سريعة، تشغيل فوري، تقسيم مواسم وحلقات.",
        "notes": "بوابة درامية تقدم جديد المسلسلات العربية والتركية الحصرية."
    },
    "egybests": {
        "url": "https://egybest.net",
        "type": "أفلام ومسلسلات (VOD)",
        "qualities": "1080p, 720p, 480p",
        "features": "سيرفرات إيجي بست الشهيرة، خيارات متعددة للجودة والترجمة.",
        "notes": "المكتبة الكلاسيكية الشهيرة للأفلام والمسلسلات الأكثر شعبية."
    },
    "esheeq": {
        "url": "https://esheeq.org",
        "type": "مسلسلات وأفلام تركية مترجمة ومدبلجة (Turkish Drama)",
        "qualities": "1080p, 720p",
        "features": "تحديث مستمر للحلقات الجديدة فور عرضها، ترجمة احترافية.",
        "notes": "المزود المتخصص الأول في الدراما والمسلسلات التركية بمختلف تصنيفاتها."
    },
    "moviegate": {
        "url": "https://moviegate.vip",
        "type": "أفلام ومسلسلات ومسرحيات (VOD)",
        "qualities": "1080p FHD, 720p HD",
        "features": "مشاهدة مباشرة، سلاسل سينمائية كاملة.",
        "notes": "بوابة الأفلام الشاملة لمتابعة أحدث إصدارات السينما العالمية والعربية."
    },
    "lodynet": {
        "url": "https://lodynet.com",
        "type": "مسلسلات وأفلام هندية وآسيوية وكورية (Asian & Indian Drama)",
        "qualities": "1080p, 720p, 480p",
        "features": "ترجمة ودبلجة للأعمال الهندية والآسيوية، حلقات يومية.",
        "notes": "المزود الأكبر للدراما الهندية والمسلسلات الكورية والآسيوية المترجمة."
    },
    "okanime": {
        "url": "https://okanime.com",
        "type": "أنمي ياباني مترجم ومدبلج (Anime & Manga)",
        "qualities": "1080p FHD, 720p HD",
        "features": "حلقات أسبوعية مستمرة، مواسم كاملة، أفلام الأنمي.",
        "notes": "منصة الأنمي الرائدة لعشاق الرسوم المتحركة اليابانية والأفلام الخاصة بها."
    },
    "shahiidanime": {
        "url": "https://shahiidanime.net",
        "type": "عالم الأنمي والكرتون (Anime Series & Movies)",
        "qualities": "1080p FHD, 720p HD",
        "features": "سيرفرات سريعة، تحديث فوري للحلقات.",
        "notes": "مكتبة ضخمة لكل مسلسلات وأفلام الأنمي المترجمة والمدبلجة."
    },
    "tvsiir": {
        "url": "https://tvsiir.co",
        "type": "مباريات كرة القدم وبث حي (Live Football Matches)",
        "qualities": "1080p FHD, 720p HD, Multi-bitrate",
        "features": "جدول مباريات اليوم والأمس والغد، تعليق عربي وإنجليزي وفرنسي، بث مباشر عالي الجودة.",
        "notes": "شبكة سير تيفي (Sir TV / Hes-Goals) لنقل المباريات الأوروبية والعربية الحية بسيرفرات متعددة وجودات فائقة."
    },
    "cimalight": {
        "url": "https://cimalight.co",
        "type": "أفلام ومسلسلات وبرامج تلفزيونية (VOD / Movies / Series)",
        "qualities": "1080p FHD, 720p HD, 480p SD",
        "features": "سيرفرات متعددة (Savefiles, Uqload, Vidspeed, Byse, Vibuxer)، مواسم وحلقات كاملة.",
        "notes": "موقع سيما لايت (CimaLight) لمشاهدة وتحميل أحدث الأفلام والمسلسلات العربية والأجنبية والتركية والآسيوية بجودات متعددة."
    },
    "fushaar": {
        "url": "https://fussshaar.rest",
        "type": "أفلام ومسلسلات مترجمة ومدبلجة (VOD / Movies / Series)",
        "qualities": "1080p FHD, 720p HD, 480p SD",
        "features": "مشاهدة وتحميل مباشر، سيرفرات متعددة (Vidaraa, Savefiles, Uqload, Streamruby, Voe)، مشغل فوري.",
        "notes": "موقع فشار (Fushaar) الشهير لمشاهدة أحدث الأفلام والمسلسلات العربية والأجنبية والتركية والهندية بجودات متعددة."
    },
    "rotana": {
        "url": "https://rotana.net/ar/channels",
        "type": "قنوات تلفزيونية بث مباشر (Live TV Channels)",
        "qualities": "1080p FHD, 720p HD, Multi-bitrate",
        "features": "بث مباشر لجميع قنوات روتانا (سينما، كوميدي، دراما، كلاسيك، خليجية، كليب، موسيقى، الرسالة)، دليل البرامج الحي EPG.",
        "notes": "شبكة قنوات روتانا الفضائية الرسمية (Rotana TV) لبث الأفلام والمسلسلات والأغاني والبرامج الدينية على مدار الساعة بجودة فائقة FHD."
    },
    "oldakwam": {
        "url": "https://old.akwam.ss",
        "type": "أفلام ومسلسلات وبرامج ومصارعة (VOD / Movies / Series / Shows / Wrestling)",
        "qualities": "1080p FHD, 720p HD, 480p SD, WEB-DL, BluRay",
        "features": "سيرفرات تحميل ومشاهدة مباشرة فائقة السرعة من سيرفرات أكوام الخاصة (Downet CDN)، أرشيف كلاسيكي وضخم للأفلام والمسلسلات العربية والأجنبية والأنمي والمصارعة الحرة.",
        "notes": "الموقع الكلاسيكي القديم لشبكة أكوام (Akwam Old / موقع أكوام القديم) بأرشيفه الغني والمميز وروابط المشاهدة والتحميل المباشرة السريعة."
    },
    "roya": {
        "url": "https://roya.tv/live-stream",
        "type": "قنوات تلفزيونية وبث مباشر (Live TV Channels)",
        "qualities": "1080p FHD, 720p HD, Multi-bitrate",
        "features": "بث مباشر لجميع قنوات شبكة رؤيا وباقة الفاست FAST (رؤيا HD، دراما، كوميدي، مطبخ رؤيا، كيدز، الوثائقية، شيف مان، جلطة، وطن ع وتر، ست النكهات، الهيبة، حارة القبة، أيمن زيدان، ريد بول، مسلسلات رمضان)، ودليل البرامج الحي EPG.",
        "notes": "شبكة قنوات رؤيا الإعلامية الفضائية الرسمية (Roya Media Network) الأردنية لبث البرامج والمسلسلات والمنوعات والطبخ والأفلام الوثائقية بجودة فائقة FHD على مدار الساعة."
    },
    "cimacub": {
        "url": "https://w.cimacub.com",
        "type": "أفلام ومسلسلات وأنمي وبرامج تلفزيونية (VOD / Movies / Series / Anime)",
        "qualities": "1080p FHD, 720p HD, 480p SD",
        "features": "مشاهدة وتحميل مباشر، سيرفرات متعددة (Doodstream, Mixdrop)، مواسم وحلقات كاملة.",
        "notes": "موقع سيما كلوب (CimaClub) لمشاهدة وتحميل أحدث الأفلام والمسلسلات الأجنبية والعربية والتركية والآسيوية والأنمي بجودات متعددة."
    },
    "moviztime": {
        "url": "https://moviztime.world",
        "type": "أفلام ومسلسلات أجنبية وآسيوية وأنمي (VOD / Movies / Series / Anime)",
        "qualities": "1080p FHD, 720p HD, WEB-DL, BluRay",
        "features": "مشاهدة مباشرة فائقة السرعة عبر سيرفرات VidHLS، تصنيفات IMDb Top 250، مسلسلات وحلقات كاملة.",
        "notes": "موقع وقت الأفلام (MovizTime) لمشاهدة أحدث الأفلام والمسلسلات الأجنبية والآسيوية والأنمي المترجمة بجودة عالية."
    },
    "kirmalk": {
        "url": "https://kirmalk.com",
        "type": "أفلام ومسلسلات عربية وتركية وهندية وأجنبية (VOD / Movies / Series)",
        "qualities": "1080p FHD, 720p HD, WEB-DL",
        "features": "مشاهدة مباشرة وسريعة عبر سيرفرات متعددة (HDUp, HDVK, Ok.ru, Film77, Vidoba, VidSpeed, MP4Plus)، مسلسلات وحلقات كاملة.",
        "notes": "موقع كرمالك (Kirmalk) لمشاهدة أحدث المسلسلات المصرية والخليجية والشامية والتركية والهندية والأفلام العربية بجودة عالية."
    },
    "vstream": {
        "url": "https://api.purstream.now",
        "type": "أفلام ومسلسلات فرنسية ومتعددة اللغات (VOD / Movies / Series)",
        "qualities": "1080p FHD, 720p HD, HLS, MP4",
        "features": "كتالوج مباشر وسريع عبر API مع روابط بث مباشرة وترجمات VTT/SRT متعددة اللغات (VF / VOSTFR / EN).",
        "notes": "مصدر vStream لمشاهدة أحدث الأفلام والمسلسلات عبر api.purstream.now بدعم كامل لإضافة VSTREAM المستقلة."
    },
}


class ProvidersInfoScreen(Screen):
    def __init__(self, session):
        glow_hex = get_glow_hex()
        sel_pix = get_sel_pixmap_path(SEL_PROVIDER_INFO_PIXMAP_PATH) if os.path.exists(
            SEL_PROVIDER_INFO_PIXMAP_PATH) else get_sel_pixmap_path(SEL_PIXMAP_PATH)
        self.skin = get_adapted_skin(f"""
        <screen name="ProvidersInfoScreen" position="center,center" size="1500,890" title="All Providers" backgroundColor="#10131A" flags="wfNoBorder">
            <!-- Solid background to prevent underlying screen from showing through -->
            <eLabel position="0,0" size="1500,890" backgroundColor="#10131A" zPosition="-1" />
            <eLabel position="0,0" size="1500,4" backgroundColor="{glow_hex}" zPosition="10" />

            <!-- Header -->
            <widget name="header" position="50,25" size="850,45" font="Regular;32" foregroundColor="#E50914" transparent="1" />
            <widget name="provider_count" position="920,30" size="530,35" font="Regular;24" foregroundColor="#888888" halign="right" transparent="1" />
            <eLabel position="50,75" size="1400,2" backgroundColor="#232736" zPosition="1" />

            <!-- Providers Menu List (Left: 14 items x 50px = 700px) -->
            <widget name="menu" position="50,95" size="520,700" font="Regular;26" itemHeight="50" scrollbarMode="showNever" scrollbarWidth="6" scrollbarBorderWidth="1" scrollbarForegroundColor="#E50914" scrollbarBackgroundColor="#232736" transparent="1" zPosition="2" selectionPixmap="{sel_pix}" />
            <eLabel position="574,95" size="6,700" zPosition="2" backgroundColor="#232736" cornerRadius="3" />
            <widget name="scrollbar_thumb" position="574,95" size="6,100" backgroundColor="{glow_hex}" zPosition="3" transparent="0" cornerRadius="3" />

            <!-- Provider Details Card (Right: 700px height matching list) -->
            <eLabel position="590,95" size="860,700" backgroundColor="#181B26" cornerRadius="12" zPosition="1" />
            <eLabel position="590,95" size="860,2" backgroundColor="#2E3344" zPosition="2" />

            <!-- Provider Big Logo -->
            <widget name="provider_logo" position="630,120" size="300,180" alphatest="blend" zPosition="3" transparent="1" />

            <!-- Title & Status -->
            <widget name="provider_title" position="950,125" size="470,40" font="Regular;30" foregroundColor="#FFFFFF" transparent="1" zPosition="3" />
            <widget name="provider_status" position="950,175" size="130,32" font="Regular;18" foregroundColor="#00E676" backgroundColor="#122B1E" halign="center" valign="center" transparent="0" zPosition="3" />
            <widget name="provider_id" position="1095,175" size="325,32" font="Regular;18" foregroundColor="#888888" transparent="1" valign="center" zPosition="3" />
            <widget name="provider_url" position="950,215" size="470,30" font="Regular;20" foregroundColor="#00E5FF" transparent="1" zPosition="3" />
            <widget name="provider_version" position="950,250" size="470,28" font="Regular;18" foregroundColor="#FFD600" transparent="1" zPosition="3" />

            <!-- Card Divider -->
            <eLabel position="630,320" size="780,2" backgroundColor="#232736" zPosition="2" />

            <!-- Detailed Specs Rows -->
            <widget name="content_label" position="630,335" size="780,30" font="Regular;20" foregroundColor="#E50914" transparent="1" zPosition="3" />
            <widget name="content_val" position="630,365" size="780,50" font="Regular;20" foregroundColor="#E2E4EC" transparent="1" zPosition="3" />

            <widget name="quality_label" position="630,425" size="780,30" font="Regular;20" foregroundColor="#E50914" transparent="1" zPosition="3" />
            <widget name="quality_val" position="630,455" size="780,30" font="Regular;20" foregroundColor="#E2E4EC" transparent="1" zPosition="3" />

            <widget name="features_label" position="630,495" size="780,30" font="Regular;20" foregroundColor="#E50914" transparent="1" zPosition="3" />
            <widget name="features_val" position="630,525" size="780,50" font="Regular;20" foregroundColor="#E2E4EC" transparent="1" zPosition="3" />

            <widget name="notes_label" position="630,585" size="780,30" font="Regular;20" foregroundColor="#E50914" transparent="1" zPosition="3" />
            <widget name="notes_val" position="630,615" size="780,165" font="Regular;19" foregroundColor="#AAAAAA" transparent="1" zPosition="3" />

            <!-- Bottom Buttons in LukaTV Style: Red, Green -->
            <eLabel position="80,815" size="250,50" backgroundColor="#1a222c" cornerRadius="8" zPosition="1" />
            <eLabel position="80,859" size="250,6" backgroundColor="#e53935" cornerRadius="3" zPosition="2" />
            <widget name="key_red" position="80,815" size="250,44" font="Regular;24" halign="center" valign="center" foregroundColor="#FFFFFF" transparent="1" zPosition="3" />

            <eLabel position="360,815" size="250,50" backgroundColor="#1a222c" cornerRadius="8" zPosition="1" />
            <eLabel position="360,859" size="250,6" backgroundColor="#43a047" cornerRadius="3" zPosition="2" />
            <widget name="key_green" position="360,815" size="250,44" font="Regular;24" halign="center" valign="center" foregroundColor="#FFFFFF" transparent="1" zPosition="3" />
        </screen>
        """)
        Screen.__init__(self, session)
        self.session = session
        self.providers = [
            dict(provider, logo=os.path.join(
                CATEGORY_ICON_DIR, provider["logo"]))
            for provider in scraper.get_providers()
        ]

        self["header"] = Label("MyStreamer — Supported Providers Directory")
        self["provider_count"] = Label(
            f"Total: {len(self.providers)} Active Providers")
        self["key_red"] = Label("Back / Close")
        self["key_green"] = Label("Open Provider")
        self["scrollbar_thumb"] = Label()

        self["provider_logo"] = Pixmap()
        self["provider_title"] = Label("")
        self["provider_status"] = Label("ACTIVE")
        self["provider_id"] = Label("")
        self["provider_url"] = Label("")
        self["provider_version"] = Label("")
        self["content_label"] = Label("Supported Content:")
        self["content_val"] = Label("")
        self["quality_label"] = Label("Supported Video Qualities:")
        self["quality_val"] = Label("")
        self["features_label"] = Label("Streaming & Scraper Features:")
        self["features_val"] = Label("")
        self["notes_label"] = Label("Provider Details & Information:")
        self["notes_val"] = Label("")

        menu_items = [build_list_item(
            p["title"], p, 0xFFFFFF, 480) for p in self.providers]
        self["menu"] = ColoredMenuList(
            menu_items,
            item_height=50,
            use_sel_pixmap=True,
            sel_pixmap_path=sel_pix
        )
        self["menu"].onSelectionChanged.append(self.update_provider_details)
        self["menu"].onSelectionChanged.append(self.update_scrollbar)

        self.picload = ePicLoad()
        self.picload.PictureData.get().append(self.show_logo_cb)

        self["actions"] = ActionMap(["OkCancelActions", "ColorActions"], {
            "cancel": self.close,
            "red": self.close,
            "ok": self.open_selected_provider,
            "green": self.open_selected_provider,
        }, -1)

        self.onLayoutFinish.append(self.update_provider_details)
        self.onLayoutFinish.append(self.update_scrollbar)

    def update_scrollbar(self):
        if not self.get("scrollbar_thumb") or not getattr(self["scrollbar_thumb"], "instance", None):
            return
        total = len(self.providers)
        visible = 14
        if total <= visible:
            self["scrollbar_thumb"].hide()
        else:
            self["scrollbar_thumb"].show()
            track_h = scale_coord(700)
            thumb_height = max(scale_coord(40), int(
                track_h * (visible / float(total))))
            scroll_range = track_h - thumb_height
            idx = self["menu"].l.getCurrentSelectionIndex()
            percent = float(idx) / float(total - 1) if total > 1 else 0
            thumb_x = scale_coord(574)
            thumb_y = scale_coord(95) + int(percent * scroll_range)
            self["scrollbar_thumb"].instance.move(ePoint(thumb_x, thumb_y))
            self["scrollbar_thumb"].instance.resize(
                eSize(scale_coord(6), thumb_height))

    def show_logo_cb(self, picInfo=None):
        ptr = self.picload.getData()
        if ptr:
            self["provider_logo"].instance.setPixmap(ptr)

    def update_provider_details(self):
        sel = self["menu"].getCurrent()
        if not sel or not isinstance(sel[0][1], dict):
            return
        p = sel[0][1]
        p_id = p.get("id", "")
        info = PROVIDER_DIRECTORY.get(p_id, {})

        self["provider_title"].setText(p.get("title", ""))
        self["provider_id"].setText(f"ID: {p_id}")
        self["provider_url"].setText(info.get("url", f"https://{p_id}.com"))
        self["provider_version"].setText("Scraper: Python 3 Engine v2.0")

        self["content_val"].setText(
            info.get("type", "أفلام ومسلسلات وبرامج تلفزيونية (VOD / Movies / Series)"))
        self["quality_val"].setText(
            info.get("qualities", "1080p FHD, 720p HD, 480p SD"))
        self["features_val"].setText(
            info.get("features", "تشغيل مباشر وسريع، فك تشفير السيرفرات، جودات متعددة."))
        self["notes_val"].setText(
            info.get("notes", "مزود محتوى درامي وترفيهي مدمج ومعتمد بالكامل داخل البلجن."))

        logo_path = p.get("logo")
        if logo_path and os.path.exists(logo_path):
            self.picload.setPara(
                (scale_coord(300), scale_coord(180), 1, 1, 0, 1, "#00000000"))
            self.picload.startDecode(logo_path)
        else:
            if getattr(self["provider_logo"], "instance", None):
                self["provider_logo"].instance.setPixmap(None)

    def open_selected_provider(self):
        sel = self["menu"].getCurrent()
        if sel and isinstance(sel[0][1], dict):
            provider = sel[0][1]
            scraper.set_provider(provider["id"])
            self.session.open(CategoriesScreen, provider["title"])

# ==============================================================================
# CATEGORIES (List & Grid)
# ==============================================================================


def generate_category_grid_skin():
    glow_hex = get_glow_hex()
    bg_pix = get_background_pixmap()
    skin = '<screen name="CategoriesScreenGrid" position="center,center" size="1920,1080" title="Categories" backgroundColor="#101015" flags="wfNoBorder">\n'
    if bg_pix:
        skin += f'<ePixmap position="0,0" size="1920,1080" zPosition="-1" pixmap="{bg_pix}" alphatest="off" />\n'
    skin += f'<eLabel position="0,0" size="1920,4" backgroundColor="{glow_hex}" zPosition="10" />\n'
    skin += f'<widget name="provider_name" position="80,18" size="700,32" font="Regular;24" foregroundColor="{glow_hex}" transparent="1" zPosition="5" />\n'
    skin += '<widget name="header" position="80,50" size="1300,60" font="Regular;42" foregroundColor="#E50914" transparent="1" />\n'
    skin += '<widget name="page_info" position="1400,60" size="440,40" font="Regular;28" foregroundColor="#888888" halign="right" transparent="1" />\n'
    skin += '<eLabel position="1860,150" size="6,810" zPosition="2" backgroundColor="#2b2626" cornerRadius="3" />\n'
    skin += f'<widget name="scrollbar_thumb" position="1860,150" size="6,100" backgroundColor="{glow_hex}" zPosition="3" transparent="0" cornerRadius="3" />\n'

    for i in range(15):
        row, col = i // 5, i % 5
        x, y = 80 + col * 340, 150 + row * 260
        skin += f'<eLabel position="{x-6},{y-6}" size="272,236" backgroundColor="#151722" cornerRadius="10" zPosition="0" />\n'
        skin += f'<widget name="sel_{i}" position="{x-7},{y-7}" size="274,174" backgroundColor="{glow_hex}" zPosition="1" cornerRadius="10" />\n'
        skin += f'<widget name="poster_{i}" position="{x},{y}" size="260,160" alphatest="on" zPosition="2" />\n'
        skin += f'<widget name="title_{i}" position="{x-20},{y+168}" size="300,56" font="Regular;22" foregroundColor="#E2E4EC" halign="center" valign="top" transparent="1" zPosition="2" />\n'

    # Bottom Buttons in LukaTV Style: Red, Green, Yellow, Blue
    skin += render_lukatv_button("key_red", "#e53935", 80, 1005, 250, 50, "Regular;24")
    skin += render_lukatv_button("key_green", "#43a047", 350, 1005, 250, 50, "Regular;24")
    skin += render_lukatv_button("key_yellow", "#fdd835", 620, 1005, 250, 50, "Regular;24")
    skin += render_lukatv_button("key_blue", "#1e88e5", 890, 1005, 250, 50, "Regular;24")
    skin += '<widget name="status" position="1160,1005" size="680,44" font="Regular;22" foregroundColor="#888888" halign="right" valign="center" transparent="1" zPosition="3" />\n'
    skin += '</screen>'
    return get_adapted_skin(skin)


def generate_category_list_skin():
    glow_hex = get_glow_hex()
    bg_pix = get_background_pixmap()
    sel_pix = get_sel_pixmap_path(SEL_PIXMAP_PATH) if os.path.exists(
        SEL_PIXMAP_PATH) else get_sel_pixmap_path("/usr/lib/enigma2/python/Plugins/Extensions/MyStreamer/img/sel60050.png")
    skin = '<screen name="CategoriesScreenList" position="center,center" size="1920,1080" title="Categories" backgroundColor="#101015" flags="wfNoBorder">\n'
    if bg_pix:
        skin += f'<ePixmap position="0,0" size="1920,1080" zPosition="-1" pixmap="{bg_pix}" alphatest="off" />\n'
    skin += f'<eLabel position="0,0" size="1920,4" backgroundColor="{glow_hex}" zPosition="10" />\n'
    skin += f'<widget name="provider_name" position="80,18" size="700,32" font="Regular;24" foregroundColor="{glow_hex}" transparent="1" zPosition="5" />\n'
    skin += '<widget name="header" position="80,50" size="1760,60" font="Regular;42" foregroundColor="#E50914" transparent="1" />\n'
    skin += '<eLabel name="" position="74,152" size="626,816" zPosition="1" cornerRadius="10" backgroundColor="#1e1e26" />\n'
    skin += f'<widget name="menu" position="80,160" size="600,800" font="Regular;28" itemHeight="50" enableWrapAround="1" transparent="0" backgroundColor="#1e1e26" scrollbarMode="showNever" zPosition="2" selectionPixmap="{sel_pix}" />\n'
    skin += '<eLabel position="688,160" size="6,800" zPosition="2" backgroundColor="#2b2626" cornerRadius="3" />\n'
    skin += f'<widget name="scrollbar_thumb" position="688,160" size="6,100" backgroundColor="{glow_hex}" zPosition="3" transparent="0" cornerRadius="3" />\n'

    # Bottom Buttons in LukaTV Style: Red, Green, Yellow, Blue
    skin += render_lukatv_button("key_red", "#e53935", 80, 1005, 250, 50, "Regular;24")
    skin += render_lukatv_button("key_green", "#43a047", 350, 1005, 250, 50, "Regular;24")
    skin += render_lukatv_button("key_yellow", "#fdd835", 620, 1005, 250, 50, "Regular;24")
    skin += render_lukatv_button("key_blue", "#1e88e5", 890, 1005, 250, 50, "Regular;24")
    skin += '<widget name="status" position="1160,1005" size="680,44" font="Regular;22" foregroundColor="#888888" halign="right" valign="center" transparent="1" zPosition="3" />\n'
    skin += '</screen>'
    return get_adapted_skin(skin)


class CategoriesScreen(Screen):
    def __init__(self, session, provider_name):
        self.is_grid = config.plugins.mystreamer.view_style.value in ("grid", "backdrop_row")
        self.ITEMS_PER_PAGE = 15
        self.cols = 5
        if self.is_grid:
            self.skin = generate_category_grid_skin()
        else:
            self.skin = generate_category_list_skin()
        Screen.__init__(self, session)
        self.session = session
        self["provider_name"] = Label(
            f"Provider: {get_active_provider_title()}")
        self["header"] = Label(provider_name)
        self["status"] = Label("Loading...")
        self["page_info"] = Label("")
        self["scrollbar_thumb"] = Label()
        self["key_red"] = Label("Exit")
        self["key_green"] = Label("Open")
        self["key_yellow"] = Label("Settings")
        self["key_blue"] = Label("Search")
        self.cats = []
        self.current_index = 0
        self.current_page = 0

        if self.is_grid:
            self.picloads = []
            self.anim_timer = eTimer()
            self.anim_timer.callback.append(self._on_anim_tick)
            self.current_glow_margin = 7
            self.anim_step = 0
            for i in range(self.ITEMS_PER_PAGE):
                self[f"sel_{i}"] = Label()
                self[f"sel_{i}"].hide()
                self[f"poster_{i}"] = Pixmap()
                self[f"title_{i}"] = Label()
                pl = ePicLoad()
                pl.PictureData.get().append(self.make_pic_callback(i))
                self.picloads.append(pl)

            self["actions"] = ActionMap(["DirectionActions", "OkCancelActions", "ColorActions", "ChannelSelectBaseActions"], {
                "ok": self.select_category_grid, "cancel": self.close,
                "red": self.close, "green": self.select_category_grid,
                "yellow": self.open_settings, "blue": self.open_search,
                "left": lambda: self.move_cursor(-1), "right": lambda: self.move_cursor(1),
                "up": lambda: self.move_cursor(-self.cols), "down": lambda: self.move_cursor(self.cols),
                "nextBouquet": lambda: self.move_cursor(self.ITEMS_PER_PAGE), "prevBouquet": lambda: self.move_cursor(-self.ITEMS_PER_PAGE)
            }, -1)
        else:
            self["menu"] = ColoredMenuList([], item_height=50)
            self["menu"].onSelectionChanged.append(self.update_scrollbar)
            self["actions"] = ActionMap(["OkCancelActions", "ColorActions"], {
                "ok": self.select_category_list, "cancel": self.close,
                "red": self.close, "green": self.select_category_list,
                "yellow": self.open_settings, "blue": self.open_search}, -1)

        self.onLayoutFinish.extend(
            (self.enable_title_wrap, self.fetch_categories))

    def enable_title_wrap(self):
        if self.is_grid:
            for i in range(self.ITEMS_PER_PAGE):
                if f"title_{i}" in self:
                    set_label_wrap(self[f"title_{i}"], True)

    def close(self, *args, **kwargs):
        if hasattr(self, "anim_timer"):
            self.anim_timer.stop()
        Screen.close(self, *args, **kwargs)

    def make_pic_callback(self, i):
        return lambda picInfo=None: self.show_poster(i)

    def show_poster(self, idx):
        ptr = self.picloads[idx].getData()
        if ptr:
            self[f"poster_{idx}"].instance.setPixmap(ptr)

    def apply_glow_colors(self):
        if not gRGB:
            return
        try:
            rgb = get_glow_rgb()
            color = gRGB(*rgb)
            for i in range(self.ITEMS_PER_PAGE):
                if f"sel_{i}" in self and getattr(self[f"sel_{i}"], "instance", None):
                    self[f"sel_{i}"].instance.setBackgroundColor(color)
        except Exception:
            pass

    def move_cursor(self, delta):
        if not self.cats:
            return
        new_idx = self.current_index + delta
        if new_idx < 0:
            new_idx = 0
        if new_idx >= len(self.cats):
            new_idx = len(self.cats) - 1

        old_page = self.current_page
        self.current_index = new_idx
        self.current_page = self.current_index // self.ITEMS_PER_PAGE

        if old_page != self.current_page:
            self.render_grid_page()
        else:
            self.update_selection()

    def update_scrollbar(self):
        if not self.get("scrollbar_thumb") or not getattr(self["scrollbar_thumb"], "instance", None):
            return
        total = len(self.cats)
        is_grid = getattr(self, "is_grid", False)
        visible = self.ITEMS_PER_PAGE if is_grid else 16
        if total <= visible:
            self["scrollbar_thumb"].hide()
        else:
            self["scrollbar_thumb"].show()
            track_h = scale_coord(810 if is_grid else 800)
            thumb_height = max(scale_coord(40), int(
                track_h * (visible / float(total))))
            scroll_range = track_h - thumb_height
            idx = self.current_index if is_grid else self["menu"].l.getCurrentSelectionIndex(
            )
            percent = float(idx) / float(total - 1) if total > 1 else 0
            thumb_x = scale_coord(1860 if is_grid else 688)
            thumb_y = scale_coord(150 if is_grid else 160) + \
                int(percent * scroll_range)
            self["scrollbar_thumb"].instance.move(ePoint(thumb_x, thumb_y))
            self["scrollbar_thumb"].instance.resize(
                eSize(scale_coord(6), thumb_height))

    def update_selection(self):
        if not self.is_grid:
            self.update_scrollbar()
            return
        effect = getattr(config.plugins.mystreamer, "highlight_effect", None)
        effect_val = effect.value if effect else "glow_expand"

        if effect_val == "glow_expand":
            self.current_glow_margin = 3
            self.anim_step = 0
            self.anim_timer.start(30, True)
        elif effect_val == "glow_pulse":
            self.current_glow_margin = 5
            self.anim_step = 0
            self.anim_timer.start(350, False)
        else:
            self.current_glow_margin = 7 if effect_val != "border" else 3
            self.anim_timer.stop()

        self._apply_selection_ui()
        self.update_scrollbar()

    def _apply_selection_ui(self):
        if not self.is_grid:
            return
        effect = getattr(config.plugins.mystreamer, "highlight_effect", None)
        effect_val = effect.value if effect else "glow_expand"
        m = scale_coord(
            self.current_glow_margin if effect_val != "border" else 3)
        local_idx = self.current_index % self.ITEMS_PER_PAGE
        start = self.current_page * self.ITEMS_PER_PAGE

        for i in range(self.ITEMS_PER_PAGE):
            cat_idx = start + i
            if cat_idx < len(self.cats):
                row, col = i // 5, i % 5
                x, y = scale_coord(
                    80 + col * 340), scale_coord(150 + row * 260)
                if i == local_idx:
                    if effect_val == "zoom":
                        self[f"sel_{i}"].instance.move(
                            ePoint(x - scale_coord(10), y - scale_coord(10)))
                        self[f"sel_{i}"].instance.resize(
                            eSize(scale_coord(280), scale_coord(180)))
                        self[f"sel_{i}"].show()
                        self[f"poster_{i}"].instance.move(
                            ePoint(x - scale_coord(5), y - scale_coord(5)))
                        self[f"poster_{i}"].instance.resize(
                            eSize(scale_coord(270), scale_coord(170)))
                    elif effect_val != "none":
                        self[f"sel_{i}"].instance.move(ePoint(x - m, y - m))
                        self[f"sel_{i}"].instance.resize(
                            eSize(scale_coord(260) + 2 * m, scale_coord(160) + 2 * m))
                        self[f"sel_{i}"].show()
                        self[f"poster_{i}"].instance.move(ePoint(x, y))
                        self[f"poster_{i}"].instance.resize(
                            eSize(scale_coord(260), scale_coord(160)))
                    else:
                        self[f"sel_{i}"].hide()
                        self[f"poster_{i}"].instance.move(ePoint(x, y))
                        self[f"poster_{i}"].instance.resize(
                            eSize(scale_coord(260), scale_coord(160)))
                else:
                    self[f"sel_{i}"].hide()
                    self[f"poster_{i}"].instance.move(ePoint(x, y))
                    self[f"poster_{i}"].instance.resize(
                        eSize(scale_coord(260), scale_coord(160)))

    def _on_anim_tick(self):
        effect = getattr(config.plugins.mystreamer, "highlight_effect", None)
        effect_val = effect.value if effect else "glow_expand"
        if effect_val == "glow_expand":
            self.anim_step += 1
            if self.anim_step == 1:
                self.current_glow_margin = 5
                self._apply_selection_ui()
                self.anim_timer.start(30, True)
            elif self.anim_step == 2:
                self.current_glow_margin = 8
                self._apply_selection_ui()
        elif effect_val == "glow_pulse":
            self.anim_step = 1 if self.anim_step == 0 else 0
            self.current_glow_margin = 8 if self.anim_step == 1 else 4
            self._apply_selection_ui()

    def fetch_categories(self):
        threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self):
        cats = scraper.get_categories()
        reactor.callFromThread(self._update_ui, cats)

    def render_grid_page(self):
        self.apply_glow_colors()
        total_pages = max(
            1, (len(self.cats) + self.ITEMS_PER_PAGE - 1) // self.ITEMS_PER_PAGE)
        self["page_info"].setText(
            f"Page {self.current_page + 1} / {total_pages}")
        start = self.current_page * self.ITEMS_PER_PAGE
        for i in range(self.ITEMS_PER_PAGE):
            cat_idx = start + i
            if cat_idx < len(self.cats):
                c = self.cats[cat_idx]
                self[f"title_{i}"].setText(c["title"])
                self[f"title_{i}"].show()
                self[f"poster_{i}"].show()
                logo_path = get_category_logo_path(c)
                if os.path.exists(logo_path):
                    self.picloads[i].setPara(
                        (scale_coord(270), scale_coord(170), 1, 1, 0, 1, "#00000000"))
                    self.picloads[i].startDecode(logo_path)
                else:
                    self[f"poster_{i}"].instance.setPixmap(None)
            else:
                self[f"title_{i}"].hide()
                self[f"poster_{i}"].hide()
                self[f"sel_{i}"].hide()
        self.update_selection()

    def _update_ui(self, cats):
        self.cats = cats
        self.current_index = 0
        self.current_page = 0
        if self.is_grid:
            self.render_grid_page()
        else:
            self["menu"].l.setList([build_category_item(c) for c in cats])
            self.update_scrollbar()

        self["status"].setText(
            f"{len(cats)} Categories" if cats else "No categories found")

    def select_category_grid(self):
        if not self.cats or self.current_index >= len(self.cats):
            return
        c = self.cats[self.current_index]
        if is_live_matches_category(c.get("title"), c.get("url")):
            self.session.open(LiveEventsScreen, c["title"], c["url"])
            return
        self.session.open(_get_item_screen_class(), c["title"], c["url"])

    def select_category_list(self):
        sel = self["menu"].getCurrent()
        if sel:
            title, url = sel[0][1]
            if is_live_matches_category(title, url):
                self.session.open(LiveEventsScreen, title, url)
                return
            self.session.open(_get_item_screen_class(), title, url)

    def open_settings(self):
        self.session.open(MyStreamerSettings)

    def open_search(self):
        try:
            from .keyboard import MyStreamerKeyboard
        except Exception:
            from Screens.VirtualKeyBoard import VirtualKeyBoard as MyStreamerKeyboard
        p_title = get_active_provider_title()
        self.session.openWithCallback(
            self.on_search_submitted,
            MyStreamerKeyboard,
            title=f"Search in {p_title}",
            text=""
        )

    def on_search_submitted(self, query):
        if not query or not str(query).strip():
            return
        query_str = str(query).strip()
        try:
            from .keyboard import add_search_history
            add_search_history(query_str)
        except Exception:
            pass
        write_log(
            f"CategoriesScreen search submitted: '{query_str}' for provider '{scraper.get_provider_id()}'")
        search_url = scraper.get_search_url(query_str)
        if not search_url:
            search_url = f"search://{scraper.get_provider_id()}/{urllib.parse.quote(query_str)}"
        self.session.open(_get_item_screen_class(), f"Search: {query_str}", search_url)

# ==============================================================================
# PARAMETRIZED GRID SYSTEM (Core Engine for both Items and Episodes)
# ==============================================================================


class BaseGridScreen(Screen):
    """A highly dynamic grid engine parameterized for both Movie and Episode poster sizes."""

    def __init__(self, session, title, items_per_page, cols, grid_x, grid_y, col_w, row_h, p_w, p_h, z_w, z_h, skin_xml):
        self.skin = skin_xml
        Screen.__init__(self, session)
        self.session = session

        self.ITEMS_PER_PAGE = items_per_page
        self.cols = cols
        self.grid_x = scale_coord(grid_x)
        self.grid_y = scale_coord(grid_y)
        self.col_w = scale_coord(col_w)
        self.row_h = scale_coord(row_h)
        self.p_w = scale_coord(p_w)
        self.p_h = scale_coord(p_h)
        self.z_w = scale_coord(z_w)
        self.z_h = scale_coord(z_h)
        self.is_grid = True

        self["header"] = Label(title)
        self["provider_name"] = Label(
            f"Provider: {get_active_provider_title()}")
        self["clock"] = Label("")
        self["page_info"] = Label("")
        self["status"] = Label("Loading...")
        self["scrollbar_thumb"] = Label()
        self["key_red"] = Label("Back")
        self["key_yellow"] = Label("FAV")

        self.grid_items = []
        self.current_index = 0
        self.current_page = 0
        self.prev_local_idx = None
        self.page_token = 0
        self.picloads = []

        self.anim_timer = eTimer()
        self.anim_timer.callback.append(self._on_anim_tick)
        self.current_glow_margin = 7
        self.anim_step = 0

        for i in range(self.ITEMS_PER_PAGE):
            self[f"sel_{i}"] = Label()
            self[f"sel_{i}"].hide()
            self[f"poster_{i}"] = Pixmap()
            self[f"fav_{i}"] = Pixmap()
            self[f"fav_{i}"].hide()
            self[f"quality_{i}"] = Label()
            self[f"rating_{i}"] = Label()
            self[f"title_{i}"] = Label()

            pl = ePicLoad()
            pl.PictureData.get().append(self.make_pic_callback(i))
            self.picloads.append(pl)

        self["actions"] = ActionMap(["DirectionActions", "OkCancelActions", "ColorActions", "ChannelSelectBaseActions"], {
            "ok": self.on_ok, "cancel": self.close, "red": self.close, "yellow": self.toggle_fav,
            "left": lambda: self.move_cursor(-1), "right": lambda: self.move_cursor(1),
            "up": lambda: self.move_cursor(-self.cols), "down": lambda: self.move_cursor(self.cols),
            "nextBouquet": lambda: self.move_cursor(self.ITEMS_PER_PAGE), "prevBouquet": lambda: self.move_cursor(-self.ITEMS_PER_PAGE)
        }, -1)

        self.clock_timer = eTimer()
        self.clock_timer.callback.append(self.update_clock)
        self.onLayoutFinish.extend((self.start_clock, self.load_data))
        self.onClose.extend((self.clock_timer.stop, self.anim_timer.stop))

    def close(self, *args, **kwargs):
        self.page_token = getattr(self, "page_token", 0) + 1
        if hasattr(self, "anim_timer"):
            self.anim_timer.stop()
        if hasattr(self, "clock_timer"):
            self.clock_timer.stop()
        for pl in getattr(self, "picloads", []):
            try:
                pl.PictureData.get().remove()
            except Exception:
                pass
        Screen.close(self, *args, **kwargs)

    def start_clock(self):
        self.update_clock()
        self.clock_timer.start(1000, False)

    def update_clock(self):
        self["clock"].setText(datetime.now().strftime("%H:%M:%S"))

    def make_pic_callback(self, i):
        return lambda picInfo=None: self.show_poster(i)

    def apply_glow_colors(self):
        if not gRGB:
            return
        try:
            rgb = get_glow_rgb()
            color = gRGB(*rgb)
            for i in range(self.ITEMS_PER_PAGE):
                if f"sel_{i}" in self and getattr(self[f"sel_{i}"], "instance", None):
                    self[f"sel_{i}"].instance.setBackgroundColor(color)
        except Exception:
            pass

    def move_cursor(self, delta):
        if not self.grid_items:
            return
        new_idx = self.current_index + delta
        if new_idx < 0:
            new_idx = 0
        if new_idx >= len(self.grid_items):
            new_idx = len(self.grid_items) - 1

        old_page = self.current_page
        self.current_index = new_idx
        self.current_page = self.current_index // self.ITEMS_PER_PAGE

        if old_page != self.current_page:
            self.render_page()
        else:
            self.update_selection()

    def update_selection(self):
        effect = getattr(config.plugins.mystreamer, "highlight_effect", None)
        effect_val = effect.value if effect else "glow_expand"

        if effect_val == "glow_expand":
            self.current_glow_margin = 3
            self.anim_step = 0
            self.anim_timer.start(30, True)
        elif effect_val == "glow_pulse":
            self.current_glow_margin = 5
            self.anim_step = 0
            self.anim_timer.start(350, False)
        else:
            self.current_glow_margin = 7 if effect_val != "border" else 3
            self.anim_timer.stop()

        self._apply_selection_ui()

        if self.grid_items and 0 <= self.current_index < len(self.grid_items):
            item = self.grid_items[self.current_index]
            self["status"].setText(
                f"OK: Select | Exit: Back | {item.get('title', '')}")
            if "key_yellow" in self:
                if item.get("type") != "pagination":
                    is_fav = is_favorite(item)
                    self["key_yellow"].setText("UNFAV" if is_fav else "FAV")
                else:
                    self["key_yellow"].setText("")
        self.update_scrollbar()

    def toggle_fav(self):
        if not self.grid_items or self.current_index >= len(self.grid_items):
            return
        item = self.grid_items[self.current_index]
        if item.get("type") == "pagination":
            return
        now_fav = toggle_favorite(item)
        local_idx = self.current_index % self.ITEMS_PER_PAGE
        if f"fav_{local_idx}" in self and getattr(self[f"fav_{local_idx}"], "instance", None):
            if now_fav:
                self[f"fav_{local_idx}"].show()
            else:
                self[f"fav_{local_idx}"].hide()
        if "key_yellow" in self:
            self["key_yellow"].setText("UNFAV" if now_fav else "FAV")
        self["status"].setText(
            f"{'Added to' if now_fav else 'Removed from'} Favorites: {item.get('title', '')}")
        if getattr(self, "is_favorites_view", False):
            self.load_favorites()

    def _apply_selection_ui(self):
        local_idx = self.current_index % self.ITEMS_PER_PAGE
        prev_idx = getattr(self, "prev_local_idx", None)
        if prev_idx is not None and prev_idx != local_idx and prev_idx < self.ITEMS_PER_PAGE:
            self.zoom_item(prev_idx, False)
        self.zoom_item(local_idx, True)
        self.prev_local_idx = local_idx

    def _on_anim_tick(self):
        effect = getattr(config.plugins.mystreamer, "highlight_effect", None)
        effect_val = effect.value if effect else "glow_expand"
        local_idx = self.current_index % self.ITEMS_PER_PAGE
        if effect_val == "glow_expand":
            self.anim_step += 1
            if self.anim_step == 1:
                self.current_glow_margin = 5
                self.zoom_item(local_idx, True)
                self.anim_timer.start(30, True)
            elif self.anim_step == 2:
                self.current_glow_margin = 8
                self.zoom_item(local_idx, True)
        elif effect_val == "glow_pulse":
            self.anim_step = 1 if self.anim_step == 0 else 0
            self.current_glow_margin = 8 if self.anim_step == 1 else 4
            self.zoom_item(local_idx, True)

    def update_scrollbar(self):
        if not self.get("scrollbar_thumb") or not getattr(self["scrollbar_thumb"], "instance", None):
            return
        total = len(self.grid_items)
        visible = self.ITEMS_PER_PAGE
        if total <= visible:
            self["scrollbar_thumb"].hide()
        else:
            self["scrollbar_thumb"].show()
            track_h = scale_coord(820)
            thumb_height = max(scale_coord(40), int(
                track_h * (visible / float(total))))
            scroll_range = track_h - thumb_height
            percent = float(self.current_index) / \
                float(total - 1) if total > 1 else 0
            thumb_x = scale_coord(1860)
            thumb_y = self.grid_y + int(percent * scroll_range)
            self["scrollbar_thumb"].instance.move(ePoint(thumb_x, thumb_y))
            self["scrollbar_thumb"].instance.resize(
                eSize(scale_coord(6), thumb_height))

    def zoom_item(self, i, zoomed):
        if i >= self.ITEMS_PER_PAGE:
            return
        sel_widget = self.get(f"sel_{i}")
        if not sel_widget or not getattr(sel_widget, "instance", None):
            return
        effect = getattr(config.plugins.mystreamer, "highlight_effect", None)
        effect_val = effect.value if effect else "glow_expand"
        m = scale_coord(
            self.current_glow_margin if effect_val != "border" else 3)

        row, col = i // self.cols, i % self.cols
        x, y = self.grid_x + col * self.col_w, self.grid_y + row * self.row_h

        if zoomed:
            if effect_val == "zoom":
                dx = (self.z_w - self.p_w) // 2
                dy = (self.z_h - self.p_h) // 2
                zx = x - dx
                zy = y - dy
                p_widget = self.get(f"poster_{i}")
                if p_widget and getattr(p_widget, "instance", None):
                    p_widget.instance.move(ePoint(zx, zy))
                    p_widget.instance.resize(eSize(self.z_w, self.z_h))
                sel_widget.instance.move(
                    ePoint(zx - scale_coord(4), zy - scale_coord(4)))
                sel_widget.instance.resize(
                    eSize(self.z_w + scale_coord(8), self.z_h + scale_coord(8)))
                sel_widget.show()
                q_widget = self.get(f"quality_{i}")
                if q_widget and getattr(q_widget, "instance", None):
                    q_widget.instance.move(
                        ePoint(zx + scale_coord(5), zy + scale_coord(5)))
                r_widget = self.get(f"rating_{i}")
                if r_widget and getattr(r_widget, "instance", None):
                    r_widget.instance.move(
                        ePoint(zx + self.z_w - scale_coord(85), zy + scale_coord(5)))
            elif effect_val != "none":
                sel_widget.instance.move(ePoint(x - m, y - m))
                sel_widget.instance.resize(
                    eSize(self.p_w + 2 * m, self.p_h + 2 * m))
                sel_widget.show()
            else:
                sel_widget.hide()
        else:
            sel_widget.hide()
            if effect_val == "zoom":
                p_widget = self.get(f"poster_{i}")
                if p_widget and getattr(p_widget, "instance", None):
                    p_widget.instance.move(ePoint(x, y))
                    p_widget.instance.resize(eSize(self.p_w, self.p_h))
                q_widget = self.get(f"quality_{i}")
                if q_widget and getattr(q_widget, "instance", None):
                    q_widget.instance.move(
                        ePoint(x + scale_coord(5), y + scale_coord(5)))
                r_widget = self.get(f"rating_{i}")
                if r_widget and getattr(r_widget, "instance", None):
                    r_widget.instance.move(
                        ePoint(x + self.p_w - scale_coord(85), y + scale_coord(5)))

    def render_page(self):
        self.prev_local_idx = None
        self.page_token = getattr(self, "page_token", 0) + 1
        curr_token = self.page_token
        self.apply_glow_colors()
        start = self.current_page * self.ITEMS_PER_PAGE
        end = start + self.ITEMS_PER_PAGE
        page_items = self.grid_items[start:end]
        total_pages = max(
            1, (len(self.grid_items) + self.ITEMS_PER_PAGE - 1) // self.ITEMS_PER_PAGE)
        self["page_info"].setText(
            f"Page {self.current_page + 1} / {total_pages}")

        for i in range(self.ITEMS_PER_PAGE):
            if getattr(self.get(f"sel_{i}"), "instance", None):
                self[f"sel_{i}"].hide()
            if i < len(page_items):
                item = page_items[i]
                if item.get("type") == "pagination":
                    self[f"title_{i}"].setText("<< PREV PAGE" if item.get(
                        "direction") == "prev" else "NEXT PAGE >>")
                else:
                    self[f"title_{i}"].setText(item.get("title", ""))

                q = item.get("quality", "")
                if q and q != "N/A":
                    self[f"quality_{i}"].setText(q)
                    self[f"quality_{i}"].show()
                else:
                    self[f"quality_{i}"].hide()

                r = item.get("rating", "")
                if r and r != "N/A":
                    self[f"rating_{i}"].setText(f"★ {r}")
                    self[f"rating_{i}"].show()
                else:
                    self[f"rating_{i}"].hide()

                if item.get("type") != "pagination" and is_favorite(item):
                    if f"fav_{i}" in self and getattr(self[f"fav_{i}"], "instance", None):
                        self[f"fav_{i}"].show()
                else:
                    if f"fav_{i}" in self and getattr(self[f"fav_{i}"], "instance", None):
                        self[f"fav_{i}"].hide()

                poster_url = item.get("poster")
                p_widget = self.get(f"poster_{i}")
                if p_widget and getattr(p_widget, "instance", None):
                    p_widget.instance.setPixmap(None)
                if item.get("type") == "pagination":
                    direction = item.get("direction", "next")
                    pag_path = PREV_PAGE_PIXMAP_PATH if direction == "prev" else NEXT_PAGE_PIXMAP_PATH
                    if os.path.exists(pag_path):
                        self._decode_poster(i, pag_path, curr_token)
                elif poster_url:
                    cached = item.get("cached_poster")
                    if cached and os.path.exists(cached) and os.path.getsize(cached) > 1000:
                        self._decode_poster(i, cached, curr_token)
                    else:
                        threading.Thread(target=self.download_grid_poster, args=(
                            i, poster_url, curr_token), daemon=True).start()
            else:
                self[f"title_{i}"].setText("")
                self[f"quality_{i}"].hide()
                self[f"rating_{i}"].hide()
                if f"fav_{i}" in self and getattr(self[f"fav_{i}"], "instance", None):
                    self[f"fav_{i}"].hide()
                p_widget = self.get(f"poster_{i}")
                if p_widget and getattr(p_widget, "instance", None):
                    p_widget.instance.setPixmap(None)

        self.update_selection()

    def download_grid_poster(self, idx, url, token=None):
        try:
            if token is not None and getattr(self, "page_token", 0) != token:
                return
            h = hashlib.md5(url.encode("utf-8")).hexdigest()[:12]
            path = os.path.join(POSTER_CACHE_DIR, f"poster_{h}.jpg")
            start = self.current_page * self.ITEMS_PER_PAGE
            if start + idx < len(self.grid_items):
                self.grid_items[start + idx]["cached_poster"] = path

            path_lock = _get_poster_path_lock(path)
            with path_lock:
                if os.path.exists(path) and os.path.getsize(path) > 1000:
                    ensure_file_is_valid_jpeg(path)
                    if token is None or getattr(self, "page_token", 0) == token:
                        reactor.callFromThread(
                            self._decode_poster, idx, path, token)
                    return

                r = _fetch_poster_response(url, timeout=10)
                if r.status_code == 200 and len(r.content) > 1000:
                    content = ensure_solid_poster(
                        r.content, target_size=(self.p_w, self.p_h))
                    tmp_path = f"{path}.{threading.get_ident()}.tmp"
                    with open(tmp_path, "wb") as f:
                        f.write(content)
                    ensure_file_is_valid_jpeg(tmp_path)
                    os.replace(tmp_path, path)
                    if token is None or getattr(self, "page_token", 0) == token:
                        reactor.callFromThread(
                            self._decode_poster, idx, path, token)
        except Exception:
            pass

    def _decode_poster(self, idx, path, token=None):
        if token is not None and getattr(self, "page_token", 0) != token:
            return
        if idx >= len(self.picloads):
            return
        ensure_file_is_valid_jpeg(path)
        self.picloads[idx].setPara(
            (self.p_w, self.p_h, 1, 1, 0, 1, "#00000000"))
        self.picloads[idx].startDecode(path)

    def show_poster(self, idx):
        ptr = self.picloads[idx].getData()
        if ptr:
            self[f"poster_{idx}"].instance.setPixmap(ptr)

    def load_data(self):
        pass

    def on_ok(self):
        if not self.grid_items:
            return
        item = self.grid_items[self.current_index]
        if item.get("type") == "pagination":
            self.handle_pagination(item["url"])
        elif item.get("type") == "series" or item.get("is_series"):
            self.session.open(_get_episode_screen_class(), item)
        else:
            self.session.open(ItemDetailScreen, item)

# Item Grid Skin (12 Items, 6 cols, 2 rows, 228x333 posters)


def generate_item_grid_skin():
    glow_hex = get_glow_hex()
    bg_pix = get_background_pixmap()
    skin = '<screen name="ItemGridScreen" position="center,center" size="1920,1080" backgroundColor="#101015" flags="wfNoBorder">\n'
    if bg_pix:
        skin += f'<ePixmap position="0,0" size="1920,1080" zPosition="-1" pixmap="{bg_pix}" alphatest="off" />\n'
    skin += f'<eLabel position="0,0" size="1920,4" backgroundColor="{glow_hex}" zPosition="10" />\n'
    skin += f'<widget name="provider_name" position="80,18" size="700,32" font="Regular;24" foregroundColor="{glow_hex}" transparent="1" zPosition="5" />\n'
    skin += f'<widget name="clock" position="1580,20" size="260,36" font="Regular;30" foregroundColor="{glow_hex}" transparent="1" />\n'
    skin += f'<widget name="header" position="80,55" size="1300,60" font="Regular;42" foregroundColor="{glow_hex}" transparent="1" />\n'
    skin += '<widget name="page_info" position="1400,60" size="440,40" font="Regular;28" foregroundColor="#888888" halign="right" transparent="1" />\n'
    skin += '<eLabel position="1860,160" size="6,820" zPosition="2" backgroundColor="#2b2626" cornerRadius="3" />\n'
    skin += f'<widget name="scrollbar_thumb" position="1860,160" size="6,100" backgroundColor="{glow_hex}" zPosition="3" transparent="0" cornerRadius="3" />\n'

    for i in range(12):
        row, col = i // 6, i % 6
        x, y = 80 + col * 290, 160 + row * 410
        skin += f'<eLabel position="{x-6},{y-6}" size="240,404" backgroundColor="#151722" cornerRadius="10" zPosition="0" />\n'
        skin += f'<widget name="sel_{i}" position="{x-7},{y-7}" size="242,347" backgroundColor="{glow_hex}" zPosition="1" cornerRadius="10" />\n'
        skin += f'<widget name="poster_{i}" position="{x},{y}" size="228,333" alphatest="on" zPosition="2" />\n'
        skin += f'<widget name="fav_{i}" position="{x+180},{y+8}" size="40,40" pixmap="{FAV_HEART_PATH}" alphatest="blend" zPosition="5" />\n'
        skin += f'<widget name="quality_{i}" position="{x+6},{y+6}" size="76,26" font="Regular;18" backgroundColor="#151722" foregroundColor="#00E5FF" halign="center" valign="center" zPosition="3" transparent="0" cornerRadius="4" />\n'
        skin += f'<widget name="rating_{i}" position="{x+146},{y+6}" size="76,26" font="Regular;18" backgroundColor="#151722" foregroundColor="#FFB800" halign="center" valign="center" zPosition="3" transparent="0" cornerRadius="4" />\n'
        skin += f'<widget name="title_{i}" position="{x-4},{y+340}" size="236,54" font="Regular;21" foregroundColor="#E2E4EC" halign="center" valign="top" transparent="1" zPosition="2" />\n'

    # Bottom Buttons in LukaTV Style: Red, Yellow
    skin += render_lukatv_button("key_red", "#e53935", 80, 1005, 250, 50, "Regular;24")
    skin += render_lukatv_button("key_yellow", "#fdd835", 350, 1005, 250, 50, "Regular;24")
    skin += '<widget name="status" position="620,1005" size="1220,44" font="Regular;22" foregroundColor="#888888" halign="right" valign="center" transparent="1" zPosition="3" />\n'
    skin += '</screen>'
    return get_adapted_skin(skin)


class ItemGridScreen(BaseGridScreen):
    def __init__(self, session, cat_title, cat_url):
        self.cat_url = cat_url
        skin = generate_item_grid_skin()
        BaseGridScreen.__init__(self, session, cat_title, items_per_page=12, cols=6, grid_x=80,
                                grid_y=160, col_w=290, row_h=410, p_w=228, p_h=333, z_w=248, z_h=353, skin_xml=skin)

    def load_data(self):
        self["status"].setText("Loading items...")

        def _fetch():
            items = scraper.get_items_list(self.cat_url)
            reactor.callFromThread(self._update_ui, items)

        threading.Thread(target=_fetch, daemon=True).start()

    def _update_ui(self, items):
        if items and any(isinstance(it, dict) and it.get("is_match") for it in items):
            self.session.openWithCallback(
                self.close, LiveEventsScreen, self["header"].getText(), self.cat_url)
            return
        self.grid_items = items
        self.current_index = 0
        self.current_page = 0
        self.render_page()

    def handle_pagination(self, url):
        self.cat_url = url
        self.load_data()

# Episode Grid Skin (15 Items, 5 cols, 3 rows, 312x185 landscape posters)


def generate_episode_grid_skin():
    glow_hex = get_glow_hex()
    bg_pix = get_background_pixmap()
    skin = '<screen name="EpisodeGridScreen" position="center,center" size="1920,1080" backgroundColor="#101015" flags="wfNoBorder">\n'
    if bg_pix:
        skin += f'<ePixmap position="0,0" size="1920,1080" zPosition="-1" pixmap="{bg_pix}" alphatest="off" />\n'
    skin += f'<eLabel position="0,0" size="1920,4" backgroundColor="{glow_hex}" zPosition="10" />\n'
    skin += f'<widget name="provider_name" position="80,18" size="700,32" font="Regular;24" foregroundColor="{glow_hex}" transparent="1" zPosition="5" />\n'
    skin += f'<widget name="clock" position="1580,20" size="260,36" font="Regular;30" foregroundColor="{glow_hex}" transparent="1" />\n'
    skin += f'<widget name="header" position="80,55" size="1300,60" font="Regular;42" foregroundColor="{glow_hex}" transparent="1" />\n'
    skin += '<widget name="page_info" position="1400,60" size="440,40" font="Regular;28" foregroundColor="#888888" halign="right" transparent="1" />\n'
    skin += '<eLabel position="1860,160" size="6,820" zPosition="2" backgroundColor="#2b2626" cornerRadius="3" />\n'
    skin += f'<widget name="scrollbar_thumb" position="1860,160" size="6,100" backgroundColor="{glow_hex}" zPosition="3" transparent="0" cornerRadius="3" />\n'

    for i in range(15):
        row, col = i // 5, i % 5
        x, y = 80 + col * 340, 160 + row * 260
        skin += f'<eLabel position="{x-6},{y-6}" size="324,256" backgroundColor="#151722" cornerRadius="10" zPosition="0" />\n'
        skin += f'<widget name="sel_{i}" position="{x-7},{y-7}" size="326,199" backgroundColor="{glow_hex}" zPosition="1" cornerRadius="10" />\n'
        skin += f'<widget name="poster_{i}" position="{x},{y}" size="312,185" alphatest="on" zPosition="2" />\n'
        skin += f'<widget name="fav_{i}" position="{x+265},{y+8}" size="40,40" pixmap="{FAV_HEART_PATH}" alphatest="blend" zPosition="5" />\n'
        skin += f'<widget name="quality_{i}" position="{x+6},{y+6}" size="76,26" font="Regular;18" backgroundColor="#151722" foregroundColor="#00E5FF" halign="center" valign="center" zPosition="3" transparent="0" cornerRadius="4" />\n'
        skin += f'<widget name="rating_{i}" position="{x+230},{y+6}" size="76,26" font="Regular;18" backgroundColor="#151722" foregroundColor="#FFB800" halign="center" valign="center" zPosition="3" transparent="0" cornerRadius="4" />\n'
        skin += f'<widget name="title_{i}" position="{x-4},{y+194}" size="320,54" font="Regular;21" foregroundColor="#E2E4EC" halign="center" valign="top" transparent="1" zPosition="2" />\n'

    # Bottom Buttons in LukaTV Style: Red, Yellow
    skin += render_lukatv_button("key_red", "#e53935", 80, 1005, 250, 50, "Regular;24")
    skin += render_lukatv_button("key_yellow", "#fdd835", 350, 1005, 250, 50, "Regular;24")
    skin += '<widget name="status" position="620,1005" size="1220,44" font="Regular;22" foregroundColor="#888888" halign="right" valign="center" transparent="1" zPosition="3" />\n'
    skin += '</screen>'
    return get_adapted_skin(skin)


class EpisodeGridScreen(BaseGridScreen):
    def __init__(self, session, series_item):
        self.series_item = series_item
        self.series_url = series_item.get("url")
        skin = generate_episode_grid_skin()
        BaseGridScreen.__init__(self, session, series_item.get("title", "Episodes"), items_per_page=15, cols=5,
                                grid_x=80, grid_y=160, col_w=340, row_h=260, p_w=312, p_h=185, z_w=332, z_h=205, skin_xml=skin)

    def load_data(self):
        self["status"].setText("Loading episodes...")

        def _fetch():
            episodes = scraper.get_series_episodes(self.series_url)
            reactor.callFromThread(self._update_ui, episodes)

        threading.Thread(target=_fetch, daemon=True).start()

    def _update_ui(self, episodes):
        for ep in episodes:
            if not ep.get("poster"):
                ep["poster"] = self.series_item.get("poster")
            if not ep.get("series_title"):
                ep["series_title"] = self.series_item.get("title")
            if not ep.get("series_poster"):
                ep["series_poster"] = self.series_item.get("poster")
            if not ep.get("series_backdrop"):
                ep["series_backdrop"] = self.series_item.get("backdrop")
            if not ep.get("type"):
                ep["type"] = "episode"
        self.grid_items = episodes
        self.current_index = 0
        self.current_page = 0
        self.render_page()


# ==============================================================================
# VSTREAM-STYLE SINGLE ROW + BACKDROP SYSTEM
# ==============================================================================
_HERO_FADE_MASKS = {}


def _get_hero_fade_mask(size):
    """Build and cache a left + bottom smooth alpha fade mask for the hero backdrop."""
    if size not in _HERO_FADE_MASKS:
        from PIL import Image, ImageChops
        w, h = size
        side = Image.new("L", (w, 1))
        side_span = max(1, w * 50 // 100)
        side_start = w * 15 // 100
        side.putdata([
            max(0, min(220, (x - side_start) * 220 // side_span))
            for x in range(w)
        ])
        foot = Image.new("L", (1, h))
        foot_span = max(1, h * 45 // 100)
        foot.putdata([
            min(255, (h - 1 - y) * 255 // foot_span)
            for y in range(h)
        ])
        _HERO_FADE_MASKS[size] = ImageChops.multiply(
            side.resize(size), foot.resize(size))
    return _HERO_FADE_MASKS[size]


class _RowPicturePool:
    """Two-worker LIFO queue so newest row posters and hero backdrops always load first."""

    def __init__(self, workers=2):
        self.jobs = queue.LifoQueue()
        self.open = True
        self._workers = workers
        for _ in range(workers):
            threading.Thread(target=self._run, daemon=True).start()

    def add(self, work, *args):
        if self.open:
            self.jobs.put((work, args))

    def close(self):
        self.open = False
        for _ in range(self._workers):
            self.jobs.put((None, ()))

    def _run(self):
        while self.open:
            work, args = self.jobs.get()
            if work and self.open:
                try:
                    work(*args)
                except Exception as e:
                    write_log(f"BackdropRow worker error: {e}")


def _get_item_screen_class():
    style = config.plugins.mystreamer.view_style.value
    if style == "backdrop_row":
        return ItemBackdropRowScreen
    return ItemGridScreen if style == "grid" else ItemListScreen


def _get_episode_screen_class():
    style = config.plugins.mystreamer.view_style.value
    if style == "backdrop_row":
        return EpisodeBackdropRowScreen
    return EpisodeGridScreen if style == "grid" else EpisodeListScreen


def _get_favorites_screen_class():
    style = config.plugins.mystreamer.view_style.value
    if style == "backdrop_row":
        return FavoritesBackdropRowScreen
    return FavoritesGridScreen if style == "grid" else FavoritesListScreen


def generate_backdrop_row_skin(screen_name="ItemBackdropRowScreen"):
    glow_hex = get_glow_hex()
    cols, row_x, row_y, step, card_w, card_h = 8, 70, 600, 224, 200, 296
    skin = f'<screen name="{screen_name}" position="center,center" size="1920,1080" backgroundColor="#0E0E12" flags="wfNoBorder">\n'
    skin += '<eLabel position="0,0" size="1920,1080" backgroundColor="#0E0E12" zPosition="-2" />\n'
    skin += '<widget name="hero" position="520,0" size="1400,620" alphatest="off" zPosition="0" />\n'
    skin += f'<eLabel position="0,0" size="1920,4" backgroundColor="{glow_hex}" zPosition="10" />\n'
    skin += f'<widget name="provider_name" position="70,20" size="700,32" font="Regular;24" foregroundColor="{glow_hex}" transparent="1" zPosition="5" />\n'
    skin += f'<widget name="header" position="70,54" size="1100,42" font="Regular;32" foregroundColor="{glow_hex}" transparent="1" zPosition="5" />\n'
    skin += f'<widget name="clock" position="1640,20" size="210,36" font="Regular;30" foregroundColor="{glow_hex}" halign="right" transparent="1" zPosition="5" />\n'
    skin += '<widget name="page_info" position="1500,58" size="350,34" font="Regular;24" foregroundColor="#B8B8C4" halign="right" transparent="1" zPosition="5" />\n'

    skin += '<widget name="hero_title" position="70,122" size="860,124" font="Regular;46" foregroundColor="#FFFFFF" valign="bottom" transparent="1" zPosition="5" />\n'
    skin += '<widget name="hero_meta" position="70,256" size="860,36" font="Regular;24" foregroundColor="#46D369" transparent="1" zPosition="5" />\n'
    skin += '<widget name="hero_plot" position="70,304" size="780,216" font="Regular;23" foregroundColor="#D8D8DC" transparent="1" zPosition="5" />\n'
    skin += '<widget name="row_title" position="70,544" size="1300,38" font="Regular;26" foregroundColor="#FFFFFF" transparent="1" zPosition="5" />\n'

    for c in range(cols):
        x = row_x + c * step
        y = row_y
        skin += f'<widget name="sel_{c}" position="{x - 7},{y - 7}" size="{card_w + 14},{card_h + 14}" backgroundColor="{glow_hex}" cornerRadius="12" zPosition="1" />\n'
        skin += f'<widget name="card_{c}" position="{x},{y}" size="{card_w},{card_h}" font="Regular;20" foregroundColor="#C8C8D0" backgroundColor="#1B1D28" halign="center" valign="center" cornerRadius="8" zPosition="2" />\n'
        skin += f'<widget name="poster_{c}" position="{x},{y}" size="{card_w},{card_h}" alphatest="off" cornerRadius="8" zPosition="3" />\n'
        skin += f'<widget name="quality_{c}" position="{x + 6},{y + 6}" size="70,24" font="Regular;16" backgroundColor="#151722" foregroundColor="#00E5FF" halign="center" valign="center" zPosition="4" transparent="0" cornerRadius="4" />\n'
        skin += f'<widget name="rating_{c}" position="{x + 124},{y + 6}" size="70,24" font="Regular;16" backgroundColor="#151722" foregroundColor="#FFB800" halign="center" valign="center" zPosition="4" transparent="0" cornerRadius="4" />\n'
        skin += f'<widget name="fav_{c}" position="{x + 154},{y + 252}" size="38,38" pixmap="{FAV_HEART_PATH}" alphatest="blend" zPosition="5" />\n'
        skin += f'<widget name="title_{c}" position="{x - 4},{y + card_h + 8}" size="{card_w + 8},64" font="Regular;20" foregroundColor="#E2E4EC" halign="center" valign="top" transparent="1" zPosition="3" />\n'

    skin += '<eLabel position="70,982" size="1780,4" backgroundColor="#2b2626" cornerRadius="2" zPosition="2" />\n'
    skin += f'<widget name="scrollbar_thumb" position="70,982" size="200,4" backgroundColor="{glow_hex}" cornerRadius="2" zPosition="3" />\n'
    skin += render_lukatv_button("key_red", "#e53935", 70, 1005, 250, 50, "Regular;24")
    skin += render_lukatv_button("key_yellow", "#fdd835", 340, 1005, 250, 50, "Regular;24")
    skin += '<widget name="status" position="610,1005" size="1240,44" font="Regular;22" foregroundColor="#888888" halign="right" valign="center" transparent="1" zPosition="3" />\n'
    skin += '</screen>'
    return get_adapted_skin(skin)


class BaseBackdropRowScreen(Screen):
    """VSTREAM-style single horizontal poster row with faded full-top hero backdrop."""

    COLS = 8
    CARD_W = 200
    CARD_H = 296
    HERO_W = 1400
    HERO_H = 620
    TRACK_X = 70
    TRACK_Y = 982
    TRACK_W = 1780
    TRACK_H = 4

    def __init__(self, session, title, screen_name="ItemBackdropRowScreen"):
        self.skin = generate_backdrop_row_skin(screen_name)
        Screen.__init__(self, session)
        self.session = session
        self.base_title = title
        self.closed = False
        self._closed_flag = [False]
        self.row_items = []
        self.current_index = 0
        self.window_start = 0
        self.row_token = 0
        self.hero_token = 0
        self._asked_posters = {}
        self._sheet_cache = {}
        self.is_favorites_view = False

        self["hero"] = Pixmap()
        self["provider_name"] = Label(f"Provider: {get_active_provider_title()}")
        self["header"] = Label(title)
        self["clock"] = Label(time.strftime("%H:%M:%S"))
        self["page_info"] = Label("")
        self["hero_title"] = Label("")
        self["hero_meta"] = Label("")
        self["hero_plot"] = Label("")
        self["row_title"] = Label(title)
        self["scrollbar_thumb"] = Label("")
        self["key_red"] = Label("Back")
        self["key_yellow"] = Label("FAV")
        self["status"] = Label("Loading...")

        self.pic_pool = _RowPicturePool(workers=2)
        self.picloads = []
        for c in range(self.COLS):
            self[f"sel_{c}"] = Label("")
            self[f"sel_{c}"].hide()
            self[f"card_{c}"] = Label("")
            self[f"card_{c}"].hide()
            self[f"poster_{c}"] = Pixmap()
            self[f"poster_{c}"].hide()
            self[f"quality_{c}"] = Label("")
            self[f"quality_{c}"].hide()
            self[f"rating_{c}"] = Label("")
            self[f"rating_{c}"].hide()
            self[f"fav_{c}"] = Pixmap()
            self[f"fav_{c}"].hide()
            self[f"title_{c}"] = Label("")
            pl = ePicLoad()
            pl.PictureData.get().append(self._make_poster_cb(c))
            self.picloads.append(pl)

        self.hero_picload = ePicLoad()
        self.hero_picload.PictureData.get().append(self._show_hero_cb)

        self.clock_timer = eTimer()
        self.clock_timer.callback.append(self._update_clock)
        self.clock_timer.start(1000)

        self.hero_timer = eTimer()
        self.hero_timer.callback.append(self._start_hero)

        self["actions"] = ActionMap([
            "DirectionActions", "OkCancelActions", "ColorActions", "ChannelSelectBaseActions"
        ], {
            "left": lambda: self.move_cursor(-1),
            "right": lambda: self.move_cursor(1),
            "up": lambda: self.move_cursor(-self.COLS),
            "down": lambda: self.move_cursor(self.COLS),
            "prevBouquet": lambda: self.move_cursor(-self.COLS),
            "nextBouquet": lambda: self.move_cursor(self.COLS),
            "ok": self.on_ok,
            "cancel": self.close,
            "red": self.close,
            "yellow": self.toggle_fav,
        }, -1)

        self.onLayoutFinish.append(self._on_ready)
        self.onClose.append(self._cleanup)

    def _on_ready(self):
        for name in ("hero_title", "hero_plot"):
            if name in self:
                set_label_wrap(self[name], True)
        for c in range(self.COLS):
            if f"title_{c}" in self:
                set_label_wrap(self[f"title_{c}"], True)
        self.load_data()

    def _cleanup(self):
        if hasattr(self, "_closed_flag"):
            self._closed_flag[0] = True
        self.closed = True
        try:
            self.clock_timer.stop()
        except Exception:
            pass
        try:
            self.hero_timer.stop()
        except Exception:
            pass
        try:
            self.pic_pool.close()
        except Exception:
            pass
        for pic in list(getattr(self, "picloads", [])):
            try:
                pic.PictureData.get().clear()
            except Exception:
                pass
        hero_pic = getattr(self, "hero_picload", None)
        if hero_pic is not None:
            try:
                hero_pic.PictureData.get().clear()
            except Exception:
                pass

    def _update_clock(self):
        if not getattr(self, "closed", True) and "clock" in self:
            self["clock"].setText(time.strftime("%H:%M:%S"))

    def _make_poster_cb(self, idx):
        closed_flag = self._closed_flag

        def _cb(picInfo=None):
            if closed_flag[0] or getattr(self, "closed", True):
                return
            if self._asked_posters.get(idx) != self.row_token:
                return
            ptr = self.picloads[idx].getData()
            w = self.get(f"poster_{idx}")
            if ptr and w and getattr(w, "instance", None):
                w.instance.setPixmap(ptr)
                w.show()
        return _cb

    def _show_hero_cb(self, picInfo=None):
        if self._closed_flag[0] or getattr(self, "closed", True):
            return
        ptr = self.hero_picload.getData()
        w = self.get("hero")
        if ptr and w and getattr(w, "instance", None):
            w.instance.setPixmap(ptr)
            w.show()

    def _current_item(self):
        if self.row_items and 0 <= self.current_index < len(self.row_items):
            return self.row_items[self.current_index]
        return None

    def _format_meta(self, item, sheet_extra=()):
        if not item:
            return ""
        if item.get("type") == "pagination":
            return "Pagination"
        kind_map = {"series": "Series", "episode": "Episode", "movie": "Movie"}
        parts = []
        if item.get("year") and str(item.get("year")) != "N/A":
            parts.append(str(item["year"]))
        parts.append(kind_map.get(item.get("type"), "Movie"))
        if item.get("quality") and str(item.get("quality")) != "N/A":
            parts.append(str(item["quality"]))
        if item.get("rating") and str(item.get("rating")) != "N/A":
            parts.append(f"★ {item['rating']}")
        if is_favorite(item):
            parts.append("Favorite")
        for extra in sheet_extra:
            if extra:
                parts.append(str(extra))
        return "   •   ".join(parts)

    def render_row(self):
        if getattr(self, "closed", True):
            return
        self.row_token += 1
        curr_token = self.row_token
        self.window_start = (self.current_index // self.COLS) * self.COLS if self.row_items else 0
        total = len(self.row_items)
        total_pages = max(1, (total + self.COLS - 1) // self.COLS) if total else 1
        curr_page = (self.current_index // self.COLS) + 1 if total else 1
        self["page_info"].setText(f"Row {curr_page} / {total_pages}")

        for c in range(self.COLS):
            idx = self.window_start + c
            self[f"sel_{c}"].hide()
            p_w = self[f"poster_{c}"]
            p_w.hide()
            if getattr(p_w, "instance", None):
                p_w.instance.setPixmap(None)
            if idx < total:
                item = self.row_items[idx]
                is_pag = item.get("type") == "pagination"
                if is_pag:
                    title_text = "<< PREV PAGE" if item.get("direction") == "prev" else "NEXT PAGE >>"
                else:
                    title_text = item.get("title", "")
                self[f"card_{c}"].setText(title_text)
                self[f"card_{c}"].show()
                self[f"title_{c}"].setText(title_text)

                q = item.get("quality", "")
                if not is_pag and q and q != "N/A":
                    self[f"quality_{c}"].setText(str(q))
                    self[f"quality_{c}"].show()
                else:
                    self[f"quality_{c}"].hide()

                r = item.get("rating", "")
                if not is_pag and r and r != "N/A":
                    self[f"rating_{c}"].setText(f"★ {r}")
                    self[f"rating_{c}"].show()
                else:
                    self[f"rating_{c}"].hide()

                if not is_pag and is_favorite(item):
                    self[f"fav_{c}"].show()
                else:
                    self[f"fav_{c}"].hide()

                if is_pag:
                    pag_path = PREV_PAGE_PIXMAP_PATH if item.get("direction") == "prev" else NEXT_PAGE_PIXMAP_PATH
                    if os.path.exists(pag_path):
                        self._decode_poster(c, pag_path, curr_token)
                else:
                    poster_url = item.get("poster")
                    cached = item.get("cached_poster")
                    if cached and os.path.exists(cached) and os.path.getsize(cached) > 1000:
                        self._decode_poster(c, cached, curr_token)
                    elif poster_url:
                        self.pic_pool.add(self._poster_worker, c, idx, poster_url, curr_token)
            else:
                self[f"card_{c}"].hide()
                self[f"quality_{c}"].hide()
                self[f"rating_{c}"].hide()
                self[f"fav_{c}"].hide()
                self[f"title_{c}"].setText("")

        self.update_selection()

    def update_selection(self):
        if getattr(self, "closed", True):
            return
        total = len(self.row_items)
        local_idx = self.current_index - self.window_start if total else -1
        for c in range(self.COLS):
            if total and c == local_idx:
                self[f"sel_{c}"].show()
            else:
                self[f"sel_{c}"].hide()

        # Horizontal scrollbar thumb
        thumb = self.get("scrollbar_thumb")
        if thumb and getattr(thumb, "instance", None):
            track_x = scale_coord(self.TRACK_X)
            track_y = scale_coord(self.TRACK_Y)
            track_w = scale_coord(self.TRACK_W)
            track_h = scale_coord(self.TRACK_H)
            if total > 0:
                thumb_w = max(scale_coord(80), track_w // max(1, (total + self.COLS - 1) // self.COLS))
                if total == 1:
                    thumb_x = track_x
                else:
                    max_offset = max(0, track_w - thumb_w)
                    thumb_x = track_x + int((self.current_index / float(total - 1)) * max_offset)
            else:
                thumb_w = track_w
                thumb_x = track_x
            thumb.instance.move(ePoint(thumb_x, track_y))
            thumb.instance.resize(eSize(thumb_w, track_h))

        total_pages = max(1, (total + self.COLS - 1) // self.COLS) if total else 1
        curr_page = (self.current_index // self.COLS) + 1 if total else 1
        self["page_info"].setText(f"Row {curr_page} / {total_pages}")

        item = self._current_item()
        self.hero_token += 1
        self.hero_timer.stop()
        if not item:
            self["hero_title"].setText("")
            self["hero_meta"].setText("")
            self["hero_plot"].setText("")
            self["row_title"].setText(self.base_title)
            self["hero"].hide()
            return

        self["row_title"].setText(f"{self.base_title}   ({self.current_index + 1} / {total})")
        if item.get("type") == "pagination":
            self["hero_title"].setText("Previous Page" if item.get("direction") == "prev" else "Next Page")
            self["hero_meta"].setText("Press OK to load")
            self["hero_plot"].setText("")
            self["hero"].hide()
            return

        show_prefix = f"{item['series_title']} - " if item.get("series_title") and item.get("type") == "episode" else ""
        self["hero_title"].setText(f"{show_prefix}{item.get('title', '')}")

        url_key = item.get("url") or ""
        cached_sheet = self._sheet_cache.get(url_key) or {}
        self["hero_meta"].setText(self._format_meta(item, cached_sheet.get("extra", ())))
        self["hero_plot"].setText(item.get("plot") or cached_sheet.get("overview") or "")
        self.hero_timer.start(350, True)

    def _poster_worker(self, slot, item_idx, url, token):
        if getattr(self, "closed", True) or self.row_token != token:
            return
        try:
            url = re.sub(
                r"^https://www\.themoviedb\.org/t/p/[^/]+/",
                "https://image.tmdb.org/t/p/w342/",
                url,
            )
            h = hashlib.md5(url.encode("utf-8")).hexdigest()[:12]
            tw, th = scale_coord(self.CARD_W), scale_coord(self.CARD_H)
            path = os.path.join(POSTER_CACHE_DIR, f"row_{h}_{tw}x{th}.jpg")
            if item_idx < len(self.row_items):
                self.row_items[item_idx]["cached_poster"] = path

            with _get_poster_path_lock(path):
                if os.path.exists(path) and os.path.getsize(path) > 1000:
                    ensure_file_is_valid_jpeg(path)
                else:
                    r = _fetch_poster_response(url, timeout=10)
                    if r.status_code != 200 or len(r.content) < 1000:
                        return
                    content = ensure_solid_poster(r.content, target_size=(tw, th))
                    tmp = f"{path}.{threading.get_ident()}.tmp"
                    with open(tmp, "wb") as f:
                        f.write(content)
                    ensure_file_is_valid_jpeg(tmp)
                    os.replace(tmp, path)
            if not getattr(self, "closed", True) and self.row_token == token:
                reactor.callFromThread(self._decode_poster, slot, path, token)
        except Exception as e:
            write_log(f"BackdropRow poster error: {e}")

    def _decode_poster(self, slot, path, token):
        if getattr(self, "closed", True) or self.row_token != token or slot >= len(self.picloads):
            return
        try:
            ensure_file_is_valid_jpeg(path)
            self._asked_posters[slot] = token
            tw, th = scale_coord(self.CARD_W), scale_coord(self.CARD_H)
            self.picloads[slot].setPara((tw, th, 1, 1, 0, 1, "#00101014"))
            self.picloads[slot].startDecode(path)
        except Exception as e:
            write_log(f"BackdropRow decode poster error: {e}")

    def _start_hero(self):
        item = self._current_item()
        if not getattr(self, "closed", True) and item and item.get("type") != "pagination":
            self.pic_pool.add(self._hero_worker, dict(item), self.hero_token)

    def _hero_worker(self, item, token):
        if getattr(self, "closed", True) or token != self.hero_token:
            return
        try:
            url_key = item.get("url") or ""
            # Fetch rich metadata for vStream items if missing
            if url_key.startswith("vstream://item/") and url_key not in self._sheet_cache:
                try:
                    vid = scraper.VStreamCatalog.parse(url_key)[0]
                    if vid:
                        sheet = scraper.VStreamCatalog().fetch(f"media/{vid}/sheet")
                        if isinstance(sheet, dict) and sheet:
                            note = ((sheet.get("note") or {}).get("tmdb") or {}).get("average")
                            length = (sheet.get("runtime") or {}).get("human") if sheet.get("type") == "movie" else ""
                            kinds = ", ".join(str(g.get("name")) for g in (sheet.get("categories") or [])[:3])
                            self._sheet_cache[url_key] = {
                                "overview": str(sheet.get("overview") or ""),
                                "extra": [f"{note} %" if note else "", length or "", kinds],
                            }
                            reactor.callFromThread(self._update_hero_text, item, token)
                except Exception as e:
                    write_log(f"BackdropRow sheet fetch error: {e}")

            if getattr(self, "closed", True) or token != self.hero_token:
                return

            hw, hh = scale_coord(self.HERO_W), scale_coord(self.HERO_H)
            ident = url_key or f"{item.get('title', '')}_{item.get('poster', '')}"
            item_hash = hashlib.md5(ident.encode("utf-8")).hexdigest()[:16]
            fade_path = os.path.join(POSTER_CACHE_DIR, f"hero_fade_{item_hash}_{hw}x{hh}.jpg")

            with _get_poster_path_lock(fade_path):
                if os.path.exists(fade_path) and os.path.getsize(fade_path) > 2000:
                    ensure_file_is_valid_jpeg(fade_path)
                    reactor.callFromThread(self._decode_hero, fade_path, token)
                    return

                from io import BytesIO
                from PIL import Image, ImageOps
                img_bytes = None
                src_path = None

                # 1. Item-supplied backdrop (rewrite TMDB size for speed)
                bd_url = item.get("backdrop") or item.get("series_backdrop") or ""
                if bd_url and bd_url != item.get("poster"):
                    bd_url = re.sub(
                        r"^https://www\.themoviedb\.org/t/p/[^/]+/",
                        "https://image.tmdb.org/t/p/w1280/",
                        bd_url,
                    )
                    try:
                        r = _fetch_poster_response(bd_url, timeout=10)
                        if r.status_code == 200 and len(r.content) > 1000:
                            img_bytes = r.content
                    except Exception:
                        pass

                # 2. External backdrop resolver (TMDB / TVMaze)
                if not img_bytes and token == self.hero_token and not getattr(self, "closed", True):
                    try:
                        src_path = backdrop_resolver.resolve_and_prepare_backdrop(
                            item, {}, POSTER_CACHE_DIR)
                    except Exception:
                        src_path = None

                # 3. Fallback to cached or remote poster
                if not img_bytes and not src_path:
                    cp = item.get("cached_poster")
                    if cp and os.path.exists(cp) and os.path.getsize(cp) > 1000:
                        src_path = cp
                    elif item.get("poster"):
                        try:
                            p_url = re.sub(
                                r"^https://www\.themoviedb\.org/t/p/[^/]+/",
                                "https://image.tmdb.org/t/p/w780/",
                                item["poster"],
                            )
                            r = _fetch_poster_response(p_url, timeout=10)
                            if r.status_code == 200 and len(r.content) > 1000:
                                img_bytes = r.content
                        except Exception:
                            pass

                if getattr(self, "closed", True) or token != self.hero_token:
                    return

                if img_bytes:
                    im = Image.open(BytesIO(img_bytes)).convert("RGB")
                elif src_path and os.path.exists(src_path):
                    im = Image.open(src_path).convert("RGB")
                else:
                    return

                fitted = ImageOps.fit(im, (hw, hh), centering=(0.5, 0.2))
                faded = Image.composite(
                    fitted, Image.new("RGB", (hw, hh), (14, 14, 18)), _get_hero_fade_mask((hw, hh)))
                tmp = f"{fade_path}.{threading.get_ident()}.tmp"
                faded.save(tmp, "JPEG", quality=88)
                os.replace(tmp, fade_path)

            if not getattr(self, "closed", True) and token == self.hero_token:
                reactor.callFromThread(self._decode_hero, fade_path, token)
        except Exception as e:
            write_log(f"BackdropRow hero error: {e}")

    def _update_hero_text(self, item, token):
        if getattr(self, "closed", True) or token != self.hero_token:
            return
        cached_sheet = self._sheet_cache.get(item.get("url") or "") or {}
        self["hero_plot"].setText(item.get("plot") or cached_sheet.get("overview") or "")
        self["hero_meta"].setText(self._format_meta(item, cached_sheet.get("extra", ())))

    def _decode_hero(self, path, token):
        if getattr(self, "closed", True) or token != self.hero_token:
            return
        try:
            ensure_file_is_valid_jpeg(path)
            hw, hh = scale_coord(self.HERO_W), scale_coord(self.HERO_H)
            self.hero_picload.setPara((hw, hh, 1, 1, 0, 1, "#000E0E12"))
            self.hero_picload.startDecode(path)
        except Exception as e:
            write_log(f"BackdropRow decode hero error: {e}")

    def move_cursor(self, delta):
        if not self.row_items:
            return
        old_idx = self.current_index
        new_idx = max(0, min(len(self.row_items) - 1, old_idx + delta))
        if new_idx == old_idx:
            return
        old_window = self.window_start
        self.current_index = new_idx
        new_window = (new_idx // self.COLS) * self.COLS
        if new_window != old_window:
            self.render_row()
        else:
            self.update_selection()

    def toggle_fav(self):
        item = self._current_item()
        if not item or item.get("type") == "pagination":
            return
        now_fav = toggle_favorite(item)
        if getattr(self, "is_favorites_view", False):
            self.load_data()
            return
        local_idx = self.current_index - self.window_start
        if 0 <= local_idx < self.COLS:
            if now_fav:
                self[f"fav_{local_idx}"].show()
            else:
                self[f"fav_{local_idx}"].hide()
        cached_sheet = self._sheet_cache.get(item.get("url") or "") or {}
        self["hero_meta"].setText(self._format_meta(item, cached_sheet.get("extra", ())))
        self["status"].setText(
            f"Added to Favorites: {item.get('title', '')}" if now_fav
            else f"Removed from Favorites: {item.get('title', '')}"
        )

    def load_data(self):
        pass

    def handle_pagination(self, url):
        pass

    def on_ok(self):
        item = self._current_item()
        if not item:
            return
        if item.get("type") == "pagination":
            self.handle_pagination(item["url"])
        elif item.get("type") == "series" or item.get("is_series"):
            self.session.open(_get_episode_screen_class(), item)
        else:
            self.session.open(ItemDetailScreen, item)


class ItemBackdropRowScreen(BaseBackdropRowScreen):
    def __init__(self, session, cat_title, cat_url):
        self.cat_url = cat_url
        BaseBackdropRowScreen.__init__(self, session, cat_title, "ItemBackdropRowScreen")

    def load_data(self):
        self["status"].setText("Loading items...")

        def _fetch():
            items = scraper.get_items_list(self.cat_url)
            reactor.callFromThread(self._update_ui, items)

        threading.Thread(target=_fetch, daemon=True).start()

    def _update_ui(self, items):
        if getattr(self, "closed", True):
            return
        if items and any(isinstance(it, dict) and it.get("is_match") for it in items):
            self.session.openWithCallback(
                self.close, LiveEventsScreen, self.base_title, self.cat_url)
            return
        self.row_items = items or []
        self.current_index = 0
        self.window_start = 0
        self.render_row()
        self["status"].setText(
            f"{len(self.row_items)} items | < >: Scroll | CH+/-: Page | OK: Open | YELLOW: Fav"
            if self.row_items else "No items found."
        )

    def handle_pagination(self, url):
        self.cat_url = url
        self.load_data()


class EpisodeBackdropRowScreen(BaseBackdropRowScreen):
    def __init__(self, session, series_item):
        self.series_item = series_item
        self.series_url = series_item.get("url")
        BaseBackdropRowScreen.__init__(
            self, session, series_item.get("title", "Episodes"), "EpisodeBackdropRowScreen")

    def load_data(self):
        self["status"].setText("Loading episodes...")

        def _fetch():
            episodes = scraper.get_series_episodes(self.series_url)
            reactor.callFromThread(self._update_ui, episodes)

        threading.Thread(target=_fetch, daemon=True).start()

    def _update_ui(self, episodes):
        if getattr(self, "closed", True):
            return
        episodes = episodes or []
        for ep in episodes:
            if not ep.get("poster"):
                ep["poster"] = self.series_item.get("poster")
            if not ep.get("series_title"):
                ep["series_title"] = self.series_item.get("title")
            if not ep.get("series_poster"):
                ep["series_poster"] = self.series_item.get("poster")
            if not ep.get("series_backdrop"):
                ep["series_backdrop"] = self.series_item.get("backdrop")
            if not ep.get("type"):
                ep["type"] = "episode"
        self.row_items = episodes
        self.current_index = 0
        self.window_start = 0
        self.render_row()
        self["status"].setText(
            f"{len(self.row_items)} items | < >: Scroll | OK: Open | YELLOW: Fav"
            if self.row_items else "No episodes found."
        )


class _VStreamShelf:
    """A shelf/row of items that grows page by page seamlessly."""

    def __init__(self, title, url=None, items=None, limit=0, kind="category"):
        self.title = title
        self.url = url
        self.items = list(items or [])
        self.limit = limit
        self.kind = kind
        self.pos = 0
        self.busy = False
        self.failed = False


class _VStreamView:
    """grid=True shows one shelf on all rows; grid=False shows one shelf per row."""

    def __init__(self, kind, shelves, grid, active_menu_key=""):
        self.kind = kind
        self.shelves = shelves
        self.grid = grid
        self.active_menu_key = active_menu_key or kind
        self.row = 0
        self.top = 0

    @property
    def shelf(self):
        if not self.shelves:
            return _VStreamShelf("", items=[])
        idx = 0 if self.grid else max(0, min(self.row, len(self.shelves) - 1))
        return self.shelves[idx]


def _pick_vstream_sidebar_icon(cat):
    """Map a provider category dict to one of the monochrome VSTREAM sidebar icons."""
    text = f"{(cat or {}).get('title', '')} {(cat or {}).get('logo', '')}".lower()
    if any(k in text for k in ("film", "movie", "افلام", "أفلام", "فيلم")):
        return "vs_movies.png"
    if any(k in text for k in ("série", "serie", "series", "مسلسل", "دراما", "drama", "tv")):
        return "vs_series.png"
    if any(k in text for k in ("top", "anime", "انمي", "أنمي", "كرتون", "cartoon", "live", "مباريات", "بث", "قنوات", "koora")):
        return "vs_top.png"
    return "vs_genres.png"


def _make_vstream_genre_tile(n, size, path):
    """Create a smooth gradient card JPEG for a genre entry."""
    import colorsys
    from PIL import Image
    ends = [
        tuple(int(255 * v) for v in colorsys.hsv_to_rgb((n * 0.137) % 1, 0.75, light))
        for light in (0.75, 0.22)
    ]
    mask = Image.new("L", (1, 64))
    mask.putdata([y * 4 for y in range(64)])
    Image.composite(
        Image.new("RGB", size, ends[1]),
        Image.new("RGB", size, ends[0]),
        mask.resize(size),
    ).save(path, "JPEG", quality=88)
    return path


def generate_vstream_browser_skin(screen_name="VStreamStyleBrowserScreen"):
    cols, rows = 9, 2
    x0, step, w, h = 150, 194, 180, 264
    row_y = (610, 936)
    side_open = 360
    menu_slots = 8

    skin = f'<screen name="{screen_name}" position="center,center" size="1920,1080" title="MyStreamer" backgroundColor="#0E0E12" flags="wfNoBorder">\n'
    skin += '<eLabel position="0,0" size="1920,1080" backgroundColor="#0E0E12" zPosition="-2" />\n'
    skin += '<widget name="hero" position="520,0" size="1400,600" alphatest="off" zPosition="0" />\n'

    # Collapsible left sidebar
    skin += f'<widget name="panel" position="0,0" size="{side_open},1080" backgroundColor="#050507" zPosition="10" />\n'
    skin += '<widget name="menu_up" position="29,166" size="38,30" font="Regular;22" foregroundColor="#888894" halign="center" valign="center" transparent="1" zPosition="13" />\n'
    skin += '<widget name="menu_down" position="29,886" size="38,30" font="Regular;22" foregroundColor="#888894" halign="center" valign="center" transparent="1" zPosition="13" />\n'
    for i in range(menu_slots):
        y = 214 + i * 82
        skin += f'<widget name="focus_{i}" position="14,{y}" size="{side_open - 28},66" backgroundColor="#E50914" cornerRadius="33" zPosition="11" />\n'
        skin += f'<widget name="mark_{i}" position="0,{y + 15}" size="6,36" backgroundColor="#E50914" zPosition="12" />\n'
        skin += f'<widget name="icon_{i}" position="29,{y + 14}" size="38,38" alphatest="blend" scale="1" zPosition="13" />\n'
        skin += f'<widget name="menu_{i}" position="94,{y}" size="244,66" font="Regular;28" foregroundColor="#FFFFFF" valign="center" transparent="1" zPosition="13" />\n'

    # Top bar & Hero text
    skin += '<widget name="brand" position="150,38" size="900,50" font="Regular;38" foregroundColor="#E50914" transparent="1" zPosition="5" />\n'
    skin += '<widget name="clock" position="1700,40" size="170,48" font="Regular;34" foregroundColor="#FFFFFF" halign="right" transparent="1" zPosition="5" />\n'
    skin += '<widget name="hero_title" position="150,120" size="900,132" font="Regular;52" foregroundColor="#FFFFFF" valign="bottom" transparent="1" zPosition="5" />\n'
    skin += '<widget name="hero_meta" position="150,262" size="900,36" font="Regular;25" foregroundColor="#46D369" transparent="1" zPosition="5" />\n'
    skin += '<widget name="hero_plot" position="150,310" size="780,144" font="Regular;25" foregroundColor="#D8D8DC" transparent="1" zPosition="5" />\n'
    skin += '<widget name="hero_info" position="150,490" size="1300,34" font="Regular;25" foregroundColor="#FFB800" transparent="1" zPosition="5" />\n'

    # 9x2 poster rows (active row anchored at y=610, next row peeks at y=936)
    for r, y in enumerate(row_y):
        skin += f'<widget name="row_{r}" position="150,{y - 54}" size="1500,40" font="Regular;30" foregroundColor="#FFFFFF" transparent="1" zPosition="5" />\n'
        for c in range(cols):
            x = x0 + c * step
            skin += f'<widget name="sel_{r}_{c}" position="{x - 6},{y - 6}" size="{w + 12},{h + 12}" backgroundColor="#FFFFFF" cornerRadius="12" zPosition="1" />\n'
            skin += f'<widget name="card_{r}_{c}" position="{x},{y}" size="{w},{h}" font="Regular;21" foregroundColor="#C8C8D0" backgroundColor="#1E1E26" halign="center" valign="center" zPosition="2" />\n'
            skin += f'<widget name="poster_{r}_{c}" position="{x},{y}" size="{w},{h}" alphatest="off" cornerRadius="8" zPosition="3" />\n'
            skin += f'<widget name="tag_{r}_{c}" position="{x},{y + h - 40}" size="{w},40" font="Regular;22" foregroundColor="#FFFFFF" backgroundColor="#0E0E12" halign="center" valign="center" zPosition="4" />\n'
            skin += f'<widget name="fav_{r}_{c}" position="{x + w - 42},{y + 8}" size="34,34" pixmap="{FAV_HEART_PATH}" alphatest="blend" zPosition="5" />\n'

    skin += '</screen>'
    return get_adapted_skin(skin)


class VStreamStyleBrowserScreen(Screen):
    """Unified VSTREAM-style browser: collapsible sidebar with provider categories, hero backdrop, and 9x2 shelves."""

    COLS = 9
    ROWS = 2
    W = 180
    H = 264
    HERO = (1400, 600)
    SIDE = 96
    SIDE_OPEN = 360
    MENU_SLOTS = 8
    TOP_QUERY = "catalog?types=%s&sortBy=best-rated"
    NEW_QUERY = "catalog?types=%s&sortBy=recently-added"

    def __init__(self, session, provider_title, favorites_only=False):
        self.skin = generate_vstream_browser_skin("VStreamStyleBrowserScreen")
        Screen.__init__(self, session)
        self.session = session
        self.provider_title = provider_title
        self.provider_id = scraper.get_provider_id()
        self.favorites_only = favorites_only
        self.closed = False
        self._closed_flag = [False]
        self.started = None
        self.row_token = 0
        self.hero_token = 0
        self.in_menu = False
        self.menu_pos = 0
        self.menu_top = 0
        self.categories = []
        self.menu_items = []
        self._icon_pixmaps = {}
        self._sheet_cache = {}
        self._cells = {}
        self._asked = {}
        self._fav_urls = set()
        self.stack = []
        self.view = _VStreamView("favorites" if favorites_only else "home", [], True, "favorites" if favorites_only else "home")

        self["hero"] = Pixmap()
        self["panel"] = Label("")
        self["menu_up"] = Label("")
        self["menu_down"] = Label("")
        self["brand"] = Label(str(provider_title or "MyStreamer").upper())
        self["clock"] = Label(time.strftime("%H:%M"))
        self["hero_title"] = Label("")
        self["hero_meta"] = Label("")
        self["hero_plot"] = Label("")
        self["hero_info"] = Label("")

        for i in range(self.MENU_SLOTS):
            self[f"focus_{i}"] = Label("")
            self[f"mark_{i}"] = Label("")
            self[f"icon_{i}"] = Pixmap()
            self[f"menu_{i}"] = Label("")

        self.pic_pool = _RowPicturePool(workers=2)
        self.pics = {}
        for r in range(self.ROWS):
            self[f"row_{r}"] = Label("")
            for c in range(self.COLS):
                self[f"sel_{r}_{c}"] = Label("")
                self[f"card_{r}_{c}"] = Label("")
                self[f"poster_{r}_{c}"] = Pixmap()
                self[f"tag_{r}_{c}"] = Label("")
                self[f"fav_{r}_{c}"] = Pixmap()
                self.pics[(r, c)] = self._make_loader((r, c), f"poster_{r}_{c}")
        self.pics["hero"] = self._make_loader("hero", "hero")

        self["actions"] = ActionMap([
            "DirectionActions", "OkCancelActions", "ColorActions", "MenuActions", "ChannelSelectBaseActions"
        ], {
            "ok": self.on_ok,
            "cancel": self.on_back,
            "red": self.on_back,
            "yellow": self.toggle_fav,
            "blue": self.open_search,
            "menu": self.toggle_menu,
            "left": self.on_left,
            "right": self.on_right,
            "up": self.on_up,
            "down": self.on_down,
            "prevBouquet": self.page_up,
            "nextBouquet": self.page_down,
        }, -1)

        self.clock_timer = eTimer()
        self.clock_timer.callback.append(self._tick_clock)
        self.hero_timer = eTimer()
        self.hero_timer.callback.append(self._start_hero)

        self.onLayoutFinish.append(self._on_first)
        self.onClose.append(self._on_stop)

    # -- lifecycle ---------------------------------------------------------------
    def _make_loader(self, key, widget_name):
        pic = ePicLoad()
        closed_flag = self._closed_flag

        def _done(picInfo=None):
            if closed_flag[0] or getattr(self, "closed", True):
                return
            asked = getattr(self, "_asked", None)
            row_token = getattr(self, "row_token", None)
            if key != "hero" and (asked is None or asked.get(key) != row_token):
                return
            ptr = pic.getData()
            w = self.get(widget_name)
            if ptr and w and getattr(w, "instance", None):
                w.instance.setPixmap(ptr)
                w.show()

        pic.PictureData.get().append(_done)
        return pic

    def _on_first(self):
        for name in ("hero_title", "hero_plot"):
            if name in self:
                set_label_wrap(self[name], True)
        for r in range(self.ROWS):
            for c in range(self.COLS):
                set_label_wrap(self[f"card_{r}_{c}"], True)
        self._load_sidebar_icons()
        self._build_menu_items([])
        self._draw()
        self.clock_timer.start(60, True)

    def _on_stop(self):
        if hasattr(self, "_closed_flag"):
            self._closed_flag[0] = True
        self.closed = True
        try:
            self.clock_timer.stop()
        except Exception:
            pass
        try:
            self.hero_timer.stop()
        except Exception:
            pass
        try:
            self.pic_pool.close()
        except Exception:
            pass
        for pic in list(getattr(self, "pics", {}).values()):
            try:
                pic.PictureData.get().clear()
            except Exception:
                pass

    def _tick_clock(self):
        if getattr(self, "closed", True):
            return
        self["clock"].setText(time.strftime("%H:%M"))
        if self.started is None:
            self.started = False
            self.clock_timer.start(60, True)
        elif not self.started:
            self.started = True
            self.clock_timer.start(10000, False)
            if self.favorites_only:
                self._fav_urls = {i.get("url") for i in get_favorites()}
                self.show_view(_VStreamView("favorites", [_VStreamShelf("Favorites", items=get_favorites())], True, "favorites"))
            else:
                self._load_categories()

    # -- sidebar menu ------------------------------------------------------------
    def _load_sidebar_icons(self):
        for fname in ("vs_search.png", "vs_home.png", "vs_movies.png", "vs_series.png", "vs_top.png", "vs_genres.png", "vs_list.png", "vs_quit.png"):
            path = get_sel_pixmap_path(os.path.join(CATEGORY_ICON_DIR, fname))
            if os.path.exists(path):
                try:
                    self._icon_pixmaps[fname] = LoadPixmap(path)
                except Exception:
                    self._icon_pixmaps[fname] = None

    def _build_menu_items(self, cats):
        if self.favorites_only:
            self.menu_items = [
                {"key": "favorites", "title": "Favorites", "icon": "vs_list.png", "kind": "favorites"},
                {"key": "quit", "title": "Exit", "icon": "vs_quit.png", "kind": "quit"},
            ]
            return
        items = [
            {"key": "search", "title": "Search", "icon": "vs_search.png", "kind": "search"},
            {"key": "home", "title": "Home", "icon": "vs_home.png", "kind": "home"},
        ]
        for idx, cat in enumerate(cats or []):
            if not isinstance(cat, dict) or not cat.get("url"):
                continue
            items.append({
                "key": f"cat_{idx}",
                "title": str(cat.get("title") or f"Section {idx + 1}"),
                "icon": _pick_vstream_sidebar_icon(cat),
                "kind": "category",
                "url": cat["url"],
            })
        if self.provider_id == "vstream":
            items.append({"key": "top50", "title": "Top 50", "icon": "vs_top.png", "kind": "top50"})
            items.append({"key": "genres", "title": "Genres", "icon": "vs_genres.png", "kind": "genres"})
        items.append({"key": "favorites", "title": "Favorites", "icon": "vs_list.png", "kind": "favorites"})
        items.append({"key": "quit", "title": "Exit", "icon": "vs_quit.png", "kind": "quit"})
        self.menu_items = items
        self.menu_pos = min(self.menu_pos, max(0, len(self.menu_items) - 1))
        self._sync_menu_window()

    def _sync_menu_window(self):
        total = len(self.menu_items)
        if total <= self.MENU_SLOTS:
            self.menu_top = 0
            return
        if self.menu_pos < self.menu_top:
            self.menu_top = self.menu_pos
        elif self.menu_pos >= self.menu_top + self.MENU_SLOTS:
            self.menu_top = self.menu_pos - self.MENU_SLOTS + 1
        max_top = max(0, total - self.MENU_SLOTS)
        self.menu_top = max(0, min(self.menu_top, max_top))

    def _load_categories(self):
        self["hero_info"].setText("Loading categories...")

        def _fetch():
            try:
                cats = scraper.get_categories() or []
            except Exception as e:
                write_log(f"VStreamStyleBrowserScreen categories error: {e}")
                cats = []
            reactor.callFromThread(self._on_categories_loaded, cats)

        threading.Thread(target=_fetch, daemon=True).start()

    def _on_categories_loaded(self, cats):
        if getattr(self, "closed", True):
            return
        self.categories = cats or []
        self._build_menu_items(self.categories)
        self["hero_info"].setText("")
        self.show_view(self._build_home_view())

    # -- views -------------------------------------------------------------------
    def _build_home_view(self):
        shelves = []
        prov_favs = get_favorites(self.provider_id)
        if prov_favs:
            shelves.append(_VStreamShelf("Favorites", items=prov_favs))
        if self.provider_id == "vstream":
            shelves.extend([
                _VStreamShelf("Films les mieux notés", url="vstream_catalog:" + (self.TOP_QUERY % "movie"), limit=50),
                _VStreamShelf("Séries les mieux notées", url="vstream_catalog:" + (self.TOP_QUERY % "tv"), limit=50),
                _VStreamShelf("Séries ajoutées récemment", url="vstream_catalog:" + (self.NEW_QUERY % "tv")),
                _VStreamShelf("Films ajoutés récemment", url="vstream_catalog:" + (self.NEW_QUERY % "movie")),
            ])
        else:
            for cat in self.categories:
                if not isinstance(cat, dict) or not cat.get("url"):
                    continue
                if is_live_matches_category(cat.get("title"), cat.get("url")):
                    continue
                shelves.append(_VStreamShelf(str(cat.get("title") or "Items"), url=cat["url"]))
        return _VStreamView("home", shelves, grid=False, active_menu_key="home")

    def _open_menu_entry(self, entry):
        kind = entry.get("kind")
        if kind == "quit":
            self.close()
            return
        if kind == "search":
            self.open_search()
            return
        if kind == "home":
            view = self._build_home_view()
        elif kind == "top50":
            view = _VStreamView("top50", [
                _VStreamShelf("Top 50 films", url="vstream_catalog:" + (self.TOP_QUERY % "movie"), limit=50),
                _VStreamShelf("Top 50 séries", url="vstream_catalog:" + (self.TOP_QUERY % "tv"), limit=50),
            ], grid=False, active_menu_key=entry["key"])
        elif kind == "genres":
            view = _VStreamView("genres", [_VStreamShelf("Genres", url="vstream_genres")], grid=True, active_menu_key=entry["key"])
        elif kind == "favorites":
            favs = get_favorites() if self.favorites_only else get_favorites(self.provider_id)
            view = _VStreamView("favorites", [_VStreamShelf("Favorites", items=favs)], grid=True, active_menu_key=entry["key"])
        elif kind == "category":
            url = entry["url"]
            if is_live_matches_category(entry.get("title"), url):
                self.session.open(LiveEventsScreen, entry.get("title", "Live"), url)
                return
            view = _VStreamView("category", [_VStreamShelf(entry["title"], url=url)], grid=True, active_menu_key=entry["key"])
        else:
            return
        self.stack = []
        self.in_menu = False
        self.show_view(view)

    def show_view(self, view):
        self.view = view
        self._fav_urls = {i.get("url") for i in (get_favorites() if self.favorites_only else get_favorites(self.provider_id))}
        self["hero_info"].setText("")
        self._draw()
        self._ensure_visible_shelves_loaded()

    def _shelf_at(self, r):
        view = self.view
        if not view.shelves:
            return None, 0
        if view.grid:
            return view.shelves[0], (view.top + r) * self.COLS
        if view.top + r >= len(view.shelves):
            return None, 0
        shelf = view.shelves[view.top + r]
        return shelf, (shelf.pos // self.COLS) * self.COLS

    def _ensure_visible_shelves_loaded(self):
        for r in range(self.ROWS):
            shelf, _ = self._shelf_at(r)
            if shelf and shelf.url and not shelf.items:
                self._load_shelf(shelf)

    def _load_shelf(self, shelf):
        if shelf.busy or not shelf.url:
            return
        shelf.busy = True
        url = shelf.url

        def _work():
            try:
                if url.startswith("series_ep:"):
                    got = scraper.get_series_episodes(url[10:]) or []
                    parent = getattr(shelf, "_parent_series", None)
                    if parent:
                        for ep in got:
                            if not ep.get("poster"):
                                ep["poster"] = parent.get("poster")
                            if not ep.get("series_title"):
                                ep["series_title"] = parent.get("title")
                            if not ep.get("series_poster"):
                                ep["series_poster"] = parent.get("poster")
                            if not ep.get("series_backdrop"):
                                ep["series_backdrop"] = parent.get("backdrop")
                            if not ep.get("type"):
                                ep["type"] = "episode"
                elif url == "vstream_genres":
                    groups = scraper.VStreamCatalog().fetch("catalog/categories") or []
                    got = [
                        {"type": "vstream_genre", "title": g["name"], "url": f"genre:{g['id']}", "poster": f"tile:{n}"}
                        for n, g in enumerate(groups) if isinstance(g, dict) and "id" in g and "name" in g
                    ]
                elif url.startswith("vstream_catalog:"):
                    raw = url[len("vstream_catalog:"):]
                    path, page = raw.split("&page=") if "&page=" in raw else (raw, "1")
                    group = scraper.VStreamCatalog().fetch("catalog/movies?" + path.split("?", 1)[1] + "&page=" + page) or {}
                    got = scraper.VStreamCatalog.make_rows(group.get("data"))
                    if got and int(page) < int(group.get("last_page") or 1):
                        got.append({"type": "pagination", "direction": "next", "url": f"vstream_catalog:{path}&page={int(page) + 1}"})
                else:
                    got = scraper.get_items_list(url) or []
            except Exception as e:
                write_log(f"VStreamStyleBrowserScreen load error ({url}): {e}")
                got = []
            reactor.callFromThread(self._on_shelf_loaded, shelf, got)

        threading.Thread(target=_work, daemon=True).start()

    def _on_shelf_loaded(self, shelf, got):
        if getattr(self, "closed", True):
            return
        shelf.busy = False
        shelf.failed = not got
        if got:
            if any(isinstance(it, dict) and it.get("is_match") for it in got):
                if shelf is self.view.shelf and self.view.kind == "category":
                    self.session.open(LiveEventsScreen, shelf.title, shelf.url)
                    return
            known = {i.get("url") for i in shelf.items}
            next_url = None
            for it in got:
                if not isinstance(it, dict):
                    continue
                if it.get("type") == "pagination":
                    if it.get("direction") == "next":
                        next_url = it.get("url")
                    continue
                u = it.get("url")
                if u and u not in known:
                    known.add(u)
                    shelf.items.append(it)
            shelf.url = next_url
            if shelf.limit and len(shelf.items) >= shelf.limit:
                del shelf.items[shelf.limit:]
                shelf.url = None
        if shelf in self.view.shelves:
            self._draw(changed=shelf)

    # -- rendering ---------------------------------------------------------------
    @staticmethod
    def _card_tag(item, rank=0):
        if rank:
            return f"N° {rank}"
        if item.get("type") == "vstream_genre":
            return str(item.get("title") or "")
        title = str(item.get("title") or "")
        if item.get("type") == "episode":
            if "·" in title:
                return title.split("·")[0].strip()
            m = re.search(r"(S\d+\s*E\d+|الحلقة\s*\d+|EP?\s*\d+)", title, re.I)
            if m:
                return m.group(1).strip()
        if any(k in title for k in ("Saison", "الموسم", "Season")):
            if "·" in title:
                return title.split("·")[-1].strip()
            m = re.search(r"((?:Saison|الموسم|Season)\s*\S+)", title, re.I)
            if m:
                return m.group(1).strip()
        return ""

    def _draw(self, changed=None):
        if getattr(self, "closed", True):
            return
        if changed is None:
            self.row_token += 1
            for r in range(self.ROWS):
                for c in range(self.COLS):
                    self[f"poster_{r}_{c}"].hide()
                    self._cells[(r, c)] = None
        for r in range(self.ROWS):
            shelf, start = self._shelf_at(r)
            title = ""
            if shelf and (r == 0 or not self.view.grid):
                title = shelf.title
                if not shelf.items:
                    if shelf.url and not shelf.failed:
                        title += "  -  loading..."
                    elif shelf.failed:
                        title += "  -  unavailable (OK to retry)"
                    else:
                        title += "  -  empty"
            self[f"row_{r}"].setText(title)
            for c in range(self.COLS):
                item = shelf.items[start + c] if shelf and (start + c) < len(shelf.items) else None
                card = self[f"card_{r}_{c}"]
                tag = self[f"tag_{r}_{c}"]
                fav = self[f"fav_{r}_{c}"]
                if not item:
                    card.hide()
                    tag.hide()
                    fav.hide()
                    self[f"poster_{r}_{c}"].hide()
                    self._cells[(r, c)] = None
                    continue
                card.setText(str(item.get("title") or ""))
                card.show()
                t_text = self._card_tag(item, (start + c + 1) if (shelf and shelf.limit) else 0)
                if t_text:
                    tag.setText(t_text)
                    tag.show()
                else:
                    tag.hide()
                if item.get("type") != "vstream_genre" and item.get("url") in self._fav_urls:
                    fav.show()
                else:
                    fav.hide()
                url_key = item.get("url")
                if self._cells.get((r, c)) != url_key:
                    self._cells[(r, c)] = url_key
                    if item.get("poster"):
                        self.pic_pool.add(self._poster_worker, (r, c), item["poster"], self.row_token)
        self._select()

    def current(self):
        shelf = self.view.shelf
        return shelf.items[shelf.pos] if shelf.items and 0 <= shelf.pos < len(shelf.items) else None

    def _select(self):
        if getattr(self, "closed", True):
            return
        view = self.view
        shelf = view.shelf
        active_row = ((shelf.pos // self.COLS) if view.grid else view.row) - view.top
        active_col = shelf.pos % self.COLS if shelf.items else -1
        for r in range(self.ROWS):
            for c in range(self.COLS):
                on = (not self.in_menu and bool(shelf.items) and r == active_row and c == active_col)
                self[f"sel_{r}_{c}"].show() if on else self[f"sel_{r}_{c}"].hide()

        # Sidebar panel width & visible items
        if getattr(self["panel"], "instance", None):
            pw = scale_coord(self.SIDE_OPEN if self.in_menu else self.SIDE)
            self["panel"].instance.resize(eSize(pw, scale_coord(1080)))
        self._sync_menu_window()
        active_key = (self.stack[0] if self.stack else view).active_menu_key
        total_menu = len(self.menu_items)
        self["menu_up"].setText("▲" if self.menu_top > 0 else "")
        self["menu_down"].setText("▼" if (self.menu_top + self.MENU_SLOTS) < total_menu else "")
        for i in range(self.MENU_SLOTS):
            mi = self.menu_top + i
            if mi < total_menu:
                entry = self.menu_items[mi]
                is_focus = self.in_menu and mi == self.menu_pos
                is_mark = (not self.in_menu) and entry["key"] == active_key
                self[f"focus_{i}"].show() if is_focus else self[f"focus_{i}"].hide()
                self[f"mark_{i}"].show() if is_mark else self[f"mark_{i}"].hide()
                self[f"menu_{i}"].setText(entry["title"])
                self[f"menu_{i}"].show() if self.in_menu else self[f"menu_{i}"].hide()
                pix = self._icon_pixmaps.get(entry.get("icon"))
                icon_w = self[f"icon_{i}"]
                if pix and getattr(icon_w, "instance", None):
                    icon_w.instance.setPixmap(pix)
                    icon_w.show()
                else:
                    icon_w.hide()
            else:
                self[f"focus_{i}"].hide()
                self[f"mark_{i}"].hide()
                self[f"menu_{i}"].hide()
                self[f"icon_{i}"].hide()

        # Hero metadata
        item = self.current()
        self.hero_token += 1
        self.hero_timer.stop()
        if not item:
            self["hero_title"].setText("")
            self["hero_meta"].setText("")
            self["hero_plot"].setText("")
            self["hero"].hide()
            return
        show_prefix = f"{item['series_title']} - " if item.get("series_title") and item.get("type") == "episode" else ""
        self["hero_title"].setText(f"{show_prefix}{item.get('title', '')}")
        self["hero_meta"].setText(self._format_meta(item))
        cached_sheet = self._sheet_cache.get(item.get("url") or "") or {}
        self["hero_plot"].setText(item.get("plot") or cached_sheet.get("overview") or "")
        if item.get("type") != "vstream_genre":
            self.hero_timer.start(380, True)
        else:
            self["hero"].hide()

    def _format_meta(self, item):
        if item.get("type") == "vstream_genre":
            return "Genre"
        kind_map = {"series": "Series", "episode": "Episode", "movie": "Movie"}
        cached_sheet = self._sheet_cache.get(item.get("url") or "") or {}
        parts = [
            str(item.get("year") or "") if str(item.get("year") or "") != "N/A" else "",
            kind_map.get(item.get("type"), "Movie"),
            str(item.get("quality") or "") if str(item.get("quality") or "") != "N/A" else "",
            f"★ {item['rating']}" if item.get("rating") and str(item.get("rating")) != "N/A" else "",
            "In Favorites" if item.get("url") in self._fav_urls else "",
        ]
        parts.extend(cached_sheet.get("extra") or [])
        return "   ".join(p for p in parts if p)

    # -- images ------------------------------------------------------------------
    def _poster_worker(self, key, url, token):
        if getattr(self, "closed", True) or self.row_token != token:
            return
        try:
            tw, th = scale_coord(self.W), scale_coord(self.H)
            h = hashlib.md5(url.encode("utf-8")).hexdigest()[:16]
            path = os.path.join(POSTER_CACHE_DIR, f"vs_p_{h}_{tw}.jpg")
            with _get_poster_path_lock(path):
                if os.path.exists(path) and os.path.getsize(path) > 500:
                    ensure_file_is_valid_jpeg(path)
                elif url.startswith("tile:"):
                    _make_vstream_genre_tile(int(url[5:]), (tw, th), path)
                else:
                    fetch_url = re.sub(
                        r"^https://www\.themoviedb\.org/t/p/[^/]+/",
                        "https://image.tmdb.org/t/p/w342/",
                        url,
                    )
                    r = _fetch_poster_response(fetch_url, timeout=10)
                    if r.status_code != 200 or len(r.content) < 800:
                        return
                    content = ensure_solid_poster(r.content, target_size=(tw, th))
                    tmp = f"{path}.{threading.get_ident()}.tmp"
                    with open(tmp, "wb") as f:
                        f.write(content)
                    ensure_file_is_valid_jpeg(tmp)
                    os.replace(tmp, path)
            if not getattr(self, "closed", True) and self.row_token == token:
                reactor.callFromThread(self._show_pic, key, path, token)
        except Exception as e:
            write_log(f"VStreamStyleBrowserScreen poster error: {e}")

    def _start_hero(self):
        item = self.current()
        if not getattr(self, "closed", True) and item and item.get("type") != "vstream_genre":
            self.pic_pool.add(self._hero_worker, dict(item), self.hero_token)

    def _hero_worker(self, item, token):
        if getattr(self, "closed", True) or token != self.hero_token:
            return
        try:
            url_key = item.get("url") or ""
            if url_key.startswith("vstream://item/") and url_key not in self._sheet_cache:
                try:
                    vid = scraper.VStreamCatalog.parse(url_key)[0]
                    if vid:
                        sheet = scraper.VStreamCatalog().fetch(f"media/{vid}/sheet")
                        if isinstance(sheet, dict) and sheet:
                            note = ((sheet.get("note") or {}).get("tmdb") or {}).get("average")
                            length = (sheet.get("runtime") or {}).get("human") if sheet.get("type") == "movie" else ""
                            kinds = ", ".join(str(g.get("name")) for g in (sheet.get("categories") or [])[:3])
                            self._sheet_cache[url_key] = {
                                "overview": str(sheet.get("overview") or ""),
                                "extra": [f"{note} %" if note else "", length or "", kinds],
                            }
                            reactor.callFromThread(self._update_hero_text, item, token)
                except Exception as e:
                    write_log(f"VStreamStyleBrowserScreen sheet error: {e}")

            if getattr(self, "closed", True) or token != self.hero_token:
                return

            hw, hh = scale_coord(self.HERO[0]), scale_coord(self.HERO[1])
            ident = url_key or f"{item.get('title', '')}_{item.get('poster', '')}"
            item_hash = hashlib.md5(ident.encode("utf-8")).hexdigest()[:16]
            fade_path = os.path.join(POSTER_CACHE_DIR, f"vs_h_{item_hash}_{hw}x{hh}.jpg")

            with _get_poster_path_lock(fade_path):
                if os.path.exists(fade_path) and os.path.getsize(fade_path) > 2000:
                    ensure_file_is_valid_jpeg(fade_path)
                    reactor.callFromThread(self._show_pic, "hero", fade_path, token)
                    return

                from io import BytesIO
                from PIL import Image, ImageOps
                img_bytes = None
                src_path = None

                bd_url = item.get("backdrop") or item.get("series_backdrop") or ""
                if bd_url and bd_url != item.get("poster"):
                    bd_url = re.sub(
                        r"^https://www\.themoviedb\.org/t/p/[^/]+/",
                        "https://image.tmdb.org/t/p/w1280/",
                        bd_url,
                    )
                    try:
                        r = _fetch_poster_response(bd_url, timeout=10)
                        if r.status_code == 200 and len(r.content) > 1000:
                            img_bytes = r.content
                    except Exception:
                        pass

                if not img_bytes and token == self.hero_token and not getattr(self, "closed", True):
                    try:
                        src_path = backdrop_resolver.resolve_and_prepare_backdrop(item, {}, POSTER_CACHE_DIR)
                    except Exception:
                        src_path = None

                if not img_bytes and not src_path and item.get("poster"):
                    try:
                        p_url = re.sub(
                            r"^https://www\.themoviedb\.org/t/p/[^/]+/",
                            "https://image.tmdb.org/t/p/w780/",
                            item["poster"],
                        )
                        r = _fetch_poster_response(p_url, timeout=10)
                        if r.status_code == 200 and len(r.content) > 1000:
                            img_bytes = r.content
                    except Exception:
                        pass

                if getattr(self, "closed", True) or token != self.hero_token:
                    return

                if img_bytes:
                    im = Image.open(BytesIO(img_bytes)).convert("RGB")
                elif src_path and os.path.exists(src_path):
                    im = Image.open(src_path).convert("RGB")
                else:
                    return

                fitted = ImageOps.fit(im, (hw, hh), centering=(0.5, 0.2))
                faded = Image.composite(
                    fitted, Image.new("RGB", (hw, hh), (14, 14, 18)), _get_hero_fade_mask((hw, hh)))
                tmp = f"{fade_path}.{threading.get_ident()}.tmp"
                faded.save(tmp, "JPEG", quality=88)
                os.replace(tmp, fade_path)

            if not getattr(self, "closed", True) and token == self.hero_token:
                reactor.callFromThread(self._show_pic, "hero", fade_path, token)
        except Exception as e:
            write_log(f"VStreamStyleBrowserScreen hero error: {e}")

    def _update_hero_text(self, item, token):
        if getattr(self, "closed", True) or token != self.hero_token:
            return
        cached_sheet = self._sheet_cache.get(item.get("url") or "") or {}
        self["hero_plot"].setText(item.get("plot") or cached_sheet.get("overview") or "")
        self["hero_meta"].setText(self._format_meta(item))

    def _show_pic(self, key, path, token):
        if getattr(self, "closed", True) or token != (self.hero_token if key == "hero" else self.row_token):
            return
        try:
            ensure_file_is_valid_jpeg(path)
            self._asked[key] = token
            size = self.HERO if key == "hero" else (self.W, self.H)
            self.pics[key].setPara((scale_coord(size[0]), scale_coord(size[1]), 1, 1, 0, 1, "#00101014"))
            self.pics[key].startDecode(path)
        except Exception:
            pass

    # -- navigation --------------------------------------------------------------
    def toggle_menu(self):
        if self.in_menu:
            self.in_menu = False
            self._select()
        else:
            self._open_sidebar()

    def _open_sidebar(self):
        active_key = (self.stack[0] if self.stack else self.view).active_menu_key
        idx = next((i for i, it in enumerate(self.menu_items) if it["key"] == active_key), 0)
        self.menu_pos = idx
        self.in_menu = True
        self._select()

    def on_left(self):
        if self.in_menu:
            return
        shelf = self.view.shelf
        if not shelf.items or shelf.pos == 0 or (self.view.grid and shelf.pos % self.COLS == 0):
            self._open_sidebar()
        else:
            self._move_pos(-1)

    def on_right(self):
        if self.in_menu:
            self.in_menu = False
            self._select()
        else:
            self._move_pos(1)

    def on_up(self):
        if self.in_menu:
            if self.menu_items:
                self.menu_pos = (self.menu_pos - 1) % len(self.menu_items)
                self._select()
        elif self.view.grid:
            if self.view.shelf.pos >= self.COLS:
                self._move_pos(-self.COLS)
        else:
            self._move_row(-1)

    def on_down(self):
        if self.in_menu:
            if self.menu_items:
                self.menu_pos = (self.menu_pos + 1) % len(self.menu_items)
                self._select()
        elif self.view.grid:
            shelf = self.view.shelf
            if shelf.items and (shelf.pos // self.COLS) < ((len(shelf.items) - 1) // self.COLS):
                self._move_pos(self.COLS)
            else:
                self._load_shelf(shelf)
        else:
            self._move_row(1)

    def page_up(self):
        if self.in_menu:
            return
        if self.view.grid:
            self._move_pos(-self.COLS)
        else:
            self._move_row(-1)

    def page_down(self):
        if self.in_menu:
            return
        if self.view.grid:
            self._move_pos(self.COLS)
        else:
            self._move_row(1)

    def _move_row(self, step):
        view = self.view
        new_row = view.row + step
        if not 0 <= new_row < len(view.shelves):
            return
        view.row = view.top = new_row
        self._draw()
        self._ensure_visible_shelves_loaded()

    def _move_pos(self, step):
        view = self.view
        shelf = view.shelf
        if not shelf.items:
            return self._load_shelf(shelf)
        old = shelf.pos
        shelf.pos = max(0, min(len(shelf.items) - 1, old + step))
        if shelf.pos >= len(shelf.items) - 2 * self.COLS:
            self._load_shelf(shelf)
        if shelf.pos == old:
            return
        row_changed = (shelf.pos // self.COLS) != (old // self.COLS)
        if view.grid:
            view.top = shelf.pos // self.COLS
        self._draw() if row_changed else self._select()

    # -- actions -----------------------------------------------------------------
    def on_back(self):
        if self.in_menu:
            self.close()
            return
        if self.stack:
            prev = self.stack.pop()
            self.show_view(prev)
            return
        self._open_sidebar()

    def on_ok(self):
        if self.in_menu:
            if 0 <= self.menu_pos < len(self.menu_items):
                self._open_menu_entry(self.menu_items[self.menu_pos])
            return
        item = self.current()
        if not item:
            shelf = self.view.shelf
            shelf.failed = False
            self._load_shelf(shelf)
            self._draw()
            return
        if item.get("type") == "vstream_genre":
            self.stack.append(self.view)
            ask = self.TOP_QUERY + "&categoriesIds=" + item["url"].split(":")[1]
            self.show_view(_VStreamView("genre", [
                _VStreamShelf("Films : " + item["title"], url="vstream_catalog:" + (ask % "movie")),
                _VStreamShelf("Séries : " + item["title"], url="vstream_catalog:" + (ask % "tv")),
            ], grid=False, active_menu_key="genres"))
            return
        if self.favorites_only and item.get("provider"):
            try:
                scraper.set_provider(item["provider"])
            except Exception:
                pass
        if item.get("type") == "series" or item.get("is_series"):
            self.stack.append(self.view)
            ep_shelf = _VStreamShelf(str(item.get("title") or "Episodes"), url="series_ep:" + item["url"], kind="episodes")
            ep_shelf._parent_series = item
            self.show_view(_VStreamView("episodes", [ep_shelf], grid=True, active_menu_key=self.view.active_menu_key))
            return
        self.session.open(ItemDetailScreen, item)

    def toggle_fav(self):
        if self.in_menu:
            return
        item = self.current()
        if not item or item.get("type") == "vstream_genre":
            return
        prov = item.get("provider") or self.provider_id
        now = toggle_favorite(dict(item), provider=prov)
        if now:
            self._fav_urls.add(item["url"])
        else:
            self._fav_urls.discard(item["url"])
        if self.view.kind == "favorites":
            favs = get_favorites() if self.favorites_only else get_favorites(self.provider_id)
            shelf = self.view.shelf
            shelf.items = favs
            shelf.pos = min(shelf.pos, max(0, len(favs) - 1))
            self.view.top = shelf.pos // self.COLS if shelf.items else 0
            self._draw()
        else:
            self._select()
        self["hero_info"].setText("Added to Favorites" if now else "Removed from Favorites")

    def open_search(self):
        if self.favorites_only:
            return
        try:
            from .keyboard import MyStreamerKeyboard
        except Exception:
            from Screens.VirtualKeyBoard import VirtualKeyBoard as MyStreamerKeyboard
        self.session.openWithCallback(
            self._on_search_submitted,
            MyStreamerKeyboard,
            title=f"Search in {self.provider_title}",
            text="",
        )

    def _on_search_submitted(self, query=None):
        query_str = str(query or "").strip()
        if not query_str:
            return
        try:
            from .keyboard import add_search_history
            add_search_history(query_str)
        except Exception:
            pass
        search_url = scraper.get_search_url(query_str) or f"search://{self.provider_id}/{urllib.parse.quote(query_str)}"
        self.stack = []
        self.in_menu = False
        self.show_view(_VStreamView("search", [_VStreamShelf(f"Results: {query_str}", url=search_url)], grid=True, active_menu_key="search"))


class FavoritesBackdropRowScreen(VStreamStyleBrowserScreen):
    def __init__(self, session):
        VStreamStyleBrowserScreen.__init__(self, session, "⭐ Favorites", favorites_only=True)


# ==============================================================================
# LIST SYSTEM (Fixed Custom Scrollbar & Metadata)
# ==============================================================================
def generate_item_list_skin(screen_name="ItemListScreen"):
    glow_hex = get_glow_hex()
    bg_pix = get_background_pixmap()
    sel_pix = get_sel_pixmap_path(SEL_PIXMAP_PATH) if os.path.exists(
        SEL_PIXMAP_PATH) else get_sel_pixmap_path("/usr/lib/enigma2/python/Plugins/Extensions/MyStreamer/img/sel60050.png")
    skin = f'<screen name="{screen_name}" position="center,center" size="1920,1080" title="Items" backgroundColor="#101015" flags="wfNoBorder">\n'
    if bg_pix:
        skin += f'<ePixmap position="0,0" size="1920,1080" zPosition="-1" pixmap="{bg_pix}" alphatest="off" />\n'
    skin += f'<eLabel position="0,0" size="1920,4" backgroundColor="{glow_hex}" zPosition="10" />\n'
    skin += f'<widget name="provider_name" position="80,20" size="650,36" font="Regular;26" foregroundColor="{glow_hex}" transparent="1" zPosition="5" />\n'
    skin += f'<widget name="clock" position="1580,20" size="260,36" font="Regular; 30" foregroundColor="{glow_hex}" halign="right" transparent="1" />\n'
    skin += f'<widget name="header" position="80,68" size="1760,60" font="Regular;42" foregroundColor="{glow_hex}" transparent="1" />\n'
    skin += '<eLabel name="" position="74,152" size="626,766" zPosition="1" cornerRadius="10" backgroundColor="#1e1e26" />\n'
    skin += f'<widget name="menu" position="80,160" size="600,750" font="Regular;28" itemHeight="50" enableWrapAround="1" transparent="0" backgroundColor="#1e1e26" scrollbarMode="showNever" zPosition="2" selectionPixmap="{sel_pix}" />\n'
    skin += '<eLabel position="688,160" size="6,750" zPosition="2" backgroundColor="#2b2626" cornerRadius="3" />\n'
    skin += f'<widget name="scrollbar_thumb" position="688,160" size="6,100" backgroundColor="{glow_hex}" zPosition="3" transparent="0" cornerRadius="3" />\n'
    skin += '<widget name="detail_title" position="760,160" size="720,70" font="Regular;38" foregroundColor="#FFFFFF" transparent="1" halign="left" />\n'
    skin += f'<widget name="type_label" position="1300,260" size="180,40" font="Regular;26" foregroundColor="{glow_hex}" transparent="1" halign="right" />\n'
    skin += '<widget name="type_value" position="760,260" size="520,40" font="Regular;26" foregroundColor="#FFFFFF" transparent="1" halign="right" />\n'
    skin += f'<widget name="year_label" position="1300,320" size="180,40" font="Regular;26" foregroundColor="{glow_hex}" transparent="1" halign="right" />\n'
    skin += '<widget name="year_value" position="760,320" size="520,40" font="Regular;26" foregroundColor="#FFFFFF" transparent="1" halign="right" />\n'
    skin += f'<widget name="quality_label" position="1300,380" size="180,40" font="Regular;26" foregroundColor="{glow_hex}" transparent="1" halign="right" />\n'
    skin += '<widget name="quality_value" position="760,380" size="520,40" font="Regular;26" foregroundColor="#FFFFFF" transparent="1" halign="right" />\n'
    skin += f'<widget name="rating_label" position="1300,440" size="180,40" font="Regular;26" foregroundColor="{glow_hex}" transparent="1" halign="right" />\n'
    skin += '<widget name="rating_value" position="760,440" size="520,40" font="Regular;26" foregroundColor="#FFFFFF" transparent="1" halign="right" />\n'
    skin += '<widget name="description" position="760,500" size="720,410" font="Regular;24" foregroundColor="#CCCCCC" transparent="1" halign="right" />\n'
    skin += '<eLabel position="1516,156" size="308,458" backgroundColor="#151722" cornerRadius="10" zPosition="1" />\n'
    skin += '<widget name="poster" position="1520,160" size="300,450" alphatest="blend" zPosition="2" />\n'
    # Bottom Buttons in LukaTV Style: Red, Yellow
    skin += render_lukatv_button("key_red", "#e53935", 80, 1005, 250, 50, "Regular;24")
    skin += render_lukatv_button("key_yellow", "#fdd835", 350, 1005, 250, 50, "Regular;24")
    skin += '<widget name="status" position="620,1005" size="1220,44" font="Regular;22" foregroundColor="#888888" halign="right" valign="center" transparent="1" zPosition="3" />\n'
    skin += '</screen>'
    return get_adapted_skin(skin)


class ItemListScreen(Screen):
    def __init__(self, session, cat_title, cat_url):
        self.skin = generate_item_list_skin("ItemListScreen")
        Screen.__init__(self, session)
        self.session = session
        self.cat_url = cat_url
        self["header"] = Label(cat_title)
        self["provider_name"] = Label(
            f"Provider: {get_active_provider_title()}")
        self["clock"] = Label("")
        self["status"] = Label("Loading items...")
        self["menu"] = ColoredMenuList([], item_height=50)

        self["scrollbar_thumb"] = Label()

        self["detail_title"] = Label("")
        self["type_label"] = Label("النوع")
        self["type_value"] = Label("")
        self["year_label"] = Label("سنة الإنتاج")
        self["year_value"] = Label("")
        self["quality_label"] = Label("الجودة")
        self["quality_value"] = Label("")
        self["rating_label"] = Label("التقييم")
        self["rating_value"] = Label("")
        self["description"] = Label("")
        self["poster"] = Pixmap()
        self["key_red"] = Label("Back")
        self["key_yellow"] = Label("FAV")

        self.picload = ePicLoad()
        self.picload.PictureData.get().append(self.show_poster_callback)
        self.current_poster_url = None

        self["menu"].onSelectionChanged.append(self.update_selected_item)
        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions"], {
                "ok": self.open_detail,
                "cancel": self.close,
                "red": self.close,
                "yellow": self.toggle_fav,
            }, -1)
        self.clock_timer = eTimer()
        self.clock_timer.callback.append(self.update_clock)
        self.onLayoutFinish.extend(
            (self.start_clock, self.load_items, self.set_rtl))
        self.onClose.append(self.clock_timer.stop)

    def set_rtl(self):
        for name in ("detail_title", "description"):
            if name in self:
                set_label_wrap(self[name], True)

    def start_clock(self):
        self.update_clock()
        self.clock_timer.start(1000, False)

    def update_clock(self):
        self["clock"].setText(datetime.now().strftime("%H:%M:%S"))

    def load_items(self):
        def _fetch():
            items = scraper.get_items_list(self.cat_url)
            reactor.callFromThread(self._update_ui, items)
        threading.Thread(target=_fetch, daemon=True).start()

    def _update_ui(self, items):
        if items and any(isinstance(it, dict) and it.get("is_match") for it in items):
            self.session.openWithCallback(
                self.close, LiveEventsScreen, self["header"].getText(), self.cat_url)
            return
        menu_items = []
        for i in items:
            if i.get("type") == "pagination":
                color = 0xFFFF00 if i.get("direction") == "prev" else 0x00FFFF
                menu_items.append(build_list_item(i["title"], i, color, 560))
            else:
                is_fav = is_favorite(i)
                menu_items.append(build_list_item(
                    f"{i.get('title', '')} [{i.get('year', '')}]", i, 0xFFFFFF, 560, is_fav=is_fav))

        self["menu"].setList(menu_items)
        self.update_selected_item()
        self["status"].setText(f"{len(items)} items. OK: Select | Exit: Back")

    def update_scrollbar(self):
        if not self.get("scrollbar_thumb") or not getattr(self["scrollbar_thumb"], "instance", None):
            return
        total = len(self["menu"].list)
        visible = 15
        if total <= visible:
            self["scrollbar_thumb"].hide()
        else:
            self["scrollbar_thumb"].show()
            track_h = scale_coord(750)
            thumb_height = max(scale_coord(40), int(
                track_h * (visible / float(total))))
            scroll_range = track_h - thumb_height
            idx = self["menu"].l.getCurrentSelectionIndex()
            percent = float(idx) / float(total - 1) if total > 1 else 0
            thumb_y = scale_coord(160) + int(percent * scroll_range)
            self["scrollbar_thumb"].instance.move(
                ePoint(scale_coord(688), thumb_y))
            self["scrollbar_thumb"].instance.resize(
                eSize(scale_coord(6), thumb_height))

    def update_selected_item(self):
        self.update_scrollbar()
        selected = self["menu"].getCurrent()

        if not selected:
            return

        item = selected[0][1]
        if not isinstance(item, dict):
            return

        self["detail_title"].setText(item.get("title", ""))
        self["type_value"].setText({"movie": "فيلم", "series": "مسلسل", "pagination": "تصفح الصفحات"}.get(
            item.get("type", "item"), item.get("type", "item").title()))
        self["year_value"].setText(
            item.get("year") or item.get("date") or "N/A")
        self["quality_value"].setText(item.get("quality", "N/A"))

        rating = item.get("rating", "")
        self["rating_value"].setText(
            f"★ {rating}" if rating and rating != "N/A" else "N/A")
        self["description"].setText(
            item.get("thumb_alt") or item.get("image_alt") or "")

        if "key_yellow" in self:
            if item.get("type") != "pagination":
                is_fav = is_favorite(item)
                self["key_yellow"].setText("UNFAV" if is_fav else "FAV")
            else:
                self["key_yellow"].setText("")

        if item.get("type") == "pagination":
            direction = item.get("direction", "next")
            pag_path = PREV_PAGE_PIXMAP_PATH if direction == "prev" else NEXT_PAGE_PIXMAP_PATH
            if os.path.exists(pag_path):
                self.current_poster_url = pag_path
                self["poster"].show()
                self._decode_poster(pag_path)
                return

        poster_url = item.get("poster")
        if poster_url and poster_url != self.current_poster_url:
            self.current_poster_url = poster_url
            self["poster"].show()
            cached = item.get("cached_poster")
            if cached and os.path.exists(cached) and os.path.getsize(cached) > 1000:
                self._decode_poster(cached)
            else:
                threading.Thread(target=self.download_list_poster,
                                 args=(poster_url,), daemon=True).start()
        elif not poster_url:
            self.current_poster_url = None
            self["poster"].hide()

    def download_list_poster(self, url):
        try:
            h = hashlib.md5(url.encode("utf-8")).hexdigest()[:12]
            path = os.path.join(POSTER_CACHE_DIR, f"poster_{h}.jpg")
            selected = self["menu"].getCurrent()
            if selected and isinstance(selected[0][1], dict):
                selected[0][1]["cached_poster"] = path

            path_lock = _get_poster_path_lock(path)
            with path_lock:
                if os.path.exists(path) and os.path.getsize(path) > 1000:
                    ensure_file_is_valid_jpeg(path)
                    reactor.callFromThread(self._decode_poster, path)
                    return

                r = _fetch_poster_response(url, timeout=10)
                if r.status_code == 200 and len(r.content) > 1000:
                    content = ensure_solid_poster(
                        r.content, target_size=(scale_coord(300), scale_coord(450)))
                    tmp_path = f"{path}.{threading.get_ident()}.tmp"
                    with open(tmp_path, "wb") as f:
                        f.write(content)
                    ensure_file_is_valid_jpeg(tmp_path)
                    os.replace(tmp_path, path)
                    reactor.callFromThread(self._decode_poster, path)
        except Exception:
            pass

    def _decode_poster(self, path):
        ensure_file_is_valid_jpeg(path)
        self.picload.setPara(
            (scale_coord(300), scale_coord(450), 1, 1, 0, 1, "#00000000"))
        self.picload.startDecode(path)

    def show_poster_callback(self, picInfo=None):
        ptr = self.picload.getData()
        if ptr:
            self["poster"].instance.setPixmap(ptr)

    def toggle_fav(self):
        sel = self["menu"].getCurrent()
        if not sel or not isinstance(sel[0][1], dict):
            return
        item = sel[0][1]
        if item.get("type") == "pagination":
            return
        now_fav = toggle_favorite(item)
        if "key_yellow" in self:
            self["key_yellow"].setText("UNFAV" if now_fav else "FAV")
        self["status"].setText(
            f"{'Added to' if now_fav else 'Removed from'} Favorites: {item.get('title', '')}")
        if getattr(self, "is_favorites_view", False):
            self.load_favorites()
        else:
            idx = self["menu"].l.getCurrentSelectionIndex()
            items_list = list(self["menu"].list)
            if 0 <= idx < len(items_list):
                title_str = f"{item['title']} [{item.get('year', '')}]"
                items_list[idx] = build_list_item(
                    title_str, item, 0xFFFFFF, 560, is_fav=now_fav)
                self["menu"].setList(items_list)
                self["menu"].moveToIndex(idx)

    def open_detail(self):
        sel = self["menu"].getCurrent()
        if sel:
            item = sel[0][1]
            if isinstance(item, dict) and item.get("type") == "pagination":
                self.cat_url = item["url"]
                self["status"].setText("Loading next page...")
                self.load_items()
            elif isinstance(item, dict) and (item.get("type") == "series" or item.get("is_series")):
                self.session.open(_get_episode_screen_class(), item)
            else:
                self.session.open(ItemDetailScreen, item)


class EpisodeListScreen(Screen):
    def __init__(self, session, series_item):
        self.skin = generate_item_list_skin("EpisodeListScreen")
        Screen.__init__(self, session)
        self.session = session
        self.series_item = series_item
        self.series_url = series_item.get("url")
        self["header"] = Label(series_item.get("title", "Series"))
        self["provider_name"] = Label(
            f"Provider: {get_active_provider_title()}")
        self["clock"] = Label("")
        self["status"] = Label("Loading episodes...")
        self["menu"] = ColoredMenuList([], item_height=50)
        self["scrollbar_thumb"] = Label()

        self["detail_title"] = Label("")
        self["type_label"] = Label("النوع")
        self["type_value"] = Label("")
        self["year_label"] = Label("سنة الإنتاج")
        self["year_value"] = Label("")
        self["quality_label"] = Label("الجودة")
        self["quality_value"] = Label("")
        self["rating_label"] = Label("التقييم")
        self["rating_value"] = Label("")
        self["description"] = Label("")
        self["poster"] = Pixmap()
        self["key_red"] = Label("Back")
        self["key_yellow"] = Label("FAV")

        self.picload = ePicLoad()
        self.picload.PictureData.get().append(self.show_poster_callback)

        self["menu"].onSelectionChanged.append(self.update_selected_item)
        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions"], {
                "ok": self.open_episode,
                "cancel": self.close,
                "red": self.close,
                "yellow": self.toggle_fav,
            }, -1)
        self.onLayoutFinish.extend((self.load_episodes, self.set_rtl))

    def set_rtl(self):
        for name in ("detail_title", "description"):
            if name in self:
                set_label_wrap(self[name], True)

    def load_episodes(self):
        def _fetch():
            episodes = scraper.get_series_episodes(self.series_url)
            reactor.callFromThread(self._update_ui, episodes)
        threading.Thread(target=_fetch, daemon=True).start()

    def _update_ui(self, episodes):
        menu_items = []
        for ep in episodes:
            is_fav = is_favorite(ep)
            menu_items.append(build_list_item(
                ep.get("title", "Episode"), ep, 0xFFFFFF, 560, is_fav=is_fav))
        self["menu"].setList(menu_items)
        self.update_selected_item()
        self["status"].setText(
            f"{len(episodes)} episodes. OK: Select | Exit: Back")

    def update_scrollbar(self):
        if not self.get("scrollbar_thumb") or not getattr(self["scrollbar_thumb"], "instance", None):
            return
        total = len(self["menu"].list)
        visible = 15
        if total <= visible:
            self["scrollbar_thumb"].hide()
        else:
            self["scrollbar_thumb"].show()
            track_h = scale_coord(750)
            thumb_height = max(scale_coord(40), int(
                track_h * (visible / float(total))))
            scroll_range = track_h - thumb_height
            idx = self["menu"].l.getCurrentSelectionIndex()
            percent = float(idx) / float(total - 1) if total > 1 else 0
            thumb_y = scale_coord(160) + int(percent * scroll_range)
            self["scrollbar_thumb"].instance.move(
                ePoint(scale_coord(688), thumb_y))
            self["scrollbar_thumb"].instance.resize(
                eSize(scale_coord(6), thumb_height))

    def update_selected_item(self):
        self.update_scrollbar()
        sel = self["menu"].getCurrent()
        if sel:
            item = sel[0][1]
            self["detail_title"].setText(item.get("title", ""))
            self["type_value"].setText("حلقة")
            self["year_value"].setText(item.get("date", ""))

            if "key_yellow" in self:
                is_fav = is_favorite(item)
                self["key_yellow"].setText("UNFAV" if is_fav else "FAV")

            poster_url = item.get("poster") or self.series_item.get("poster")
            if poster_url:
                cached = item.get("cached_poster")
                if cached and os.path.exists(cached) and os.path.getsize(cached) > 1000:
                    self._decode_poster(cached)
                else:
                    threading.Thread(target=self.download_list_poster, args=(
                        poster_url,), daemon=True).start()

    def download_list_poster(self, url):
        try:
            h = hashlib.md5(url.encode("utf-8")).hexdigest()[:12]
            path = os.path.join(POSTER_CACHE_DIR, f"poster_{h}.jpg")
            sel = self["menu"].getCurrent()
            if sel and isinstance(sel[0][1], dict):
                sel[0][1]["cached_poster"] = path

            path_lock = _get_poster_path_lock(path)
            with path_lock:
                if os.path.exists(path) and os.path.getsize(path) > 1000:
                    ensure_file_is_valid_jpeg(path)
                    reactor.callFromThread(self._decode_poster, path)
                    return

                r = _fetch_poster_response(url, timeout=10)
                if r.status_code == 200 and len(r.content) > 1000:
                    content = ensure_solid_poster(
                        r.content, target_size=(scale_coord(300), scale_coord(450)))
                    tmp_path = f"{path}.{threading.get_ident()}.tmp"
                    with open(tmp_path, "wb") as f:
                        f.write(content)
                    ensure_file_is_valid_jpeg(tmp_path)
                    os.replace(tmp_path, path)
                    reactor.callFromThread(self._decode_poster, path)
        except Exception:
            pass

    def _decode_poster(self, path):
        ensure_file_is_valid_jpeg(path)
        self.picload.setPara(
            (scale_coord(300), scale_coord(450), 1, 1, 0, 1, "#00000000"))
        self.picload.startDecode(path)

    def show_poster_callback(self, picInfo=None):
        ptr = self.picload.getData()
        if ptr:
            self["poster"].instance.setPixmap(ptr)

    def toggle_fav(self):
        sel = self["menu"].getCurrent()
        if not sel or not isinstance(sel[0][1], dict):
            return
        item = sel[0][1]
        now_fav = toggle_favorite(item)
        if "key_yellow" in self:
            self["key_yellow"].setText("UNFAV" if now_fav else "FAV")
        self["status"].setText(
            f"{'Added to' if now_fav else 'Removed from'} Favorites: {item.get('title', '')}")
        idx = self["menu"].l.getCurrentSelectionIndex()
        items_list = list(self["menu"].list)
        if 0 <= idx < len(items_list):
            items_list[idx] = build_list_item(
                item.get("title", "Episode"), item, 0xFFFFFF, 560, is_fav=now_fav)
            self["menu"].setList(items_list)
            self["menu"].moveToIndex(idx)

    def open_episode(self):
        sel = self["menu"].getCurrent()
        if sel:
            ep = sel[0][1]
            if isinstance(ep, dict) and (ep.get("type") == "series" or ep.get("is_series")):
                self.session.open(_get_episode_screen_class(), ep)
                return
            if not ep.get("series_title"):
                ep["series_title"] = self.series_item.get("title")
            if not ep.get("series_poster"):
                ep["series_poster"] = self.series_item.get("poster")
            if not ep.get("series_backdrop"):
                ep["series_backdrop"] = self.series_item.get("backdrop")
            if not ep.get("type"):
                ep["type"] = "episode"
            self.session.open(ItemDetailScreen, ep)


class FavoritesGridScreen(BaseGridScreen):
    """Grid layout screen for browsing and managing all favorite items."""

    def __init__(self, session):
        self.is_favorites_view = True
        skin = generate_item_grid_skin()
        BaseGridScreen.__init__(
            self, session, "⭐ Favorites (المفضلة)", items_per_page=12, cols=6,
            grid_x=80, grid_y=160, col_w=290, row_h=410,
            p_w=228, p_h=333, z_w=248, z_h=353, skin_xml=skin
        )

    def load_data(self):
        self.load_favorites()

    def load_favorites(self):
        favs = get_favorites()
        self.grid_items = favs
        self.current_index = 0
        self.current_page = 0
        self.render_page()
        if favs:
            self["status"].setText(
                f"Favorites: {len(favs)} items | OK: Open | YELLOW: Remove | Red: Back")
        else:
            self["status"].setText(
                "No favorites added yet. Press YELLOW on any movie/show to add it.")

    def on_ok(self):
        if not self.grid_items or self.current_index >= len(self.grid_items):
            return
        item = self.grid_items[self.current_index]
        prov = item.get("provider")
        if prov:
            try:
                scraper.set_provider(prov)
            except Exception:
                pass
        if item.get("type") == "series" or item.get("is_series"):
            self.session.open(_get_episode_screen_class(), item)
        else:
            self.session.open(ItemDetailScreen, item)


class FavoritesListScreen(ItemListScreen):
    """List layout screen for browsing and managing all favorite items."""

    def __init__(self, session):
        self.is_favorites_view = True
        ItemListScreen.__init__(self, session, "⭐ Favorites (المفضلة)", "")

    def load_items(self):
        self.load_favorites()

    def load_favorites(self):
        favs = get_favorites()
        menu_items = []
        for i in favs:
            menu_items.append(build_list_item(
                f"{i.get('title', '')} [{i.get('year', '')}]", i, 0xFFFFFF, 560, is_fav=True
            ))
        self["menu"].setList(menu_items)
        self.update_selected_item()
        if favs:
            self["status"].setText(
                f"Favorites: {len(favs)} items | OK: Open | YELLOW: Remove | Red: Back")
        else:
            self["status"].setText(
                "No favorites added yet. Press YELLOW on any movie/show to add it.")

    def open_detail(self):
        sel = self["menu"].getCurrent()
        if not sel or not isinstance(sel[0][1], dict):
            return
        item = sel[0][1]
        prov = item.get("provider")
        if prov:
            try:
                scraper.set_provider(prov)
            except Exception:
                pass
        if item.get("type") == "series" or item.get("is_series"):
            self.session.open(_get_episode_screen_class(), item)
        else:
            self.session.open(ItemDetailScreen, item)


def build_action_item(title, action_type, data):
    color = 0x00FFFF if action_type == "watch" else 0x15DBD4
    res = [(action_type, data), (eListboxPythonMultiContent.TYPE_TEXT, scale_coord(10), 0,
                                 scale_coord(370), scale_coord(50), 0, RT_HALIGN_LEFT | RT_VALIGN_CENTER, title, color, 0xFFFFFF)]
    return res


def build_list_item(title, item, color, text_width=900, is_fav=False):
    res = [
        ("movie", item) if not isinstance(item, dict) or item.get(
            "type") != "pagination" else ("pagination", item)
    ]
    w = (text_width - 50) if is_fav else text_width
    res.append((eListboxPythonMultiContent.TYPE_TEXT, scale_coord(10), 0, scale_coord(w), scale_coord(50),
               0, RT_HALIGN_LEFT | RT_VALIGN_CENTER, title, color, 0xFFFFFF))
    if is_fav:
        pix = get_fav_heart_pixmap()
        if pix:
            res.append(
                (eListboxPythonMultiContent.TYPE_PIXMAP_ALPHABLEND, scale_coord(545), scale_coord(5), scale_coord(40), scale_coord(40), pix))
    return res


def build_match_item(item, cached_logos=None):
    if not isinstance(item, dict):
        return [("match", item), (eListboxPythonMultiContent.TYPE_TEXT, scale_coord(40), scale_coord(45), scale_coord(1520), scale_coord(50), 0, RT_HALIGN_CENTER | RT_VALIGN_CENTER, str(item), 0xFFFFFF, 0xFFFFFF)]

    cached_logos = cached_logos or {}
    tm1 = item.get("team1") or ""
    tm2 = item.get("team2") or ""
    orig_title = item.get("original_title") or item.get("title") or ""

    if (not tm1 or not tm2) and " ضد " in orig_title:
        parts = orig_title.split(" ضد ", 1)
        tm1 = tm1 or parts[0].strip()
        tm2 = tm2 or parts[1].strip()

    if not tm1 and not tm2:
        tm1 = orig_title

    score = item.get("score") or ""
    match_time = item.get("match_time") or item.get("year") or ""
    status = item.get("status") or ""
    is_live = item.get("is_live", False)
    is_finished = item.get("is_finished", False)

    # Center Score or Time
    center_text = score if (score and score != "-") else (match_time or "VS")

    # Status Badge Text and Color
    if is_live:
        badge_text = "مباشر"
        badge_color = 0xFF3333
        badge_color_sel = 0xFF5555
    elif is_finished:
        badge_text = "انتهت"
        badge_color = 0x888888
        badge_color_sel = 0xAAAAAA
    else:
        badge_text = status or (
            match_time if center_text != match_time else "لم تبدأ")
        badge_color = 0x00BFFF
        badge_color_sel = 0x15DBD4

    league = item.get("league") or ""
    comm = item.get("commentator") or ""
    ch = item.get("channel") or ""

    league_str = f"🏆 {league}" if league else ""
    comm_str = f"🎤 {comm}" if comm else ""
    ch_str = f"{ch} 📺" if ch else ""

    res = [("match", item)]

    # Check for team logo pixmaps
    logo1_pix = cached_logos.get(
        item.get("logo1")) or cached_logos.get(item.get("cached_logo1"))
    logo2_pix = cached_logos.get(
        item.get("logo2")) or cached_logos.get(item.get("cached_logo2"))

    # Team 1 (Left)
    if logo1_pix:
        res.append(
            (eListboxPythonMultiContent.TYPE_PIXMAP_ALPHABLEND, scale_coord(42), scale_coord(10), scale_coord(68), scale_coord(68), logo1_pix))
        res.append((eListboxPythonMultiContent.TYPE_TEXT, scale_coord(120), scale_coord(16), scale_coord(400), scale_coord(52),
                   0, RT_HALIGN_LEFT | RT_VALIGN_CENTER, tm1, 0xFFFFFF, 0xFFFFFF))
    else:
        res.append((eListboxPythonMultiContent.TYPE_TEXT, scale_coord(45), scale_coord(16), scale_coord(475), scale_coord(52),
                   0, RT_HALIGN_LEFT | RT_VALIGN_CENTER, tm1, 0xFFFFFF, 0xFFFFFF))

    # Center: Score / Time (Font 1 = 34px)
    res.append((eListboxPythonMultiContent.TYPE_TEXT, scale_coord(530), scale_coord(10), scale_coord(540), scale_coord(44), 1,
               RT_HALIGN_CENTER | RT_VALIGN_CENTER, center_text, 0xFFD700, 0xFFFF00))

    # Center: Status Badge (Font 3 = 20px)
    res.append((eListboxPythonMultiContent.TYPE_TEXT, scale_coord(530), scale_coord(54), scale_coord(540), scale_coord(28), 3, RT_HALIGN_CENTER |
               RT_VALIGN_CENTER, f"[ {badge_text} ]", badge_color, badge_color_sel))

    # Team 2 (Right)
    if logo2_pix:
        res.append((eListboxPythonMultiContent.TYPE_TEXT, scale_coord(1080), scale_coord(16), scale_coord(400), scale_coord(52),
                   0, RT_HALIGN_RIGHT | RT_VALIGN_CENTER, tm2, 0xFFFFFF, 0xFFFFFF))
        res.append((eListboxPythonMultiContent.TYPE_PIXMAP_ALPHABLEND,
                   scale_coord(1490), scale_coord(10), scale_coord(68), scale_coord(68), logo2_pix))
    else:
        res.append((eListboxPythonMultiContent.TYPE_TEXT, scale_coord(1078), scale_coord(16), scale_coord(475), scale_coord(52),
                   0, RT_HALIGN_RIGHT | RT_VALIGN_CENTER, tm2, 0xFFFFFF, 0xFFFFFF))

    # Bottom Row: (Font 2 = 22px)
    # League (Left)
    if league_str:
        res.append((eListboxPythonMultiContent.TYPE_TEXT, scale_coord(45), scale_coord(94), scale_coord(480), scale_coord(36), 2,
                   RT_HALIGN_LEFT | RT_VALIGN_CENTER, league_str, 0x999999, 0x15DBD4))
    # Commentator (Center)
    if comm_str:
        res.append((eListboxPythonMultiContent.TYPE_TEXT, scale_coord(530), scale_coord(94), scale_coord(540), scale_coord(36), 2,
                   RT_HALIGN_CENTER | RT_VALIGN_CENTER, comm_str, 0x999999, 0xFFD700))
    # Channel (Right)
    if ch_str:
        res.append((eListboxPythonMultiContent.TYPE_TEXT, scale_coord(1075), scale_coord(94), scale_coord(480), scale_coord(36),
                   2, RT_HALIGN_RIGHT | RT_VALIGN_CENTER, ch_str, 0x999999, 0x15DBD4))

    # Subtle divider at bottom when unselected
    res.append((eListboxPythonMultiContent.TYPE_TEXT, scale_coord(40), scale_coord(138),
               scale_coord(1520), scale_coord(1), 0, 0, "", 0, 0, 0x222634, 0x00000000))

    return res


class ColoredMenuList(MenuList):
    def __init__(self, list, item_height=50, use_sel_pixmap=True, sel_pixmap_path=None):
        MenuList.__init__(self, list, False, eListboxPythonMultiContent)
        self.l.setFont(0, gFont("Regular", scale_coord(26)))
        self.l.setFont(1, gFont("Regular", scale_coord(34)))
        self.l.setFont(2, gFont("Regular", scale_coord(22)))
        self.l.setFont(3, gFont("Regular", scale_coord(20)))
        self.l.setItemHeight(scale_coord(item_height))
        self.use_sel_pixmap = use_sel_pixmap
        self.sel_pixmap_path = get_sel_pixmap_path(sel_pixmap_path or SEL_PIXMAP_PATH)

    def postWidgetCreate(self, instance):
        MenuList.postWidgetCreate(self, instance)
        sel_path = get_sel_pixmap_path(self.sel_pixmap_path or SEL_PIXMAP_PATH)
        if self.use_sel_pixmap and os.path.exists(sel_path):
            try:
                sel_pix = LoadPixmap(sel_path)
                if sel_pix and hasattr(instance, "setSelectionPixmap"):
                    instance.setSelectionPixmap(sel_pix)
            except Exception:
                pass


def generate_live_events_skin():
    glow_hex = get_glow_hex()
    bg_pix = get_background_pixmap()
    sel_pix = get_sel_pixmap_path(SEL_MATCH_PIXMAP_PATH) if os.path.exists(
        SEL_MATCH_PIXMAP_PATH) else get_sel_pixmap_path(SEL_PIXMAP_PATH)
    skin = '<screen name="LiveEventsScreen" position="center,center" size="1920,1080" title="Live Events" backgroundColor="#101015" flags="wfNoBorder">\n'
    if bg_pix:
        skin += f'<ePixmap position="0,0" size="1920,1080" zPosition="-1" pixmap="{bg_pix}" alphatest="off" />\n'
    skin += f'<eLabel position="0,0" size="1920,4" backgroundColor="{glow_hex}" zPosition="10" />\n'
    skin += f'<widget name="provider_name" position="80,18" size="700,32" font="Regular;24" foregroundColor="{glow_hex}" transparent="1" zPosition="5" />\n'
    skin += f'<widget name="clock" position="1580,20" size="260,36" font="Regular; 30" foregroundColor="{glow_hex}" transparent="1" />\n'
    skin += f'<widget name="header" position="80,55" size="1260,60" font="Regular;42" foregroundColor="{glow_hex}" transparent="1" />\n'
    skin += '<widget name="day_tab" position="1350,60" size="300,40" font="Regular;26" foregroundColor="#FFD700" halign="right" transparent="1" />\n'
    skin += f'<widget name="menu" position="160,130" size="1600,840" font="Regular;28" itemHeight="140" enableWrapAround="1" transparent="1" scrollbarMode="showNever" zPosition="2" selectionPixmap="{sel_pix}" />\n'
    skin += '<eLabel position="1768,130" size="6,840" zPosition="2" backgroundColor="#2b2626" cornerRadius="3" />\n'
    skin += f'<widget name="scrollbar_thumb" position="1768,130" size="6,120" backgroundColor="{glow_hex}" zPosition="3" transparent="0" cornerRadius="3" />\n'
    # Bottom Buttons in LukaTV Style: Red, Green, Yellow
    skin += render_lukatv_button("key_red", "#e53935", 160, 1005, 250, 50, "Regular;24")
    skin += render_lukatv_button("key_green", "#43a047", 430, 1005, 250, 50, "Regular;24")
    skin += render_lukatv_button("key_yellow", "#fdd835", 700, 1005, 250, 50, "Regular;24")
    skin += '<widget name="status" position="970,1005" size="790,44" font="Regular;22" foregroundColor="#888888" halign="right" valign="center" transparent="1" zPosition="3" />\n'
    skin += '</screen>'
    return get_adapted_skin(skin)


class LiveEventsScreen(Screen):
    def __init__(self, session, cat_title, cat_url):
        self.skin = generate_live_events_skin()
        Screen.__init__(self, session)
        self.session = session
        self.cat_title = cat_title
        self.cat_url = cat_url
        self.matches_list = []
        self.cached_logos = {}
        self.is_active = True

        self["header"] = Label(cat_title)
        self["provider_name"] = Label(
            f"Provider: {get_active_provider_title()}")
        self["clock"] = Label("")
        self["day_tab"] = Label("")
        self["status"] = Label("جاري تحميل المباريات...")
        self["key_red"] = Label("رجوع")
        self["key_green"] = Label("تحديث")
        self["key_yellow"] = Label("تغيير اليوم")
        self["scrollbar_thumb"] = Label()

        self["menu"] = ColoredMenuList(
            [], item_height=140, use_sel_pixmap=True, sel_pixmap_path=SEL_MATCH_PIXMAP_PATH
        )
        self["menu"].onSelectionChanged.append(self.on_selection_changed)

        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions",
                "DirectionActions", "ChannelSelectBaseActions"],
            {
                "ok": self.open_match_detail,
                "cancel": self.close,
                "red": self.close,
                "green": self.load_matches,
                "yellow": self.toggle_day,
                "nextBouquet": lambda: self.move_page(6),
                "prevBouquet": lambda: self.move_page(-6),
            },
            -1,
        )

        self.clock_timer = eTimer()
        self.clock_timer.callback.append(self.update_clock)
        self.clock_timer.start(1000)

        self.onLayoutFinish.append(self.load_matches)

    def close(self, *args, **kwargs):
        self.is_active = False
        if hasattr(self, "clock_timer"):
            self.clock_timer.stop()
        Screen.close(self, *args, **kwargs)

    def update_clock(self):
        now = datetime.now()
        self["clock"].setText(now.strftime("%H:%M:%S"))

    def move_page(self, delta):
        cur = self["menu"].l.getCurrentSelectionIndex()
        total = len(self.matches_list)
        if total == 0:
            return
        nxt = max(0, min(total - 1, cur + delta))
        self["menu"].moveToIndex(nxt)

    def toggle_day(self):
        u = self.cat_url.lower()
        if "today" in u:
            new_u = self.cat_url.replace(
                "today", "tomorrow").replace("اليوم", "الغد")
            new_t = self.cat_title.replace(
                "اليوم", "الغد").replace("Today", "Tomorrow")
        elif "tomorrow" in u:
            new_u = self.cat_url.replace(
                "tomorrow", "yesterday").replace("الغد", "الأمس")
            new_t = self.cat_title.replace(
                "الغد", "الأمس").replace("Tomorrow", "Yesterday")
        elif "yesterday" in u:
            new_u = self.cat_url.replace(
                "yesterday", "today").replace("الأمس", "اليوم")
            new_t = self.cat_title.replace(
                "الأمس", "اليوم").replace("Yesterday", "Today")
        else:
            return

        self.cat_url = new_u
        self.cat_title = new_t
        self["header"].setText(self.cat_title)
        self.load_matches()

    def load_matches(self):
        self["status"].setText("جاري جلب جدول المباريات...")
        self.update_day_tab()
        threading.Thread(target=self._worker, daemon=True).start()

    def update_day_tab(self):
        u = self.cat_url.lower()
        if "yesterday" in u or "الأمس" in self.cat_title:
            self["day_tab"].setText("◀ مباريات الأمس")
        elif "tomorrow" in u or "الغد" in self.cat_title:
            self["day_tab"].setText("مباريات الغد ▶")
        else:
            self["day_tab"].setText("● مباريات اليوم")

    def _worker(self):
        try:
            items = scraper.get_items_list(self.cat_url)
        except Exception as e:
            write_log(f"LiveEventsScreen fetch error: {e}")
            items = []
        if self.is_active:
            reactor.callFromThread(self._update_ui, items)

    def _update_ui(self, items):
        self.matches_list = items
        menu_items = [build_match_item(it, self.cached_logos) for it in items]
        self["menu"].l.setList(menu_items)
        if items:
            self["status"].setText(
                f"إجمالي المباريات: {len(items)} | اضغط OK للمشاهدة")
            self.download_logos(items)
        else:
            self["status"].setText("لا توجد مباريات مجدولة حالياً")
        self.update_scrollbar()

    def _refresh_list_ui(self):
        if not self.is_active or not self.matches_list:
            return
        cur_idx = self["menu"].l.getCurrentSelectionIndex()
        menu_items = [build_match_item(it, self.cached_logos)
                      for it in self.matches_list]
        self["menu"].l.setList(menu_items)
        self["menu"].moveToIndex(cur_idx)

    def download_logos(self, items):
        def _dl():
            updated = False
            for it in items:
                if not isinstance(it, dict):
                    continue
                for lkey in ("logo1", "logo2"):
                    lurl = it.get(lkey)
                    if lurl and lurl.startswith("http") and lurl not in self.cached_logos:
                        h = hashlib.md5(lurl.encode("utf-8")).hexdigest()[:12]
                        lpath = os.path.join(POSTER_CACHE_DIR, f"logo_{h}.png")
                        if not os.path.exists(lpath) or os.path.getsize(lpath) < 100:
                            try:
                                r = requests.get(
                                    lurl, headers={"User-Agent": get_current_user_agent()}, timeout=4)
                                if r.status_code == 200 and len(r.content) > 100:
                                    scaled = scale_team_logo(
                                        r.content, target_size=(scale_coord(68), scale_coord(68)))
                                    with open(lpath, "wb") as f:
                                        f.write(scaled)
                            except Exception:
                                pass
                        if os.path.exists(lpath) and os.path.getsize(lpath) > 100:
                            try:
                                pix = LoadPixmap(lpath)
                                if pix:
                                    self.cached_logos[lurl] = pix
                                    updated = True
                            except Exception:
                                pass
            if updated and self.is_active:
                reactor.callFromThread(self._refresh_list_ui)
        threading.Thread(target=_dl, daemon=True).start()

    def on_selection_changed(self):
        self.update_scrollbar()
        sel = self["menu"].getCurrent()
        if sel and isinstance(sel[0][1], dict):
            idx = self["menu"].l.getCurrentSelectionIndex() + 1
            total = len(self.matches_list)
            self["status"].setText(
                f"مباراة {idx} من {total} | اضغط OK لمشاهدة البث المباشر")

    def update_scrollbar(self):
        if not self.get("scrollbar_thumb") or not getattr(self["scrollbar_thumb"], "instance", None):
            return
        total = len(self.matches_list)
        visible = 6
        if total <= visible:
            self["scrollbar_thumb"].hide()
        else:
            self["scrollbar_thumb"].show()
            track_h = scale_coord(840)
            thumb_height = max(scale_coord(40), int(
                track_h * (visible / float(total))))
            scroll_range = track_h - thumb_height
            idx = self["menu"].l.getCurrentSelectionIndex()
            percent = float(idx) / float(total - 1) if total > 1 else 0
            thumb_x = scale_coord(1768)
            thumb_y = scale_coord(130) + int(percent * scroll_range)
            self["scrollbar_thumb"].instance.move(ePoint(thumb_x, thumb_y))
            self["scrollbar_thumb"].instance.resize(
                eSize(scale_coord(6), thumb_height))

    def open_match_detail(self):
        sel = self["menu"].getCurrent()
        if sel:
            item = sel[0][1]
            if isinstance(item, dict):
                if item.get("type") == "pagination":
                    self.cat_url = item["url"]
                    self.load_matches()
                else:
                    self.session.open(ItemDetailScreen, item)

# ==============================================================================
# DETAIL SCREEN & PLAYER
# ==============================================================================


def generate_detail_skin():
    glow_hex = get_glow_hex()
    bg_pix = get_background_pixmap()
    sel_qualities_pix = get_sel_pixmap_path(SEL_QUALITIES_PIXMAP_PATH) if os.path.exists(
        SEL_QUALITIES_PIXMAP_PATH) else get_sel_pixmap_path(SEL_PIXMAP_PATH)
    skin = '<screen name="ItemDetailScreen" position="center,center" size="1920,1080" title="Details" backgroundColor="#101015" flags="wfNoBorder">\n'
    if bg_pix:
        skin += f'<ePixmap position="0,0" size="1920,1080" zPosition="-3" pixmap="{bg_pix}" alphatest="off" />\n'
    skin += f'<eLabel position="0,0" size="1920,4" backgroundColor="{glow_hex}" zPosition="10" />\n'
    skin += '<widget name="backdrop" position="0,0" size="1920,600" alphatest="off" zPosition="-2" />\n'
    skin += f'<widget name="provider_name" position="80,20" size="700,36" font="Regular;26" foregroundColor="{glow_hex}" transparent="1" zPosition="5" />\n'
    skin += f'<widget name="clock" position="1580,20" size="260,36" font="Regular;30" foregroundColor="{glow_hex}" halign="right" transparent="1" zPosition="5" />\n'
    skin += '<eLabel position="78,338" size="304,454" backgroundColor="#151722" cornerRadius="10" zPosition="0" />\n'
    skin += '<widget name="poster" position="80,340" size="300,450" alphatest="blend" zPosition="2" />\n'
    skin += f'<widget name="fav_icon" position="330,350" size="40,40" pixmap="{FAV_HEART_PATH}" alphatest="blend" zPosition="5" />\n'

    # Left Column: Options / Server list (fits 6 items x 50px = 300px)
    skin += '<widget name="options_title" position="420,605" size="410,38" font="Regular;28" foregroundColor="#FFFFFF" transparent="1" zPosition="2" />\n'
    skin += '<eLabel position="412,648" size="424,314" zPosition="1" cornerRadius="10" backgroundColor="#1e1e26" />\n'
    skin += f'<widget name="qualities_menu" position="420,655" size="390,300" transparent="0" backgroundColor="#1e1e26" scrollbarMode="showNever" zPosition="2" selectionPixmap="{sel_qualities_pix}" />\n'
    skin += '<eLabel position="818,655" size="6,300" zPosition="2" backgroundColor="#353545" cornerRadius="3" />\n'
    skin += f'<widget name="scrollbar_thumb" position="818,655" size="6,50" backgroundColor="{glow_hex}" zPosition="3" transparent="0" cornerRadius="3" />\n'

    # Right Column: Title below backdrop, Meta below title, Plot below meta
    skin += '<widget name="title" position="850,605" size="990,46" font="Regular;36" foregroundColor="#FFFFFF" transparent="1" zPosition="2" halign="right" />\n'
    skin += '<widget name="meta" position="850,658" size="990,65" font="Regular;24" foregroundColor="#00E5FF" transparent="1" halign="right" />\n'
    skin += '<widget name="plot" position="850,730" size="990,230" font="Regular;22" foregroundColor="#DDDDDD" transparent="1" halign="right" />\n'

    # Bottom Buttons in LukaTV Style: Red, Green, Yellow, Blue
    skin += render_lukatv_button("key_red", "#e53935", 80, 1005, 250, 50, "Regular;24")
    skin += render_lukatv_button("key_green", "#43a047", 350, 1005, 250, 50, "Regular;24")
    skin += render_lukatv_button("key_yellow", "#fdd835", 620, 1005, 250, 50, "Regular;24")
    skin += render_lukatv_button("key_blue", "#1e88e5", 890, 1005, 250, 50, "Regular;24")
    skin += '<widget name="status" position="1160,1005" size="680,44" font="Regular;22" foregroundColor="#888888" halign="right" valign="center" transparent="1" zPosition="3" />\n'
    skin += '</screen>'
    return get_adapted_skin(skin)


def generate_match_detail_skin():
    glow_hex = get_glow_hex()
    bg_pix = get_background_pixmap()
    skin = '<screen name="ItemDetailScreen" position="center,center" size="1920,1080" title="Match Details" backgroundColor="#101015" flags="wfNoBorder">\n'
    if bg_pix:
        skin += f'<ePixmap position="0,0" size="1920,1080" zPosition="-3" pixmap="{bg_pix}" alphatest="off" />\n'
    skin += f'<eLabel position="0,0" size="1920,4" backgroundColor="{glow_hex}" zPosition="10" />\n'
    skin += f'<widget name="provider_name" position="80,20" size="650,36" font="Regular;26" foregroundColor="{glow_hex}" transparent="1" zPosition="5" />\n'
    skin += f'<widget name="title" position="740,20" size="780,45" font="Regular;34" foregroundColor="{glow_hex}" transparent="1" halign="right" />\n'
    skin += f'<widget name="clock" position="1580,20" size="260,36" font="Regular;30" foregroundColor="{glow_hex}" halign="right" transparent="1" />\n'

    # Center Scoreboard Card (instead of backdrop)
    skin += f'<eLabel position="158,83" size="1604,344" zPosition="0" cornerRadius="18" backgroundColor="{glow_hex}" />\n'
    skin += '<eLabel position="160,85" size="1600,340" zPosition="1" cornerRadius="16" backgroundColor="#1e2230" />\n'
    skin += f'<eLabel position="160,85" size="8,340" zPosition="2" backgroundColor="{glow_hex}" cornerRadius="4" />\n'

    # Team 1 (Left)
    skin += '<widget name="team1_logo" position="200,115" size="140,140" zPosition="3" alphatest="blend" />\n'
    skin += '<widget name="team1_name" position="365,155" size="430,60" font="Regular;36" foregroundColor="#FFFFFF" transparent="1" zPosition="3" halign="left" />\n'

    # Center: Score & Status
    skin += '<widget name="score" position="800,110" size="320,85" font="Regular;64" foregroundColor="#FFD700" transparent="1" zPosition="3" halign="center" />\n'
    skin += '<widget name="match_status" position="810,210" size="300,40" font="Regular;26" foregroundColor="#00E676" transparent="1" zPosition="3" halign="center" />\n'

    # Team 2 (Right)
    skin += '<widget name="team2_name" position="1125,155" size="430,60" font="Regular;36" foregroundColor="#FFFFFF" transparent="1" zPosition="3" halign="right" />\n'
    skin += '<widget name="team2_logo" position="1580,115" size="140,140" zPosition="3" alphatest="blend" />\n'

    # Scoreboard Horizontal Divider
    skin += '<eLabel position="180,275" size="1560,2" zPosition="2" backgroundColor="#33394e" />\n'

    # Footer info in Scoreboard
    skin += '<widget name="match_league" position="200,295" size="480,45" font="Regular;26" foregroundColor="#15DBD4" transparent="1" zPosition="3" halign="left" />\n'
    skin += '<widget name="match_comm" position="720,295" size="480,45" font="Regular;26" foregroundColor="#FFFFFF" transparent="1" zPosition="3" halign="center" />\n'
    skin += '<widget name="match_channel" position="1240,295" size="480,45" font="Regular;26" foregroundColor="#15DBD4" transparent="1" zPosition="3" halign="right" />\n'

    # Streaming Servers Section
    skin += '<eLabel text="سيرفرات البث المباشر والقنوات المتاحة (Live Streams):" position="160,450" size="900,40" font="Regular;28" foregroundColor="#FFFFFF" transparent="1" />\n'
    skin += '<eLabel position="160,495" size="1600,480" zPosition="1" cornerRadius="12" backgroundColor="#1a1d26" />\n'
    skin += '<widget name="qualities_menu" position="180,505" size="1540,460" font="Regular;28" itemHeight="55" transparent="1" scrollbarMode="showNever" zPosition="2" />\n'
    skin += '<eLabel position="1740,505" size="6,460" zPosition="2" backgroundColor="#353545" cornerRadius="3" />\n'
    skin += f'<widget name="scrollbar_thumb" position="1740,505" size="6,80" backgroundColor="{glow_hex}" zPosition="3" transparent="0" cornerRadius="3" />\n'

    # Bottom Buttons in LukaTV Style: Red, Green, Yellow, Blue
    skin += render_lukatv_button("key_red", "#e53935", 160, 1005, 250, 50, "Regular;24")
    skin += render_lukatv_button("key_green", "#43a047", 430, 1005, 250, 50, "Regular;24")
    skin += render_lukatv_button("key_yellow", "#fdd835", 700, 1005, 250, 50, "Regular;24")
    skin += render_lukatv_button("key_blue", "#1e88e5", 970, 1005, 250, 50, "Regular;24")
    skin += '<widget name="status" position="1240,1005" size="520,44" font="Regular;22" foregroundColor="#888888" halign="right" valign="center" transparent="1" zPosition="3" />\n'

    # Dummy widgets
    skin += '<widget name="fav_icon" position="0,0" size="1,1" transparent="1" zPosition="-10" />\n'
    skin += '<widget name="backdrop" position="0,0" size="1,1" transparent="1" zPosition="-10" />\n'
    skin += '<widget name="poster" position="0,0" size="1,1" transparent="1" zPosition="-10" />\n'
    skin += '<widget name="meta" position="0,0" size="1,1" transparent="1" zPosition="-10" />\n'
    skin += '<widget name="plot" position="0,0" size="1,1" transparent="1" zPosition="-10" />\n'
    skin += '</screen>'
    return get_adapted_skin(skin)


class ItemDetailScreen(Screen):
    def __init__(self, session, movie_brief):
        self.movie_brief = movie_brief
        self.is_match = bool(
            movie_brief.get("is_match")
            or is_live_matches_category(movie_brief.get("title"), movie_brief.get("url"))
        )
        if self.is_match:
            self.skin = generate_match_detail_skin()
        else:
            self.skin = generate_detail_skin()
        Screen.__init__(self, session)
        self.session = session
        self.movie_details = None
        self.downloaded_sub_path = None

        self["provider_name"] = Label(
            f"Provider: {get_active_provider_title()}")
        self["options_title"] = Label("Available Options:")
        self["title"] = Label(scraper.clean_title(
            movie_brief.get("title", "")))
        self["poster"] = Pixmap()
        self["fav_icon"] = Pixmap()
        self["fav_icon"].hide()
        self["backdrop"] = Pixmap()
        self["meta"] = Label("Loading...")
        self["plot"] = Label("...")
        self["status"] = Label("Loading sources...")
        self["key_red"] = Label("Back")
        self["key_green"] = Label("Select")
        self["key_yellow"] = Label("Watch / Download")
        self["key_blue"] = Label("Downloads")
        self["clock"] = Label("")
        self.all_menu_items = []
        self.filter_mode = "all"
        sel_path = get_sel_pixmap_path(SEL_MATCH_PIXMAP_PATH if self.is_match else SEL_QUALITIES_PIXMAP_PATH)
        self["qualities_menu"] = ColoredMenuList(
            [], item_height=50 if not self.is_match else 55, use_sel_pixmap=True, sel_pixmap_path=sel_path)
        self["scrollbar_thumb"] = Label()
        self["qualities_menu"].onSelectionChanged.append(self.update_scrollbar)

        self.clock_timer = eTimer()
        self.clock_timer.callback.append(self.update_clock)
        self.clock_timer.start(1000)

        # Match scoreboard widgets
        if self.is_match:
            self["team1_name"] = Label("")
            self["team2_name"] = Label("")
            self["team1_logo"] = Pixmap()
            self["team2_logo"] = Pixmap()
            self["score"] = Label("")
            self["match_status"] = Label("")
            self["match_league"] = Label("")
            self["match_comm"] = Label("")
            self["match_channel"] = Label("")

        self.picload = ePicLoad()
        self.picload.PictureData.get().append(self.show_poster_callback)
        self.local_poster_path = None
        self.player_poster_path = None

        self.picload_bg = ePicLoad()
        self.picload_bg.PictureData.get().append(self.show_bg_callback)

        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions", "EPGSelectActions", "HelpActions", "InfobarSubtitleActions", "MenuActions"], {
                "ok": self.execute_action,
                "cancel": self.close,
                "red": self.close,
                "green": self.execute_action,
                "yellow": self.toggle_filter_mode,
                "blue": self.open_downloader,
                "info": self.toggle_fav_action,
                "subtitles": self.open_subtitles_search,
                "subtitleSelection": self.open_subtitles_search,
                "menu": self.open_subtitles_search,
            }, -1)

        self.onLayoutFinish.extend((self.load_movie_info, self.set_rtl))

    def update_clock(self):
        if "clock" in self:
            now = datetime.now()
            self["clock"].setText(now.strftime("%H:%M:%S"))

    def close(self, *args, **kwargs):
        if hasattr(self, "clock_timer"):
            self.clock_timer.stop()
        Screen.close(self, *args, **kwargs)

    def open_downloader(self):
        self.session.open(DownloaderScreen)

    def toggle_fav_action(self):
        new_state = toggle_favorite(
            self.movie_brief, provider=scraper.current_provider)
        if "fav_icon" in self and getattr(self["fav_icon"], "instance", None):
            if new_state:
                self["fav_icon"].show()
            else:
                self["fav_icon"].hide()
        msg = "Added to Favorites" if new_state else "Removed from Favorites"
        self["status"].setText(msg)

    def open_providers_info(self):
        self.session.open(ProvidersInfoScreen)

    def open_subtitles_search(self):
        title = self.movie_brief.get("original_title") or self.movie_brief.get("title", "")
        series_name = self.movie_brief.get("series_title") or self.movie_brief.get("title", "")
        is_series = self.movie_brief.get("type") == "episode" or bool(self.movie_brief.get("series_title"))
        m_type = "tv" if is_series else "movie"
        try:
            from .subtitles import MyStreamerSubdlSearchScreen
            api_key = read_subdl_api_key()
            if not api_key:
                from Screens.MessageBox import MessageBox
                self.session.open(
                    MessageBox,
                    "No SubDL API Key found!\n\nPlease insert your SubDL API key alone in:\n"
                    "1. File: mystreamer_subdl_api.txt (in plugin folder)\n"
                    "2. File: /etc/enigma2/mystreamer/mystreamer_subdl_api.txt\n"
                    "OR in Plugin Settings -> SubDL API Key",
                    MessageBox.TYPE_WARNING,
                    timeout=8
                )
                return
            self.session.openWithCallback(
                self.on_subtitles_downloaded,
                MyStreamerSubdlSearchScreen,
                title,
                api_key,
                media_type=m_type,
                season_num=self.movie_brief.get("season_num") or self.movie_brief.get("season"),
                episode_num=self.movie_brief.get("episode_num") or self.movie_brief.get("episode"),
                series_name=series_name
            )
        except Exception as e:
            write_log(f"SubDL search open error: {e}")

    def on_subtitles_downloaded(self, path=None):
        if path and os.path.exists(path):
            self.downloaded_sub_path = path
            self["status"].setText("Subtitles saved: /tmp/mystreamer_sub.srt")

    def toggle_filter_mode(self):
        if not hasattr(self, "all_menu_items") or not self.all_menu_items:
            return
        has_watch = any(it[0][0] == "watch" for it in self.all_menu_items)
        has_dl = any(it[0][0] == "download" for it in self.all_menu_items)

        if not has_dl and not has_watch:
            return
        if not has_dl:
            self.filter_mode = "watch"
        elif not has_watch:
            self.filter_mode = "download"
        else:
            if self.filter_mode == "watch":
                self.filter_mode = "download"
            elif self.filter_mode == "download":
                self.filter_mode = "all"
            else:
                self.filter_mode = "watch"

        self._apply_filter()

    def _apply_filter(self):
        if not hasattr(self, "all_menu_items"):
            return
        if self.filter_mode == "watch":
            filtered = [
                it for it in self.all_menu_items if it[0][0] in ("watch", "subtitles")]
            lbl = "Show: Watch"
            title_suffix = " (Watch)"
        elif self.filter_mode == "download":
            filtered = [
                it for it in self.all_menu_items if it[0][0] in ("download", "subtitles")]
            lbl = "Show: Download"
            title_suffix = " (Download)"
        else:
            filtered = list(self.all_menu_items)
            lbl = "Show: All"
            title_suffix = " (All)"

        self["key_yellow"].setText(f"{lbl} (Yellow)")
        if "options_title" in self:
            self["options_title"].setText(f"Available Options{title_suffix}:")
        self["qualities_menu"].setList(filtered)
        self.update_scrollbar()
        if not filtered:
            self["status"].setText(f"No {self.filter_mode} options available.")

    def set_rtl(self):
        for name in ("meta", "plot"):
            if name in self:
                set_label_wrap(self[name], True)
                set_label_align(self[name], RT_HALIGN_RIGHT)
        if "title" in self:
            set_label_align(self["title"], RT_HALIGN_RIGHT)

    def load_movie_info(self):
        write_log(f"Loading details for: {self.movie_brief.get('title', '')}")
        if self.is_match:
            tm1 = self.movie_brief.get("team1") or ""
            tm2 = self.movie_brief.get("team2") or ""
            orig_title = self.movie_brief.get(
                "original_title") or self.movie_brief.get("title") or ""
            if (not tm1 or not tm2) and " ضد " in orig_title:
                parts = orig_title.split(" ضد ", 1)
                tm1 = tm1 or parts[0].strip()
                tm2 = tm2 or parts[1].strip()
            if not tm1 and not tm2:
                tm1 = orig_title

            self["team1_name"].setText(tm1)
            self["team2_name"].setText(tm2)

            score = self.movie_brief.get("score") or ""
            match_time = self.movie_brief.get(
                "match_time") or self.movie_brief.get("year") or ""
            center_text = score if (
                score and score != "-") else (match_time or "VS")
            self["score"].setText(center_text)

            is_live = self.movie_brief.get("is_live", False)
            is_finished = self.movie_brief.get("is_finished", False)
            if is_live:
                self["match_status"].setText("[ ● مباشر ]")
            elif is_finished:
                self["match_status"].setText("[ انتهت ]")
            else:
                self["match_status"].setText("[ لم تبدأ ]")

            league = self.movie_brief.get("league") or ""
            comm = self.movie_brief.get("commentator") or ""
            ch = self.movie_brief.get("channel") or ""
            self["match_league"].setText(f"🏆 {league}" if league else "")
            self["match_comm"].setText(f"🎤 {comm}" if comm else "")
            self["match_channel"].setText(f"{ch} 📺" if ch else "")

            for lkey, widget_name in (("logo1", "team1_logo"), ("logo2", "team2_logo")):
                lurl = self.movie_brief.get(lkey)
                if lurl and lurl.startswith("http"):
                    h = hashlib.md5(lurl.encode("utf-8")).hexdigest()[:12]
                    lpath = os.path.join(POSTER_CACHE_DIR, f"logo_big_{h}.png")
                    if os.path.exists(lpath) and os.path.getsize(lpath) > 100:
                        pix = LoadPixmap(lpath)
                        if pix and getattr(self[widget_name], "instance", None):
                            self[widget_name].instance.setPixmap(pix)
                    else:
                        threading.Thread(target=self.download_detail_logo, args=(
                            lurl, lpath, widget_name), daemon=True).start()
        else:
            cached_poster = self.movie_brief.get("cached_poster")
            if cached_poster and os.path.exists(cached_poster) and os.path.getsize(cached_poster) > 1000:
                self.local_poster_path = cached_poster
                self._decode_poster(cached_poster)

            raw_ident = self.movie_brief.get(
                "url") or self.movie_brief.get("title", "")
            item_hash = hashlib.md5(raw_ident.encode("utf-8")).hexdigest()[:16]
            cached_bg = os.path.join(
                POSTER_CACHE_DIR, f"backdrop_cropped_{item_hash}.jpg")
            if os.path.exists(cached_bg) and os.path.getsize(cached_bg) > 2000:
                self._decode_bg(cached_bg)

        threading.Thread(target=self._worker, daemon=True).start()

    def download_detail_logo(self, url, path, widget_name):
        try:
            r = requests.get(
                url, headers={"User-Agent": get_current_user_agent()}, timeout=5)
            if r.status_code == 200 and len(r.content) > 100:
                scaled = scale_team_logo(r.content, target_size=(
                    scale_coord(140), scale_coord(140)))
                with open(path, "wb") as f:
                    f.write(scaled)
                pix = LoadPixmap(path)
                if pix:
                    reactor.callFromThread(
                        self._set_pixmap_on_widget, widget_name, pix)
        except Exception:
            pass

    def _set_pixmap_on_widget(self, widget_name, pixmap):
        if widget_name in self and getattr(self[widget_name], "instance", None):
            self[widget_name].instance.setPixmap(pixmap)

    def _worker(self):
        details = scraper.get_movie_details(self.movie_brief["url"])
        series_title = self.movie_brief.get("series_title")
        if self.movie_brief.get("type") == "episode" and series_title:
            episode_title = details.get(
                "title") or self.movie_brief.get("title", "")
            details["title"] = f"{series_title} - {episode_title}"
        if not details.get("poster"):
            details["poster"] = self.movie_brief.get(
                "poster") or self.movie_brief.get("series_poster")
        series_backdrop = self.movie_brief.get("series_backdrop")
        if self.movie_brief.get("type") == "episode" and series_backdrop:
            details["backdrop"] = series_backdrop
        elif not details.get("backdrop"):
            details["backdrop"] = self.movie_brief.get(
                "backdrop") or series_backdrop
        if not details.get("meta"):
            details["meta"] = self.movie_brief.get("series_meta", "")
        if not details.get("plot"):
            details["plot"] = self.movie_brief.get("series_plot", "")
        if self.movie_brief.get("type") == "episode" and self.movie_brief.get("series_poster"):
            sp_url = self.movie_brief["series_poster"]
            sp_hash = hashlib.md5(sp_url.encode("utf-8")).hexdigest()[:12]
            self.download_image(
                sp_url, f"poster_{sp_hash}.jpg", None)
        reactor.callFromThread(self._update_ui, details)

        if not self.is_match:
            poster_url = details.get("poster")
            if poster_url:
                p_hash = hashlib.md5(
                    poster_url.encode("utf-8")).hexdigest()[:12]
                self.download_image(
                    poster_url, f"poster_{p_hash}.jpg", self._decode_poster)

            # Backdrop resolution & 1920x600 cropping (TVMaze for TV, TMDB for Movie/TV fallback)
            try:
                bg_path = backdrop_resolver.resolve_and_prepare_backdrop(
                    self.movie_brief, details, POSTER_CACHE_DIR)
                if bg_path and os.path.exists(bg_path):
                    reactor.callFromThread(self._decode_bg, bg_path)
            except Exception as e:
                write_log(f"Backdrop resolution error: {e}")

    def _update_ui(self, details):
        self.movie_details = details
        if "fav_icon" in self and getattr(self["fav_icon"], "instance", None):
            if is_favorite(self.movie_brief):
                self["fav_icon"].show()
            else:
                self["fav_icon"].hide()
        clean_t = scraper.clean_title(details.get("title", "")) or scraper.clean_title(
            self.movie_brief.get("title", ""))
        self["title"].setText(clean_t)
        self["meta"].setText(details.get("meta", "")
                             or details.get("year", ""))
        self["plot"].setText(details.get("plot") or details.get(
            "description") or details.get("story") or "")

        options = details.get("options", [])
        write_log(
            f"ItemDetailScreen loaded {len(options)} options for '{details.get('title')}':")
        for idx, opt in enumerate(options):
            if isinstance(opt, dict):
                w_url = opt.get("watch_url")
                d_url = opt.get("download_url")
                if not w_url and not d_url and opt.get("url"):
                    if opt.get("type") == "download" or opt.get("action") == "download":
                        d_url = opt["url"]
                        opt["download_url"] = d_url
                    else:
                        w_url = opt["url"]
                        opt["watch_url"] = w_url
                url = w_url or d_url
                q = opt.get("quality", "")
                srv = opt.get("server") or opt.get(
                    "host") or opt.get("server_name") or ""
                if not srv and url:
                    try:
                        netloc = urllib.parse.urlparse(
                            url).netloc.replace("www.", "")
                        if netloc:
                            srv = netloc.split(".")[0].capitalize()
                    except Exception:
                        pass
                tag = f"{srv} - {q}" if srv and q and srv != q and q not in (
                    "مشاهدة", "تحميل", "سيرفر") else (srv or q or "HD")
                if w_url:
                    write_log(f"  [Option {idx+1}] [WATCH] [{tag}] -> {w_url}")
                if d_url:
                    write_log(
                        f"  [Option {idx+1}] [DOWNLOAD] [{tag}] -> {d_url}")

        menu_items = []
        for q in details.get("options", []):
            if isinstance(q, dict):
                w_url = q.get("watch_url")
                d_url = q.get("download_url")
                if not w_url and not d_url and q.get("url"):
                    if q.get("type") == "download" or q.get("action") == "download":
                        d_url = q["url"]
                        q["download_url"] = d_url
                    else:
                        w_url = q["url"]
                        q["watch_url"] = w_url
                url = w_url or d_url

                server = q.get("server") or q.get(
                    "host") or q.get("server_name") or ""
                if not server and url:
                    try:
                        netloc = urllib.parse.urlparse(
                            url).netloc.replace("www.", "")
                        if netloc:
                            server = netloc.split(".")[0].capitalize()
                    except Exception:
                        pass

                quality = q.get("quality", "")
                size = q.get("size", "")

                # ALWAYS ensure host name is included so the user knows which host they select
                if server:
                    if quality and quality != server and quality not in ("مشاهدة", "تحميل", "سيرفر"):
                        display_label = f"{server} ({quality})"
                    else:
                        display_label = server
                else:
                    display_label = quality or "سيرفر"

                label = f"▶ Watch: {display_label}"
                if size and size not in ("سيرفر مشاهدة", "مشاهدة", "تحميل", quality, display_label):
                    label += f" - {size}"
                if q.get("watch_url"):
                    menu_items.append(build_action_item(label, "watch", q))
                if q.get("download_url"):
                    dl_label = f"⬇ Download: {display_label}"
                    if size and size not in ("سيرفر مشاهدة", "مشاهدة", "تحميل", quality, display_label):
                        dl_label += f" - {size}"
                    menu_items.append(build_action_item(
                        dl_label, "download", q))
                elif q.get("watch_url"):
                    dl_label = f"⬇ Download: {display_label}"
                    if size and size not in ("سيرفر مشاهدة", "مشاهدة", "تحميل", quality, display_label):
                        dl_label += f" - {size}"
                    dl_q = dict(q)
                    dl_q["download_url"] = q.get("watch_url")
                    menu_items.append(build_action_item(
                        dl_label, "download", dl_q))
            elif isinstance(q, (list, tuple)) and len(q) >= 2:
                action_type = q[0]
                url = q[1]
                label = q[2] if len(q) > 2 else ""
                host_str = ""
                if url:
                    try:
                        netloc = urllib.parse.urlparse(
                            url).netloc.replace("www.", "")
                        if netloc:
                            host_str = netloc.split(".")[0].capitalize()
                    except Exception:
                        pass
                if not label:
                    label = f"{host_str} - {action_type.title()}" if host_str else action_type.title()
                elif host_str and host_str.lower() not in label.lower():
                    label = f"{host_str} ({label})"
                opt = {
                    "server": host_str,
                    "host": host_str,
                    "quality": label,
                    "size": "",
                    "watch_url": url if action_type == "watch" else None,
                    "download_url": url if action_type == "download" else None,
                }
                menu_items.append(build_action_item(
                    f"▶ {label}" if action_type == "watch" else f"⬇ {label}", action_type, opt))
                if action_type == "watch":
                    dl_opt = dict(opt)
                    dl_opt["download_url"] = url
                    menu_items.append(build_action_item(
                        f"⬇ {label}", "download", dl_opt))

        if not self.is_match:
            menu_items.append(build_action_item(
                "💬 Subtitles: Download from SubDL (MENU)", "subtitles", {}))

        self.all_menu_items = list(menu_items)
        has_watch = any(it[0][0] == "watch" for it in self.all_menu_items)
        has_dl = any(it[0][0] == "download" for it in self.all_menu_items)
        if has_watch and has_dl:
            self.filter_mode = "watch"
        elif has_dl:
            self.filter_mode = "download"
        else:
            self.filter_mode = "all"
        self._apply_filter()
        if menu_items:
            self["status"].setText("OK: Select Action | Exit: Back")
        else:
            self["status"].setText(
                "No streaming servers available for this item.")

    def update_scrollbar(self):
        if not self.get("scrollbar_thumb") or not getattr(self["scrollbar_thumb"], "instance", None):
            return
        total = len(self["qualities_menu"].list)
        visible = 6 if not getattr(self, "is_match", False) else 8
        if total <= visible:
            self["scrollbar_thumb"].hide()
        else:
            self["scrollbar_thumb"].show()
            track_h = scale_coord(300 if not getattr(
                self, "is_match", False) else 460)
            thumb_height = max(scale_coord(35), int(
                track_h * (visible / float(total))))
            scroll_range = track_h - thumb_height
            idx = self["qualities_menu"].l.getCurrentSelectionIndex()
            percent = float(idx) / float(total - 1) if total > 1 else 0
            thumb_x = scale_coord(818 if not getattr(
                self, "is_match", False) else 1740)
            thumb_y = scale_coord(655 if not getattr(self, "is_match", False)
                                  else 505) + int(percent * scroll_range)
            self["scrollbar_thumb"].instance.move(ePoint(thumb_x, thumb_y))
            self["scrollbar_thumb"].instance.resize(
                eSize(scale_coord(6), thumb_height))

    def download_image(self, url, filename, decode_callback):
        try:
            path = os.path.join(POSTER_CACHE_DIR, filename)
            if "poster" in filename:
                self.local_poster_path = path
            if filename.startswith("poster_") and self.movie_brief.get("type") == "episode":
                self.player_poster_path = path

            path_lock = _get_poster_path_lock(path)
            with path_lock:
                if os.path.exists(path) and os.path.getsize(path) > 1000:
                    ensure_file_is_valid_jpeg(path)
                    if decode_callback:
                        reactor.callFromThread(decode_callback, path)
                    return

                r = _fetch_poster_response(url, timeout=12)
                if r.status_code == 200 and len(r.content) > 1000:
                    content = ensure_solid_poster(
                        r.content, target_size=(scale_coord(300), scale_coord(450)))
                    tmp_path = f"{path}.{threading.get_ident()}.tmp"
                    with open(tmp_path, "wb") as f:
                        f.write(content)
                    ensure_file_is_valid_jpeg(tmp_path)
                    os.replace(tmp_path, path)
                    if decode_callback:
                        reactor.callFromThread(decode_callback, path)
        except Exception as e:
            write_log(f"Image download error: {e}")

    def _decode_poster(self, path):
        ensure_file_is_valid_jpeg(path)
        self.picload.setPara(
            (scale_coord(300), scale_coord(450), 1, 1, 0, 1, "#00000000"))
        self.picload.startDecode(path)

    def _decode_bg(self, path):
        ensure_file_is_valid_jpeg(path)
        self.picload_bg.setPara(
            (scale_coord(1920), scale_coord(600), 1, 1, 0, 1, "#00000000"))
        self.picload_bg.startDecode(path)

    def show_poster_callback(self, picInfo=None):
        ptr = self.picload.getData()
        if ptr:
            self["poster"].instance.setPixmap(ptr)

    def show_bg_callback(self, picInfo=None):
        ptr = self.picload_bg.getData()
        if ptr:
            self["backdrop"].instance.setPixmap(ptr)

    def execute_action(self):
        selected = self["qualities_menu"].getCurrent()
        if not selected:
            return
        action_type, option_data = selected[0]

        if action_type == "subtitles":
            self.open_subtitles_search()
            return
        elif action_type == "watch":
            self["status"].setText("Resolving stream...")
            threading.Thread(target=self._watch_worker, args=(
                option_data,), daemon=True).start()
        elif action_type == "download":
            self["status"].setText("Resolving download...")
            threading.Thread(target=self._download_worker,
                             args=(option_data,), daemon=True).start()

    def open_player_safely(self, url, title, poster):
        try:
            self.session.open(SimplePlayerScreen, url, title, poster, self.downloaded_sub_path)
        except Exception as e:
            write_log(f"CRITICAL PLAYER ERROR: {str(e)}")
            self["status"].setText("Error opening player. Check logs.")

    def _watch_worker(self, option_data):
        watch_url = option_data.get("watch_url")
        write_log(f"_watch_worker processing watch link: {watch_url}")
        resolved_stream = scraper.get_video_stream_url(watch_url)
        if isinstance(resolved_stream, dict):
            stream_url = resolved_stream.get("stream_url")
            referer = resolved_stream.get("referer", "")
            custom_ua = resolved_stream.get("user_agent", "")
        else:
            stream_url = resolved_stream
            headers = scraper.get_headers()
            referer = headers.get("Referer", "") if isinstance(
                headers, dict) else ""
            custom_ua = ""
        is_valid_stream = (
            isinstance(stream_url, str)
            and stream_url.strip().startswith(("http://", "https://", "rtmp://", "rtsp://", "file://", "/"))
        )
        if is_valid_stream:
            stream_url = stream_url.strip()
            write_log(f"_watch_worker stream resolved: {stream_url}")
            is_direct_storage = any(k in stream_url.lower() for k in (
                "r2.cloudflarestorage.com", "storage.googleapis.com", "amazonaws.com", "127.0.0.1", "localhost"))

            if is_direct_storage:
                # Direct storage URLs (e.g. 71stream, ult4vid) play cleanly without extra headers
                final_stream_url = stream_url
            else:
                ua = custom_ua or get_current_user_agent() or "Mozilla/5.0"
                encoded_ua = urllib.parse.quote(ua, safe="/:.()-_;")
                headers_parts = [f"User-Agent={encoded_ua}"]

                # Pass Referer and Origin whenever referer is present (or fallback to watch_url for embed hosts)
                ref = referer or (watch_url if any(k in (watch_url or "").lower() for k in (
                    "dood", "playmogo", "dsv", "vide0", "ds2", "byse", "lulu",
                    "streamtape", "mixdrop", "vidmoly", "savefiles", "firestream",
                    "uqload", "mp4upload"
                )) else "")
                if ref:
                    ref = ref.split("?")[0]
                    encoded_ref = urllib.parse.quote(ref, safe=":/.-_")
                    headers_parts.append(f"Referer={encoded_ref}")
                    parsed_ref = urllib.parse.urlparse(ref)
                    if parsed_ref.scheme and parsed_ref.netloc:
                        origin = f"{parsed_ref.scheme}://{parsed_ref.netloc}"
                        encoded_origin = urllib.parse.quote(
                            origin, safe=":/.-_")
                        headers_parts.append(f"Origin={encoded_origin}")

                final_stream_url = f"{stream_url}#{'&'.join(headers_parts)}"

            clean_title = self.movie_details.get("title", "").replace(":", "-")
            poster_candidate = (
                self.player_poster_path
                or self.local_poster_path
                or self.movie_brief.get("cached_poster")
                or (self.movie_details and self.movie_details.get("poster"))
                or self.movie_brief.get("poster")
                or self.movie_brief.get("series_poster")
            )
            reactor.callFromThread(
                self.open_player_safely, final_stream_url, clean_title, poster_candidate)
            reactor.callFromThread(self["status"].setText, "Player opened.")
        else:
            write_log(
                f"_watch_worker FAILED to resolve stream for: {watch_url}")
            reactor.callFromThread(
                self["status"].setText, "Failed to resolve stream link.")

    def _download_worker(self, option_data):
        dl_url = option_data.get("download_url")
        watch_url = option_data.get("watch_url")
        write_log(
            f"_download_worker processing download link: {dl_url or watch_url}")
        direct_link = None
        if dl_url:
            direct_link = scraper.get_direct_file_url(dl_url)
        if not direct_link and (watch_url or dl_url):
            target_url = watch_url or dl_url
            resolved_stream = scraper.get_video_stream_url(target_url)
            if isinstance(resolved_stream, dict):
                direct_link = resolved_stream.get("stream_url")
            else:
                direct_link = resolved_stream
        if not direct_link and dl_url:
            direct_link = dl_url

        if direct_link:
            write_log(
                f"_download_worker download link resolved: {direct_link}")
            reactor.callFromThread(
                self.start_download_process, direct_link, option_data)
        else:
            write_log(
                f"_download_worker FAILED to resolve download link for: {dl_url or watch_url}")
            reactor.callFromThread(
                self["status"].setText, "Failed to resolve download link.")

    def start_download_process(self, url, option_data=None):
        if not url:
            self["status"].setText("Download link empty.")
            return

        clean_title = scraper.clean_title(
            (self.movie_details and self.movie_details.get("title"))
            or self.movie_brief.get("title", "Video")
        )
        safe_title = re.sub(r'[\\/*?:"<>|]', "",
                            clean_title).strip().replace(" ", "_")
        if not safe_title:
            safe_title = "mystreamer_media"

        target_url = url.split("?")[0].lower()
        if ".m3u8" in target_url:
            ext = ".ts"
        elif ".mkv" in target_url:
            ext = ".mkv"
        elif ".ts" in target_url:
            ext = ".ts"
        else:
            ext = ".mp4"

        filename = f"{safe_title}{ext}"

        req_headers = {"User-Agent": get_current_user_agent()}
        if isinstance(option_data, dict):
            ref = option_data.get("watch_url") or option_data.get(
                "download_url") or ""
            if ref:
                req_headers["Referer"] = ref

        try:
            job = DownloadEngine.add_job(
                url, filename, clean_title, headers=req_headers, auto_start=True)
            self["status"].setText(f"Download started: {filename}")
            self.session.open(
                MessageBox,
                f"Download started in background!\n\nFile: {filename}\nSaved to: {job.dest_path}\n\nPress Blue to manage downloads in Downloader screen.",
                MessageBox.TYPE_INFO,
                timeout=5
            )
        except Exception as e:
            write_log(f"Error starting download: {e}")
            self["status"].setText(f"Download error: {e}")


CODEC_DATA = {
    -1: 'N/A', 0: 'MPEG2', 1: 'AVC/H.264', 2: 'H263', 3: 'VC1', 4: 'MPEG4-VC',
    5: 'VC1-SM', 6: 'MPEG1', 7: 'HEVC/H.265', 8: 'VP8', 9: 'VP9', 10: 'XVID', 21: 'SPARK'
}


class QuickSeekDialog(Screen):
    skin = """
    <screen name="QuickSeekDialog" position="center,center" size="620,260" title="Quick Seek" backgroundColor="#181B22" flags="wfNoBorder">
        <eLabel position="0,0" size="620,5" backgroundColor="#E50914" zPosition="1" />
        <eLabel position="0,5" size="620,45" backgroundColor="#10131A" zPosition="1" />
        <widget name="dialog_title" position="20,10" size="580,35" font="Regular;26" foregroundColor="#FFFFFF" backgroundColor="#10131A" transparent="1" halign="left" zPosition="2" />

        <widget name="direction_label" position="30,65" size="560,40" font="Regular;32" foregroundColor="#00E5FF" backgroundColor="#181B22" transparent="1" halign="center" zPosition="2" />

        <eLabel position="160,115" size="300,55" backgroundColor="#10131A" zPosition="1" />
        <widget name="input_display" position="160,120" size="300,45" font="Regular;38" foregroundColor="#FFFFFF" backgroundColor="#10131A" transparent="1" halign="center" zPosition="2" />

        <eLabel position="0,185" size="620,75" backgroundColor="#10131A" zPosition="1" />
        <widget name="hint_keys" position="15,192" size="590,30" font="Regular;20" foregroundColor="#DDDDDD" backgroundColor="#10131A" transparent="1" halign="center" zPosition="2" />
        <widget name="hint_actions" position="15,224" size="590,30" font="Regular;20" foregroundColor="#888888" backgroundColor="#10131A" transparent="1" halign="center" zPosition="2" />
    </screen>
    """

    def __init__(self, session, initial_direction=1):
        self.skin = get_adapted_skin(QuickSeekDialog.skin)
        Screen.__init__(self, session)
        self.session = session
        self.direction = 1 if initial_direction >= 0 else -1
        self.entered_digits = ""

        self["dialog_title"] = Label("Quick Seek")
        self["direction_label"] = Label("")
        self["input_display"] = Label("-- min")
        self["hint_keys"] = Label(
            "0-9: Enter Minutes   |   LEFT / RIGHT: Toggle (+ / -)")
        self["hint_actions"] = Label(
            "OK: Jump to Time   |   BLUE: Backspace   |   EXIT: Cancel")

        self["actions"] = ActionMap(["NumberActions", "SetupActions", "DirectionActions", "ColorActions"], {
            "0": lambda: self.key_digit("0"),
            "1": lambda: self.key_digit("1"),
            "2": lambda: self.key_digit("2"),
            "3": lambda: self.key_digit("3"),
            "4": lambda: self.key_digit("4"),
            "5": lambda: self.key_digit("5"),
            "6": lambda: self.key_digit("6"),
            "7": lambda: self.key_digit("7"),
            "8": lambda: self.key_digit("8"),
            "9": lambda: self.key_digit("9"),
            "left": self.set_direction_backward,
            "right": self.set_direction_forward,
            "up": self.toggle_direction,
            "down": self.toggle_direction,
            "ok": self.key_ok,
            "green": self.key_ok,
            "cancel": self.key_cancel,
            "red": self.key_cancel,
            "blue": self.key_backspace,
            "yellow": self.key_clear,
        }, -1)

        self.onLayoutFinish.append(self.update_display)

    def update_display(self):
        dir_text = ">> Seek Forward (+)" if self.direction > 0 else "<< Seek Backward (-)"
        self["direction_label"].setText(dir_text)
        if self.entered_digits:
            sign = "+" if self.direction > 0 else "-"
            self["input_display"].setText(f"{sign} {self.entered_digits} min")
        else:
            self["input_display"].setText("-- min")

    def key_digit(self, digit):
        if digit == "0" and not self.entered_digits:
            return
        if len(self.entered_digits) < 4:
            self.entered_digits += digit
            self.update_display()

    def set_direction_forward(self):
        self.direction = 1
        self.update_display()

    def set_direction_backward(self):
        self.direction = -1
        self.update_display()

    def toggle_direction(self):
        self.direction = -self.direction
        self.update_display()

    def key_backspace(self):
        if self.entered_digits:
            self.entered_digits = self.entered_digits[:-1]
            self.update_display()

    def key_clear(self):
        self.entered_digits = ""
        self.update_display()

    def key_ok(self):
        if self.entered_digits and int(self.entered_digits) > 0:
            self.close((self.direction, int(self.entered_digits)))
        else:
            self.close(None)

    def key_cancel(self):
        self.close(None)


def generate_player_skin_fhd():
    return f"""
    <screen name="SimplePlayerScreen" flags="wfNoBorder" position="0,740" size="1920,340" zPosition="150" backgroundColor="#ff000000">
  <!-- Vertical Poster -->
  <eLabel position="48,23" size="194,289" backgroundColor="#151722" cornerRadius="20" zPosition="0" />
  <widget name="mini_poster" position="50,25" size="190,285" alphatest="blend" cornerRadius="20" zPosition="1" />
  <!-- Title, Provider Name & Live Clock -->
  <widget name="title" position="260,25" size="1250,45" font="Regular;32" foregroundColor="#FFFFFF" transparent="1" noWrap="1" />
  <widget name="provider_name" position="1220,78" size="340,36" font="Regular;22" foregroundColor="#00E5FF" halign="right" transparent="1" zPosition="5" />
  <widget name="time" position="1580,25" size="290,40" font="Regular;28" foregroundColor="#FFD700" halign="right" transparent="1" zPosition="5" />
  <!-- Stream Info 3D Badges -->
  <widget name="badge_quality" position="260,78" size="75,28" font="Regular;18" foregroundColor="#00E5FF" backgroundColor="#181D26" transparent="0" halign="center" valign="center" zPosition="5" cornerRadius="8" />
  <widget name="badge_res" position="345,78" size="135,28" font="Regular;18" foregroundColor="#FFFFFF" backgroundColor="#181D26" transparent="0" halign="center" valign="center" zPosition="5" cornerRadius="8" />
  <widget name="badge_fps" position="490,78" size="90,28" font="Regular;18" foregroundColor="#76FF03" backgroundColor="#181D26" transparent="0" halign="center" valign="center" zPosition="5" cornerRadius="8" />
  <widget name="badge_vcodec" position="590,78" size="105,28" font="Regular;18" foregroundColor="#D0D8E5" backgroundColor="#181D26" transparent="0" halign="center" valign="center" zPosition="5" cornerRadius="8" />
  <widget name="badge_acodec" position="705,78" size="95,28" font="Regular;18" foregroundColor="#D0D8E5" backgroundColor="#181D26" transparent="0" halign="center" valign="center" zPosition="5" cornerRadius="8" />
  <widget name="badge_dolby" position="810,78" size="85,28" font="Regular;18" foregroundColor="#FFD700" backgroundColor="#181D26" transparent="0" halign="center" valign="center" zPosition="5" cornerRadius="8" />
  <!-- Android Style Progress Bar Row -->
  <widget name="current_time" position="260,126" size="120,32" font="Regular;24" foregroundColor="#EAEAEA" transparent="1" halign="left" valign="center" />
  <eLabel position="388,136" size="1284,12" zPosition="2" backgroundColor="#808080" cornerRadius="6" />
  <eLabel position="390,138" size="1280,8" backgroundColor="#2A2A30" zPosition="4" cornerRadius="4" />
  <widget name="progress" position="390,138" size="1280,8" zPosition="5" transparent="1" foregroundColor="#E50914" cornerRadius="4" />
  <widget name="knob" position="379,131" size="22,22" pixmap="{KNOB_PIXMAP_PATH}" alphatest="blend" zPosition="10" transparent="1" />
  <widget name="total_time" position="1685,126" size="185,32" font="Regular;24" foregroundColor="#EAEAEA" transparent="1" halign="right" valign="center" />
  <!-- Status & Player Controls Hints -->
  <widget name="status" position="260,200" size="1600,36" font="Regular;24" foregroundColor="#AAAAAA" transparent="1" />
  <widget name="player_controls" position="260,260" size="1600,36" font="Regular;22" foregroundColor="#DDDDDD" transparent="1" />
  <eLabel name="" position="10,15" size="1900,305" cornerRadius="30" zPosition="-2" backgroundColor="#10101010" />
  <eLabel name="" position="10,5" size="1900,315" cornerRadius="30" zPosition="-3" backgroundColor="#10808080" />
</screen>
"""


def generate_player_skin_wqhd():
    return f"""
    <screen name="SimplePlayerScreen" flags="wfNoBorder" position="0,986" size="2560,454" zPosition="150" backgroundColor="#ff000000">
  <!-- Vertical Poster -->
  <eLabel position="64,31" size="259,385" backgroundColor="#151722" cornerRadius="26" zPosition="0" />
  <widget name="mini_poster" position="67,33" size="253,380" alphatest="blend" cornerRadius="26" zPosition="1" />
  <!-- Title, Provider Name & Live Clock -->
  <widget name="title" position="347,33" size="1667,60" font="Regular;42" foregroundColor="#FFFFFF" transparent="1" noWrap="1" />
  <widget name="provider_name" position="1627,104" size="453,48" font="Regular;30" foregroundColor="#00E5FF" halign="right" transparent="1" zPosition="5" />
  <widget name="time" position="2107,33" size="387,54" font="Regular;38" foregroundColor="#FFD700" halign="right" transparent="1" zPosition="5" />
  <!-- Stream Info 3D Badges -->
  <widget name="badge_quality" position="347,104" size="100,37" font="Regular;24" foregroundColor="#00E5FF" backgroundColor="#181D26" transparent="0" halign="center" valign="center" zPosition="5" cornerRadius="10" />
  <widget name="badge_res" position="460,104" size="180,37" font="Regular;24" foregroundColor="#FFFFFF" backgroundColor="#181D26" transparent="0" halign="center" valign="center" zPosition="5" cornerRadius="10" />
  <widget name="badge_fps" position="653,104" size="120,37" font="Regular;24" foregroundColor="#76FF03" backgroundColor="#181D26" transparent="0" halign="center" valign="center" zPosition="5" cornerRadius="10" />
  <widget name="badge_vcodec" position="787,104" size="140,37" font="Regular;24" foregroundColor="#D0D8E5" backgroundColor="#181D26" transparent="0" halign="center" valign="center" zPosition="5" cornerRadius="10" />
  <widget name="badge_acodec" position="940,104" size="127,37" font="Regular;24" foregroundColor="#D0D8E5" backgroundColor="#181D26" transparent="0" halign="center" valign="center" zPosition="5" cornerRadius="10" />
  <widget name="badge_dolby" position="1080,104" size="113,37" font="Regular;24" foregroundColor="#FFD700" backgroundColor="#181D26" transparent="0" halign="center" valign="center" zPosition="5" cornerRadius="10" />
  <!-- Android Style Progress Bar Row -->
  <widget name="current_time" position="347,168" size="160,43" font="Regular;32" foregroundColor="#EAEAEA" transparent="1" halign="left" valign="center" />
  <eLabel position="517,181" size="1712,16" zPosition="2" backgroundColor="#808080" cornerRadius="8" />
  <eLabel position="520,184" size="1707,11" backgroundColor="#2A2A30" zPosition="4" cornerRadius="5" />
  <widget name="progress" position="520,184" size="1707,11" zPosition="5" transparent="1" foregroundColor="#E50914" cornerRadius="5" />
  <widget name="knob" position="505,174" size="30,30" pixmap="{KNOB_WQHD_PIXMAP_PATH}" alphatest="blend" zPosition="10" transparent="1" />
  <widget name="total_time" position="2247,168" size="247,43" font="Regular;32" foregroundColor="#EAEAEA" transparent="1" halign="right" valign="center" />
  <!-- Status & Player Controls Hints -->
  <widget name="status" position="347,267" size="2133,48" font="Regular;32" foregroundColor="#AAAAAA" transparent="1" />
  <widget name="player_controls" position="347,347" size="2133,48" font="Regular;30" foregroundColor="#DDDDDD" transparent="1" />
  <eLabel name="" position="13,20" size="2534,407" cornerRadius="40" zPosition="-2" backgroundColor="#10101010" />
  <eLabel name="" position="13,7" size="2534,420" cornerRadius="40" zPosition="-3" backgroundColor="#10808080" />
</screen>
"""


class MyStreamerSubOverlay(Screen):
    skin = """
    <screen name="MyStreamerSubOverlay" position="0,0" size="1920,1080" zPosition="120" backgroundColor="#ff000000" flags="wfNoBorder">
        <widget name="subtitles" position="160,820" size="1600,200" font="Regular;42" halign="center" valign="bottom" transparent="1" foregroundColor="#FFFF00" backgroundColor="#000000" zPosition="121" />
    </screen>
    """

    def __init__(self, session):
        self.skin = get_adapted_skin(MyStreamerSubOverlay.skin)
        Screen.__init__(self, session)
        self["subtitles"] = Label("")


class SimplePlayerScreen(Screen):
    skin = generate_player_skin_fhd()

    @staticmethod
    def check_is_wqhd():
        return is_wqhd()

    def __init__(self, session, stream_url, title, poster_path=None, sub_path=None):
        self.is_wqhd_mode = self.check_is_wqhd()
        if self.is_wqhd_mode:
            self.skin = generate_player_skin_wqhd()
        else:
            self.skin = generate_player_skin_fhd()
        Screen.__init__(self, session)
        self.session = session
        self.title_str = title
        self.infobar_visible = True
        self["title"] = Label(title)
        self["provider_name"] = Label(get_active_provider_title())
        self["time"] = Label(time.strftime("%H:%M:%S"))
        self["status"] = Label("Buffering...")
        self["player_controls"] = Label(
            "OK: InfoBar   |   YELLOW/SUB: Subtitles   |   < >: Quick Seek   |   Play/Pause: Toggle")
        self["current_time"] = Label("00:00:00")
        self["total_time"] = Label("00:00:00")
        self["progress"] = ProgressBar()
        self["progress"].setValue(0)
        self["knob"] = Pixmap()
        self["mini_poster"] = Pixmap()

        # Stream Info widgets
        self["badge_quality"] = Label("")
        self["badge_res"] = Label("")
        self["badge_fps"] = Label("")
        self["badge_vcodec"] = Label("")
        self["badge_acodec"] = Label("")
        self["badge_dolby"] = Label("")

        # Subtitles overlay and timing engine
        self.sub_overlay = self.session.instantiateDialog(MyStreamerSubOverlay)
        self.sub_overlay.hide()
        self.srt_cues = []
        self.srt_index = 0
        self.last_srt_text = ""
        self.external_sub_path = None
        self.subtitle_timer = eTimer()
        self.subtitle_timer.callback.append(self.subtitle_tick)

        if sub_path and os.path.exists(sub_path):
            self.load_srt_cues(sub_path)
            self.external_sub_path = sub_path
            self.subtitle_timer.start(150, False)

        self.poster_path = poster_path
        self.picload = ePicLoad()
        self.picload.PictureData.get().append(self.show_poster_callback)
        self.__event_tracker = ServiceEventTracker(screen=self, eventmap={
            iPlayableService.evStart: self.service_started,
            iPlayableService.evTuneFailed: self.service_tune_failed,
            iPlayableService.evVideoSizeChanged: self.video_size_changed,
            iPlayableService.evUpdatedInfo: self.video_info_updated,
        })

        self["actions"] = ActionMap(["OkCancelActions", "DirectionActions", "NumberActions", "InfobarActions", "InfobarSeekActions", "ColorActions", "InfobarSubtitleActions", "MenuActions"], {
            "ok": self.toggle_infobar,
            "cancel": self.stop_and_exit,
            "stop": self.stop_and_exit,
            "playpauseService": self.toggle_pause,
            "pauseService": self.pause_playback,
            "unPauseService": self.resume_playback,
            "left": self.open_quick_seek_left,
            "right": self.open_quick_seek_right,
            "0": self.seek_to_start,
            "1": lambda: self.jump_time(1),
            "2": lambda: self.jump_time(2),
            "3": lambda: self.jump_time(3),
            "4": lambda: self.jump_time(4),
            "5": lambda: self.jump_time(5),
            "6": lambda: self.jump_time(6),
            "7": lambda: self.jump_time(7),
            "8": lambda: self.jump_time(8),
            "9": lambda: self.jump_time(9),
            "yellow": self.open_subtitle_menu,
            "subtitles": self.open_subtitle_menu,
            "subtitleSelection": self.open_subtitle_menu,
            "menu": self.open_subtitle_menu,
        }, -1)

        self.last_service = self.session.nav.getCurrentlyPlayingServiceReference()
        self.session.nav.stopService()
        self.stream_url = stream_url

        # Build playback candidates: (player_type, url_variant)
        clean_url = stream_url.split(
            "#")[0] if "#" in stream_url else stream_url
        is_hls = ".m3u8" in clean_url.lower()
        available_players = _get_available_players()
        preferred_player = int(config.plugins.mystreamer.player.value)
        if preferred_player not in available_players:
            write_log(
                f"SimplePlayerScreen preferred player {preferred_player} unavailable; falling back to 4097")
            preferred_player = 4097

        # Respect user's player choice strictly:
        # - 4097 stays strictly on 4097 (never auto-switches to ServiceApp 5001/5002).
        # - 5001/5002 tries the selected ServiceApp player first, then safe 4097 fallback.
        if preferred_player == 4097:
            all_players = [4097]
        else:
            all_players = [preferred_player, 4097]

        # Check if we have a known working candidate cached for this host
        try:
            domain = urllib.parse.urlparse(clean_url).netloc.lower()
        except Exception:
            domain = ""
        root_domain = get_root_domain(domain)
        cached = WORKING_PLAYER_CACHE.get(
            domain) or WORKING_PLAYER_CACHE.get(root_domain)
        candidates = []
        if cached:
            c_player = cached.get("player")
            if c_player in all_players:
                c_clean = cached.get("use_clean", False)
                c_url = clean_url if c_clean else stream_url
                candidates.append((c_player, c_url))
                write_log(
                    f"SimplePlayerScreen prioritizing cached working candidate for host '{domain}' (root '{root_domain}'): player={c_player}, mode={'clean' if c_clean else 'headers'}")
            else:
                write_log(
                    f"SimplePlayerScreen ignoring cached player {c_player} for host '{domain}' (allowed={all_players})")

        # Try optimal URL across all players first, then clean URL as fallback
        for p in all_players:
            candidates.append((p, stream_url))
        if stream_url != clean_url:
            for p in all_players:
                candidates.append((p, clean_url))

        # Deduplicate while preserving priority order and enforce all_players
        seen = set()
        self.play_candidates = []
        for c in candidates:
            if c[0] in all_players and c not in seen:
                seen.add(c)
                self.play_candidates.append(c)
        if not self.play_candidates:
            self.play_candidates.append((4097, stream_url))

        self.candidate_index = 0
        self.playback_started = False
        self.service_active = False
        self.is_stopping = False
        self.sref = None
        self.progress_timer = eTimer()
        self.progress_timer.callback.append(self.update_progress)
        self.startup_timer = eTimer()
        self.startup_timer.callback.append(self.startup_timed_out)
        self.hide_timer = eTimer()
        self.hide_timer.callback.append(self.hide_infobar)
        self.is_paused = False
        self.onFirstExecBegin.append(self.start_playback)
        self.onLayoutFinish.append(self.setup_player_assets)

    def setup_player_assets(self):
        knob_path = KNOB_WQHD_PIXMAP_PATH if getattr(
            self, "is_wqhd_mode", False) else KNOB_PIXMAP_PATH
        if "knob" in self and getattr(self["knob"], "instance", None):
            try:
                pix = LoadPixmap(knob_path)
                if pix:
                    self["knob"].instance.setPixmap(pix)
            except Exception:
                pass

    def start_playback(self):
        self.play_current_service()
        self.load_player_poster()
        self.show_infobar(6000)

    def load_player_poster(self):
        if not self.poster_path:
            return
        if self.poster_path.startswith("http://") or self.poster_path.startswith("https://"):
            threading.Thread(target=self._download_and_decode_player_poster, args=(
                self.poster_path,), daemon=True).start()
        elif os.path.exists(self.poster_path) and os.path.getsize(self.poster_path) > 1000:
            self._decode_player_poster(self.poster_path)
        else:
            threading.Thread(target=self._wait_and_decode_player_poster, args=(
                self.poster_path,), daemon=True).start()

    def _wait_and_decode_player_poster(self, path):
        for _ in range(20):
            time.sleep(0.25)
            if os.path.exists(path) and os.path.getsize(path) > 1000:
                reactor.callFromThread(self._decode_player_poster, path)
                return

    def _download_and_decode_player_poster(self, url):
        try:
            h = hashlib.md5(url.encode("utf-8")).hexdigest()[:12]
            target_w = 253 if getattr(self, "is_wqhd_mode", False) else 190
            target_h = 380 if getattr(self, "is_wqhd_mode", False) else 285
            suffix = "_wqhd" if getattr(self, "is_wqhd_mode", False) else ""
            path = os.path.join(POSTER_CACHE_DIR, f"poster_{h}{suffix}.jpg")
            if os.path.exists(path) and os.path.getsize(path) > 1000:
                ensure_file_is_valid_jpeg(path)
                reactor.callFromThread(self._decode_player_poster, path)
                return
            r = requests.get(url, headers=scraper.get_headers(), timeout=5)
            if r.status_code == 200 and len(r.content) > 1000:
                content = ensure_solid_poster(
                    r.content, target_size=(target_w, target_h))
                with open(path, "wb") as f:
                    f.write(content)
                reactor.callFromThread(self._decode_player_poster, path)
        except Exception:
            pass

    def _decode_player_poster(self, path):
        try:
            ensure_file_is_valid_jpeg(path)
            target_w = 253 if getattr(self, "is_wqhd_mode", False) else 190
            target_h = 380 if getattr(self, "is_wqhd_mode", False) else 285
            self.picload.setPara((target_w, target_h, 1, 1, 0, 1, "#00000000"))
            self.picload.startDecode(path)
        except Exception:
            pass

    def play_current_service(self):
        player_type, current_url = self.play_candidates[self.candidate_index]
        write_log(
            f"SimplePlayerScreen starting playback [candidate {self.candidate_index + 1}/{len(self.play_candidates)}]: player={player_type}, url={current_url}")
        self.sref = eServiceReference(player_type, 0, current_url)
        self.sref.setName(self["title"].getText())
        self.service_active = False
        if player_type in (5001, 5002):
            _mark_serviceapp_in_flight(player_type)
        try:
            self.session.nav.playService(self.sref)
        finally:
            if player_type in (5001, 5002):
                _clear_serviceapp_in_flight()
        self.startup_timer.start(12000, True)

    def service_started(self):
        if self.is_stopping or self.candidate_index >= len(self.play_candidates):
            return
        write_log(
            f"SimplePlayerScreen evStart received (candidate {self.candidate_index + 1})")
        self.service_active = True
        self.progress_timer.start(1000, False)
        self["status"].setText("Connected; waiting for stream data...")
        self.show_infobar(6000)

    def service_tune_failed(self):
        write_log(
            f"SimplePlayerScreen evTuneFailed on candidate {self.candidate_index + 1}")
        if self.is_stopping:
            return
        self.try_next_candidate("Enigma2 reported a tune failure")

    def video_size_changed(self):
        service = self.session.nav.getCurrentService()
        if service:
            self.update_stream_info(service)

    def video_info_updated(self):
        service = self.session.nav.getCurrentService()
        if service:
            self.update_stream_info(service)

    def is_current_stream(self):
        if not self.sref:
            return False
        current_ref = self.session.nav.getCurrentlyPlayingServiceReference()
        if not current_ref:
            return False
        if current_ref == self.sref or current_ref.toString() == self.sref.toString():
            return True
        try:
            if current_ref.getPath() == self.sref.getPath():
                return True
        except Exception:
            pass
        return False

    def startup_timed_out(self):
        write_log(
            f"SimplePlayerScreen startup timer expired (started={self.playback_started})")
        if not self.playback_started:
            if self.has_media_progress():
                self.confirm_playback()
            else:
                self.try_next_candidate(
                    "no playback-start event within timeout")

    def has_media_progress(self):
        if not self.is_current_stream():
            return False
        service = self.session.nav.getCurrentService()
        seekable = service and service.seek()
        if not seekable:
            return False
        position = seekable.getPlayPosition()
        return not position[0] and position[1] > 0

    def confirm_playback(self):
        if self.playback_started or self.is_stopping:
            return
        self.playback_started = True
        self.startup_timer.stop()

        player_type, current_url = self.play_candidates[self.candidate_index]
        clean_url = current_url.split(
            "#")[0] if "#" in current_url else current_url
        url_mode = "headers" if "#" in current_url else "clean"
        try:
            domain = urllib.parse.urlparse(clean_url).netloc.lower()
        except Exception:
            domain = "unknown"
        is_clean = (current_url == clean_url and self.stream_url != clean_url)

        # Prominent working candidate log line for visibility and troubleshooting
        write_log(
            f"[WORKING CANDIDATE FOUND] Host={domain} | Candidate #{self.candidate_index + 1}/{len(self.play_candidates)} "
            f"SUCCESS: Player={player_type}, URL_Mode={url_mode}, URL={current_url}"
        )

        # Cache this working player & URL configuration so subsequent streams start immediately
        if domain and domain != "unknown":
            cfg = {
                "player": player_type,
                "use_clean": is_clean,
            }
            WORKING_PLAYER_CACHE[domain] = cfg
            root = get_root_domain(domain)
            if root and root != domain:
                WORKING_PLAYER_CACHE[root] = cfg
            save_working_player_cache()

        self["status"].setText(
            "Playing | OK: InfoBar | < >: Quick Seek | 0: Start")
        self.show_infobar(6000)

    def try_next_candidate(self, reason):
        if self.playback_started or self.is_stopping:
            return
        self.startup_timer.stop()
        write_log(
            f"SimplePlayerScreen advancing from candidate {self.candidate_index + 1}: {reason}")
        self.candidate_index += 1
        if self.candidate_index >= len(self.play_candidates):
            write_log(
                "SimplePlayerScreen all candidates exhausted. Playback failed.")
            self["status"].setText("Playback failed.")
            self.session.nav.stopService()
            return
        self.session.nav.stopService()
        self.play_current_service()

    def show_poster_callback(self, picInfo=None):
        ptr = self.picload.getData()
        if ptr:
            self["mini_poster"].instance.setPixmap(ptr)

    def format_time(self, seconds):
        return f"{seconds // 3600:02d}:{(seconds % 3600) // 60:02d}:{seconds % 60:02d}"

    def update_stream_info(self, service):
        if not service:
            return
        info = service.info() if hasattr(service, "info") else None

        width = -1
        height = -1
        framerate = -1
        progressive = ""
        v_type = -1

        if info and iServiceInformation:
            # 1. Try sVideoInfo string format ("width|height|fps|prog|...")
            try:
                v_info_str = info.getInfoString(iServiceInformation.sVideoInfo)
                if v_info_str:
                    parts = [int(x) for x in v_info_str.split("|")]
                    if len(parts) >= 2 and parts[0] > 0 and parts[1] > 0:
                        width = parts[0]
                        height = parts[1]
                    if len(parts) >= 3 and parts[2] > 0:
                        framerate = parts[2]
                    if len(parts) >= 4 and parts[3] in (0, 1):
                        progressive = "p" if parts[3] == 1 else "i"
            except Exception:
                pass

            # 2. Try direct sVideoWidth / sVideoHeight
            if width <= 0 or height <= 0:
                try:
                    w = info.getInfo(iServiceInformation.sVideoWidth)
                    h = info.getInfo(iServiceInformation.sVideoHeight)
                    if w > 0:
                        width = w
                    if h > 0:
                        height = h
                except Exception:
                    pass

            if framerate <= 0:
                try:
                    framerate = info.getInfo(iServiceInformation.sFrameRate)
                except Exception:
                    pass

            if not progressive:
                try:
                    prog_val = info.getInfo(iServiceInformation.sProgressive)
                    if prog_val in (0, 1):
                        progressive = "p" if prog_val == 1 else "i"
                except Exception:
                    pass

            try:
                v_type = info.getInfo(iServiceInformation.sVideoType)
            except Exception:
                v_type = -1

        # 3. Hardware decoder query via eAVControl
        if width <= 0 or height <= 0 or framerate <= 0:
            try:
                from enigma import eAVControl  # type: ignore
                av = eAVControl.getInstance()
                if av:
                    if width <= 0:
                        w = av.getResolutionX(0)
                        if w > 0:
                            width = w
                    if height <= 0:
                        h = av.getResolutionY(0)
                        if h > 0:
                            height = h
                    if framerate <= 0:
                        fr = av.getFrameRate(0)
                        if fr > 0:
                            framerate = fr
                    if not progressive:
                        pr = av.getProgressive()
                        if pr in (0, 1, True, False):
                            progressive = "p" if pr in (1, True) else "i"
            except Exception:
                pass

        # 4. Linux proc fallback (/proc/stb/vmpeg/0/xres, yres)
        if width <= 0:
            try:
                if os.path.exists("/proc/stb/vmpeg/0/xres"):
                    with open("/proc/stb/vmpeg/0/xres", "r") as f:
                        val = f.read().strip()
                        if val.isdigit():
                            width = int(val, 16) if val.startswith(
                                "0x") else int(val)
                if os.path.exists("/proc/stb/vmpeg/0/yres"):
                    with open("/proc/stb/vmpeg/0/yres", "r") as f:
                        val = f.read().strip()
                        if val.isdigit():
                            height = int(val, 16) if val.startswith(
                                "0x") else int(val)
                if framerate <= 0 and os.path.exists("/proc/stb/vmpeg/0/framerate"):
                    with open("/proc/stb/vmpeg/0/framerate", "r") as f:
                        val = f.read().strip()
                        if val.isdigit():
                            framerate = int(val)
            except Exception:
                pass

        if not progressive:
            progressive = "p"

        # Stream title analysis fallback for stream type/quality if resolution is delayed
        title_lower = (self["title"].getText() + " " +
                       getattr(self, "stream_url", "")).lower()

        # Quality & Resolution
        if width >= 3800 or height >= 2100 or "4k" in title_lower or "uhd" in title_lower:
            quality = "4K"
            res_str = f"{width}x{height}{progressive}" if width > 0 else "3840x2160p"
        elif width >= 1900 or height >= 1000 or "fhd" in title_lower or "1080" in title_lower:
            quality = "FHD"
            res_str = f"{width}x{height}{progressive}" if width > 0 else "1920x1080p"
        elif width >= 1200 or height >= 700 or "hd" in title_lower or "720" in title_lower:
            quality = "HD"
            res_str = f"{width}x{height}{progressive}" if width > 0 else "1280x720p"
        elif width > 0:
            quality = "SD"
            res_str = f"{width}x{height}{progressive}"
        else:
            quality = "HD"
            res_str = "1080p"

        # Video Codec
        vcodec = CODEC_DATA.get(v_type, "") if v_type != -1 else ""
        if "H.265" in vcodec or "HEVC" in vcodec or "hevc" in title_lower or "h265" in title_lower or "h.265" in title_lower:
            v_short = "HEVC"
        elif "H.264" in vcodec or "AVC" in vcodec or "h264" in title_lower or "h.264" in title_lower or "avc" in title_lower:
            v_short = "H.264"
        elif "MPEG2" in vcodec:
            v_short = "MPEG-2"
        elif "VP9" in vcodec:
            v_short = "VP9"
        elif vcodec and vcodec != "N/A":
            v_short = vcodec.replace("/", " ")
        else:
            v_short = "H.264"

        # Audio Codec & Dolby
        acodec = ""
        is_dolby = False
        if hasattr(service, "audioTracks"):
            try:
                audio = service.audioTracks()
                if audio and audio.getCurrentTrack() > -1:
                    track = audio.getTrackInfo(audio.getCurrentTrack())
                    if track:
                        acodec_raw = track.getDescription() or ""
                        lower_a = acodec_raw.lower()
                        if any(k in lower_a for k in ("dolby", "ac3", "ac-3", "eac3", "e-ac-3", "dd+", "atmos", "dts")):
                            is_dolby = True
                        if "eac3" in lower_a or "dd+" in lower_a or "e-ac-3" in lower_a:
                            acodec = "E-AC3"
                        elif "ac3" in lower_a or "ac-3" in lower_a or "dolby" in lower_a:
                            acodec = "AC3"
                        elif "aac" in lower_a:
                            acodec = "AAC"
                        elif "mp3" in lower_a:
                            acodec = "MP3"
                        elif "dts" in lower_a:
                            acodec = "DTS"
                        elif "flac" in lower_a:
                            acodec = "FLAC"
                        elif acodec_raw:
                            acodec = acodec_raw[:7].strip()
            except Exception:
                pass

        if not acodec:
            if "ac3" in title_lower or "dolby" in title_lower or "5.1" in title_lower:
                acodec = "AC3"
                is_dolby = True
            else:
                acodec = "AAC"

        # Frame rate
        if framerate > 0:
            fps_val = framerate / \
                1000.0 if framerate > 1000 else float(framerate)
            if fps_val.is_integer():
                fps_str = f"{int(fps_val)} fps"
            else:
                fps_str = f"{fps_val:.1f} fps"
        elif "60fps" in title_lower or "60 fps" in title_lower:
            fps_str = "60 fps"
        elif "50fps" in title_lower or "50 fps" in title_lower:
            fps_str = "50 fps"
        else:
            fps_str = "50 fps"

        # Update Badge Widgets
        if "badge_quality" in self and self["badge_quality"]:
            self["badge_quality"].setText(quality)
            self["badge_quality"].show()
        if "badge_res" in self and self["badge_res"]:
            self["badge_res"].setText(res_str)
            self["badge_res"].show()
        if "badge_fps" in self and self["badge_fps"]:
            self["badge_fps"].setText(fps_str)
            self["badge_fps"].show()
        if "badge_vcodec" in self and self["badge_vcodec"]:
            self["badge_vcodec"].setText(v_short)
            self["badge_vcodec"].show()
        if "badge_acodec" in self and self["badge_acodec"]:
            self["badge_acodec"].setText(acodec)
            self["badge_acodec"].show()
        if "badge_dolby" in self and self["badge_dolby"]:
            if is_dolby:
                self["badge_dolby"].setText("Dolby")
                self["badge_dolby"].show()
            else:
                self["badge_dolby"].hide()

    def update_progress(self):
        # Update live clock in top right
        self["time"].setText(time.strftime("%H:%M:%S"))

        if not self.is_current_stream():
            return
        service = self.session.nav.getCurrentService()
        if service:
            self.update_stream_info(service)

            seekable = service.seek()
            if seekable:
                length = seekable.getLength()
                position = seekable.getPlayPosition()
                if not position[0] and not length[0]:
                    l_sec = length[1] // 90000
                    p_sec = position[1] // 90000
                    if l_sec > 0:
                        pct = int((p_sec / l_sec) * 100)
                        self["progress"].setValue(pct)
                        self["current_time"].setText(self.format_time(p_sec))
                        self["total_time"].setText(self.format_time(l_sec))

                        # Move Android-style scrubber knob
                        if "knob" in self and getattr(self["knob"], "instance", None):
                            if getattr(self, "is_wqhd_mode", False):
                                bar_start_x = 520
                                bar_width = 1707
                                knob_y = 174
                                knob_half = 15
                            else:
                                bar_start_x = 390
                                bar_width = 1280
                                knob_y = 131
                                knob_half = 11

                            knob_x = bar_start_x + \
                                int((p_sec * bar_width) // l_sec) - knob_half
                            min_x = bar_start_x - knob_half
                            max_x = bar_start_x + bar_width - knob_half
                            knob_x = max(min_x, min(max_x, knob_x))
                            self["knob"].instance.move(ePoint(knob_x, knob_y))
                            self["knob"].show()
                    else:
                        self["progress"].setValue(0)
                        self["current_time"].setText("Live")
                        self["total_time"].setText("")
                        if "knob" in self and getattr(self["knob"], "instance", None):
                            self["knob"].hide()

                    if position[1] > 0:
                        self.confirm_playback()

    def open_quick_seek_right(self):
        self.session.openWithCallback(
            self.on_seek_dialog_closed, QuickSeekDialog, initial_direction=1)

    def open_quick_seek_left(self):
        self.session.openWithCallback(
            self.on_seek_dialog_closed, QuickSeekDialog, initial_direction=-1)

    def on_seek_dialog_closed(self, result):
        if not result:
            return
        direction, minutes = result
        if minutes > 0:
            self.jump_time(direction * minutes)

    def seek_to_start(self):
        self.show_infobar(5000)
        service = self.session.nav.getCurrentService()
        if service:
            seekable = service.seek()
            if seekable:
                seekable.seekTo(0)
                self["status"].setText("Seek to 00:00:00 (Start)")
                self.update_progress()

    def jump_time(self, minutes):
        self.show_infobar(5000)
        pts_jump = minutes * 60 * 90000
        service = self.session.nav.getCurrentService()
        if service:
            seekable = service.seek()
            if seekable:
                length = seekable.getLength()
                position = seekable.getPlayPosition()
                if not position[0] and not length[0]:
                    target = max(0, min(position[1] + pts_jump, length[1]))
                    seekable.seekTo(target)
                    dir_str = "forward" if minutes > 0 else "backward"
                    self["status"].setText(
                        f"Jumped {dir_str} {abs(minutes)} min")
                    self.update_progress()

    def toggle_pause(self):
        if self.is_paused:
            self.resume_playback()
        else:
            self.pause_playback()

    def pause_playback(self):
        service = self.session.nav.getCurrentService()
        if not service:
            return
        pauseable = service.pause()
        if not pauseable:
            return
        pauseable.pause()
        self.is_paused = True
        self["player_controls"].setText("Resume: Play/Pause | Stop: Exit")
        self["status"].setText("Paused")
        self.show_infobar(0)

    def resume_playback(self):
        service = self.session.nav.getCurrentService()
        if not service:
            return
        pauseable = service.pause()
        if not pauseable:
            return
        if self.is_paused:
            pauseable.unpause()
            self.is_paused = False
            self["player_controls"].setText(
                "OK: Hide InfoBar   |   < >: Quick Seek   |   0: Start   |   Play/Pause: Toggle")
            self["status"].setText("Playing")
            self.show_infobar(6000)

    def show_infobar(self, timeout=6000):
        self.hide_timer.stop()
        self.infobar_visible = True
        self.show()
        if timeout > 0:
            self.hide_timer.start(timeout, True)

    def hide_infobar(self):
        self.hide_timer.stop()
        if not self.is_paused:
            self.infobar_visible = False
            self.hide()

    def toggle_infobar(self):
        if getattr(self, "infobar_visible", False):
            self.hide_infobar()
        else:
            self.show_infobar(6000)

    def stop_and_exit(self):
        self.is_stopping = True
        self.startup_timer.stop()
        self.progress_timer.stop()
        self.hide_timer.stop()
        try:
            self.subtitle_timer.stop()
            if getattr(self, "sub_overlay", None):
                self.sub_overlay.hide()
                if hasattr(self.session, "deleteDialog"):
                    self.session.deleteDialog(self.sub_overlay)
                self.sub_overlay = None
        except Exception:
            pass
        try:
            if getattr(self, "subtitle_window", None):
                self.subtitle_window.hide()
                if hasattr(self.session, "deleteDialog"):
                    self.session.deleteDialog(self.subtitle_window)
                self.subtitle_window = None
        except Exception:
            pass
        self.session.nav.stopService()
        if self.last_service:
            self.session.nav.playService(self.last_service)
        self.close()

    def time_to_ms(self, time_str):
        try:
            time_str = time_str.replace('.', ',')
            h, m, s, ms = map(int, re.split('[:,]', time_str))
            return (h * 3600 + m * 60 + s) * 1000 + ms
        except Exception as e:
            write_log(f"SimplePlayerScreen time_to_ms error on '{time_str}': {e}")
            return 0

    def load_srt_cues(self, srt_path):
        self.srt_cues = []
        self.srt_index = 0
        write_log(f"SimplePlayerScreen loading subtitle file: {srt_path}")
        try:
            with open(srt_path, 'r', encoding='utf-8-sig', errors='ignore') as f:
                content = f.read().replace('\r\n', '\n')

            content = content.replace('\u200e', '').replace('\u200f', '').replace(
                '\u202a', '').replace('\u202b', '').replace('\u202c', '')

            blocks = re.split(r'\n\s*\n', content)
            for block in blocks:
                lines = [line.strip()
                         for line in block.strip().split('\n') if line.strip()]
                if len(lines) >= 2:
                    time_line_idx = -1
                    for i, line in enumerate(lines):
                        if '-->' in line:
                            time_line_idx = i
                            break

                    if time_line_idx != -1 and time_line_idx + 1 < len(lines):
                        time_match = re.search(
                            r'(\d{2}:\d{2}:\d{2}[,\.]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[,\.]\d{3})', lines[time_line_idx])
                        if time_match:
                            start_ms = self.time_to_ms(time_match.group(1))
                            end_ms = self.time_to_ms(time_match.group(2))
                            text = "\n".join(lines[time_line_idx + 1:])
                            text = re.sub(r'<[^>]+>', '', text)
                            self.srt_cues.append((start_ms, end_ms, text))

            write_log(
                f"SimplePlayerScreen parsed {len(self.srt_cues)} subtitle cues into memory.")
            return len(self.srt_cues) > 0
        except Exception as e:
            write_log(f"SimplePlayerScreen load_srt_cues error: {e}")
            return False

    def subtitle_tick(self):
        if not self.srt_cues or getattr(self, "sub_overlay", None) is None:
            return

        try:
            service = self.session.nav.getCurrentService()
            seek = service.seek() if service else None
            pos = seek.getPlayPosition() if seek else None

            if not pos or pos[0]:
                return

            current_ms = max(0, int(pos[1] or 0) // 90)
        except Exception:
            return

        cues = self.srt_cues
        idx = max(0, min(self.srt_index, len(cues) - 1))

        while idx < len(cues) and cues[idx][1] < current_ms:
            idx += 1
        while idx > 0 and cues[idx - 1][0] > current_ms:
            idx -= 1

        self.srt_index = idx
        text = ""

        if idx < len(cues):
            start, end, body = cues[idx]
            if start <= current_ms <= end:
                text = body

        try:
            if getattr(self, "last_srt_text", None) != text:
                self.last_srt_text = text
                if text:
                    if getattr(self, "sub_overlay", None):
                        self.sub_overlay["subtitles"].setText(text)
                        self.sub_overlay.show()
                else:
                    if getattr(self, "sub_overlay", None):
                        self.sub_overlay["subtitles"].setText("")
                        self.sub_overlay.hide()
        except Exception:
            pass

    def select_audio_language(self, lang):
        """Select an audio track matching lang code (used by VSTREAMPlayer)."""
        if not lang:
            return False
        aliases = {
            "fr": ("fr", "fra", "fre", "french", "vf"),
            "en": ("en", "eng", "english", "vo"),
        }
        code = str(lang).strip().lower()[:2]
        wanted = aliases.get(code, (code,))
        try:
            service = self.session.nav.getCurrentService()
            audio = service and service.audioTracks()
            if not audio:
                return False
            count = audio.getNumberOfTracks()
            for idx in range(count):
                info = audio.getTrackInfo(idx)
                if not info:
                    continue
                t_lang = str(info.getLanguage() or "").strip().lower()
                t_desc = str(info.getDescription() or "").strip().lower()
                haystack = f"{t_lang} {t_desc}"
                if any(tok == t_lang or tok in haystack.split() or tok in t_desc for tok in wanted):
                    audio.selectTrack(idx)
                    write_log(f"SimplePlayerScreen selected audio track {idx} ({haystack.strip()}) for '{lang}'")
                    return True
        except Exception as e:
            write_log(f"SimplePlayerScreen select_audio_language error: {e}")
        return False

    def open_subtitle_menu(self):
        from Screens.ChoiceBox import ChoiceBox

        list_options = []
        list_options.append(("None", "disable"))

        service = self.session.nav.getCurrentService()
        subtitle = service and service.subtitle()
        subs = subtitle and subtitle.getSubtitleList()

        if subs and len(subs) > 0:
            for idx, track in enumerate(subs):
                lang = f"Track {idx + 1}"
                try:
                    if len(track) > 4 and track[4]:
                        lang = track[4]
                    elif len(track) > 2 and track[2]:
                        lang = track[2]
                except Exception:
                    pass
                list_options.append((f"Embedded: {lang}", ("embedded", idx)))
        else:
            list_options.append(("No embedded subtitle tracks (0)", "none"))

        try:
            subdl_on = config.plugins.mystreamer.subdl_enabled.value
        except Exception:
            subdl_on = True

        if subdl_on:
            list_options.append(("Download subtitles (SubDL)", "subdl"))

        list_options.append(("enigma2 subtitle menu", "e2_menu"))

        self.session.openWithCallback(
            self.subtitle_choice_made, ChoiceBox, title="Select subtitle track", list=list_options)

    def subtitle_choice_made(self, choice):
        if not choice:
            return
        action = choice[1]

        service = self.session.nav.getCurrentService()
        subtitle = service and service.subtitle()

        if action == "disable":
            if subtitle:
                if getattr(self, "subtitle_window", None):
                    try:
                        subtitle.disableSubtitles(self.subtitle_window.instance)
                        self.subtitle_window.hide()
                    except Exception:
                        pass
                try:
                    subtitle.disableSubtitles(self.instance)
                except Exception:
                    pass
            self.external_sub_path = None
            self.srt_cues = []
            if getattr(self, "subtitle_timer", None):
                self.subtitle_timer.stop()
            if getattr(self, "sub_overlay", None):
                self.sub_overlay["subtitles"].setText("")
                self.sub_overlay.hide()

        elif isinstance(action, tuple) and action[0] == "embedded":
            if subtitle:
                subs = subtitle.getSubtitleList()
                if subs and len(subs) > action[1]:
                    if not getattr(self, "subtitle_window", None):
                        try:
                            from Screens.SubtitleDisplay import SubtitleDisplay
                            self.subtitle_window = self.session.instantiateDialog(SubtitleDisplay)
                            if not hasattr(self.subtitle_window, "shown"):
                                self.subtitle_window.shown = False
                        except Exception:
                            self.subtitle_window = None
                    if getattr(self, "subtitle_window", None):
                        try:
                            subtitle.enableSubtitles(self.subtitle_window.instance, subs[action[1]])
                            self.subtitle_window.show()
                        except Exception as e:
                            write_log(f"SimplePlayerScreen enable embedded subtitle error: {e}")

        elif action == "subdl":
            from .subtitles import MyStreamerSubdlSearchScreen
            search_title = getattr(self, "title_str", "") or self["title"].getText()
            media_type = "movie"
            season_num = None
            episode_num = None

            # Check if title has season/episode patterns
            match = re.search(r'(?:S|Season\s*)(\d+)\s*(?:E|Ep|Episode\s*)(\d+)', search_title, re.IGNORECASE)
            if not match:
                match = re.search(r'الموسم\s*(\d+).*?الحلقة\s*(\d+)', search_title)
            if match:
                media_type = "tv"
                try:
                    season_num = int(match.group(1))
                    episode_num = int(match.group(2))
                except Exception:
                    pass

            api_key = read_subdl_api_key()
            if not api_key:
                try:
                    api_key = config.plugins.mystreamer.subdl_api_key.value.strip()
                except Exception:
                    api_key = ""

            if not api_key:
                from Screens.MessageBox import MessageBox
                self.session.open(
                    MessageBox,
                    "No SubDL API Key found!\n\nPlease insert your SubDL API key alone in:\n"
                    "1. File: mystreamer_subdl_api.txt (in plugin folder)\n"
                    "2. File: /etc/enigma2/mystreamer/mystreamer_subdl_api.txt\n"
                    "OR in Plugin Settings -> SubDL API Key",
                    MessageBox.TYPE_WARNING,
                    timeout=8
                )
                return

            self.session.openWithCallback(
                self.on_external_sub_downloaded,
                MyStreamerSubdlSearchScreen,
                search_title,
                api_key,
                media_type=media_type,
                season_num=season_num,
                episode_num=episode_num
            )

        elif action == "e2_menu":
            try:
                from Screens.AudioSelection import SubtitleSelection
                self.session.open(SubtitleSelection, self)
            except Exception:
                pass

    def on_external_sub_downloaded(self, srt_path=None):
        write_log(f"SimplePlayerScreen external subtitle downloaded: {srt_path}")
        if srt_path and os.path.exists(srt_path):
            service = self.session.nav.getCurrentService()
            subtitle = service and service.subtitle()
            if subtitle:
                if getattr(self, "subtitle_window", None):
                    try:
                        subtitle.disableSubtitles(self.subtitle_window.instance)
                        self.subtitle_window.hide()
                    except Exception:
                        pass
                try:
                    subtitle.disableSubtitles(self.instance)
                except Exception:
                    pass

            if self.load_srt_cues(srt_path):
                self.external_sub_path = srt_path
                self.last_srt_text = None
                self.subtitle_timer.start(150, False)
                self.hide_infobar()
