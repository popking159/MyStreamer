# -*- coding: utf-8 -*-
import io
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request
import zipfile

from Components.ActionMap import ActionMap
from Components.config import config
from Components.Label import Label
from Components.MenuList import MenuList
from Screens.MessageBox import MessageBox
from Screens.Screen import Screen
from twisted.internet import reactor  # type: ignore

try:
    from enigma import (  # type: ignore
        eListboxPythonMultiContent,
        gFont,
        RT_HALIGN_LEFT,
        RT_VALIGN_CENTER,
    )
except ImportError:
    eListboxPythonMultiContent = None
    gFont = None
    RT_HALIGN_LEFT = 0
    RT_VALIGN_CENTER = 4

from .config import read_subdl_api_key, write_log, get_current_user_agent
from .res_utils import get_adapted_skin, scale_coord

SUBDL_LOG_FILE = "/tmp/subdl_search.log"


def write_subdl_log(tag, message):
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] [{tag}] {message}\n"
    try:
        with open(SUBDL_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line)
    except Exception as e:
        print(f"[SubDL Log File Error] {e}")
    try:
        write_log(f"[SubDL] [{tag}] {message}")
    except Exception:
        pass


def write_subdl_session_start(query_info):
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    header = (
        f"\n{'='*75}\n"
        f"[{ts}] --- NEW SUBDL SEARCH SESSION ---\n"
        f"Target: {query_info}\n"
        f"{'='*75}\n"
    )
    try:
        with open(SUBDL_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(header)
    except Exception:
        pass
    try:
        write_log(f"[SubDL] --- NEW SUBDL SEARCH SESSION --- Target: {query_info}")
    except Exception:
        pass


def get_ssl_context():
    import ssl
    try:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return ctx
    except Exception:
        return None


def build_subdl_entry(item_data, width=850, height=50):
    lang = str(item_data.get("lang", "UNK")).upper()
    rel_name = str(item_data.get("rel_name", "Subtitle"))
    display_text = f"[{lang}]  {rel_name}"

    w = scale_coord(width - 40)
    h = scale_coord(height)
    x = scale_coord(20)
    y = 0

    res = [item_data]
    if eListboxPythonMultiContent is not None:
        res.append((
            eListboxPythonMultiContent.TYPE_TEXT,
            x, y, w, h,
            0,
            RT_HALIGN_LEFT | RT_VALIGN_CENTER,
            display_text
        ))
    else:
        res.append(display_text)
    return res


def build_sub_menu_entry(item_data, width=850, height=50):
    title = str(item_data.get("title", ""))
    w = scale_coord(width - 40)
    h = scale_coord(height)
    x = scale_coord(20)
    y = 0

    res = [item_data]
    if eListboxPythonMultiContent is not None:
        res.append((
            eListboxPythonMultiContent.TYPE_TEXT,
            x, y, w, h,
            0,
            RT_HALIGN_LEFT | RT_VALIGN_CENTER,
            title
        ))
    else:
        res.append(title)
    return res


SUB_MENU_SKIN = """
<screen name="MyStreamerSubtitleMenu" position="center,center" size="1000,660" title="Subtitles" backgroundColor="transparent" flags="wfNoBorder">
    <!-- Outer Card Background with Rounded Border and Accent Header -->
    <eLabel position="0,0" size="1000,660" backgroundColor="#252732" cornerRadius="24" zPosition="-3" />
    <eLabel position="3,3" size="994,654" backgroundColor="#12131A" cornerRadius="22" zPosition="-2" />
    <eLabel position="3,3" size="994,80" backgroundColor="{glow_hex}" cornerRadius="22" zPosition="-1" />
    <eLabel position="3,60" size="994,25" backgroundColor="{glow_hex}" zPosition="-1" />

    <!-- Title Label -->
    <widget name="title_label" position="25,12" size="950,58" font="Regular;32" halign="center" valign="center" transparent="1" foregroundColor="#FFFFFF" zPosition="2" />

    <!-- Subtitle Results List (850x400 with 50px itemHeight) -->
    <widget name="list" position="75,100" size="850,400" scrollbarMode="showNever" transparent="1" itemHeight="50" zPosition="2" />

    <!-- Info / Status Bar -->
    <widget name="info" position="35,518" size="930,35" font="Regular;22" halign="center" valign="center" transparent="1" foregroundColor="#00C8FF" zPosition="2" />

    <!-- Bottom Buttons in LukaTV Style: RED (Exit) and GREEN (Action) -->
    <eLabel position="240,575" size="230,50" backgroundColor="#1a222c" cornerRadius="8" zPosition="1" />
    <eLabel position="240,619" size="230,6" backgroundColor="#e53935" cornerRadius="3" zPosition="2" />
    <widget name="key_red" position="240,575" size="230,44" font="Regular;24" halign="center" valign="center" foregroundColor="#FFFFFF" transparent="1" zPosition="3" />

    <eLabel position="530,575" size="230,50" backgroundColor="#1a222c" cornerRadius="8" zPosition="1" />
    <eLabel position="530,619" size="230,6" backgroundColor="#43a047" cornerRadius="3" zPosition="2" />
    <widget name="key_green" position="530,575" size="230,44" font="Regular;24" halign="center" valign="center" foregroundColor="#FFFFFF" transparent="1" zPosition="3" />
</screen>
"""


def get_glow_hex():
    try:
        from .ui import get_glow_hex as ui_get_glow_hex
        return ui_get_glow_hex()
    except Exception:
        return "#735DF3"


class MyStreamerSubtitleMenu(Screen):
    def __init__(self, session, stream_title, media_type="movie", season_num=None, episode_num=None, series_name=None):
        glow_hex = get_glow_hex()
        raw_skin = SUB_MENU_SKIN.replace("{glow_hex}", glow_hex)
        self.skin = get_adapted_skin(raw_skin)

        Screen.__init__(self, session)
        self.session = session
        self.stream_title = stream_title
        self.media_type = media_type or "movie"
        self.season_num = season_num
        self.episode_num = episode_num
        self.series_name = series_name
        self.api_key = self.get_subdl_key()

        self["title_label"] = Label("Subtitles Menu")
        self["info"] = Label("Select a subtitle option")
        self["key_red"] = Label("Exit")
        self["key_green"] = Label("Select")

        self.list_data = []
        if eListboxPythonMultiContent is not None:
            self["list"] = MenuList([], enableWrapAround=True, content=eListboxPythonMultiContent)
            self["list"].l.setFont(0, gFont("Regular", scale_coord(24)))
            self["list"].l.setItemHeight(scale_coord(50))
        else:
            self["list"] = MenuList([])
            try:
                self["list"].l.setItemHeight(scale_coord(50))
            except Exception:
                pass

        self["actions"] = ActionMap(["SetupActions", "ColorActions", "DirectionActions"], {
            "ok": self.item_selected,
            "green": self.item_selected,
            "cancel": self.close,
            "red": self.close,
            "up": self.move_up,
            "down": self.move_down
        }, -1)

        self.onLayoutFinish.append(self.populate_menu)

    def move_up(self):
        self["list"].instance.moveSelection(self["list"].instance.moveUp)

    def move_down(self):
        self["list"].instance.moveSelection(self["list"].instance.moveDown)

    def get_subdl_key(self):
        return read_subdl_api_key()

    def populate_menu(self):
        self.list_data = []
        rendered_items = []

        try:
            subdl_enabled = config.plugins.mystreamer.subdl_enabled.value
        except Exception:
            subdl_enabled = True

        if subdl_enabled:
            if self.api_key:
                entry = {"type": "search_subdl", "title": "Download from SubDL"}
            else:
                entry = {"type": "error", "title": "Download from SubDL (No API Key)"}
            self.list_data.append(entry)
            rendered_items.append(build_sub_menu_entry(entry))

        if os.path.exists("/tmp/mystreamer_sub.srt"):
            entry = {
                "type": "local_srt",
                "title": "Load Local Subtitle (/tmp/mystreamer_sub.srt)",
                "path": "/tmp/mystreamer_sub.srt"
            }
            self.list_data.append(entry)
            rendered_items.append(build_sub_menu_entry(entry))

        self["list"].setList(rendered_items)

    def item_selected(self):
        current = self["list"].getCurrent()
        if not current:
            return
        if isinstance(current, (list, tuple)) and len(current) > 0:
            item_data = current[0] if isinstance(current[0], dict) else self.list_data[self["list"].getSelectedIndex()]
        else:
            idx = self["list"].getSelectedIndex()
            if idx < 0 or idx >= len(self.list_data):
                return
            item_data = self.list_data[idx]

        if item_data["type"] == "search_subdl":
            self.session.openWithCallback(
                self.on_download_complete,
                MyStreamerSubdlSearchScreen,
                self.stream_title,
                self.api_key,
                media_type=self.media_type,
                season_num=self.season_num,
                episode_num=self.episode_num,
                series_name=self.series_name
            )
        elif item_data["type"] == "error":
            self.session.open(
                MessageBox,
                "No SubDL API Key found!\n\n"
                "Please insert your SubDL API key in:\n"
                "1. Plugin Settings -> SubDL API Key\n"
                "OR\n"
                "2. File: /etc/enigma2/mystreamer/subdl_key\n"
                "   (e.g. subdl_key:YOUR_API_KEY)",
                MessageBox.TYPE_WARNING,
                timeout=8
            )
        elif item_data["type"] == "local_srt":
            self.close(item_data["path"])

    def on_download_complete(self, downloaded_path=None):
        if downloaded_path:
            self.close(downloaded_path)


class MyStreamerSubdlSearchScreen(Screen):
    def __init__(self, session, query, api_key=None, media_type="movie", season_num=None, episode_num=None, series_name=None):
        glow_hex = get_glow_hex()
        raw_skin = SUB_MENU_SKIN.replace("{glow_hex}", glow_hex)
        self.skin = get_adapted_skin(raw_skin)

        Screen.__init__(self, session)
        self.session = session
        self.query = query
        self.api_key = api_key or read_subdl_api_key()
        self.media_type = media_type or "movie"
        self.season_num = season_num
        self.episode_num = episode_num
        self.series_name = series_name
        self.raw_results = []
        self.is_403 = False

        try:
            self.sub_lang = config.plugins.mystreamer.subdl_language.value
        except Exception:
            self.sub_lang = "ar"

        self["title_label"] = Label("Searching SubDL...")
        self["info"] = Label("Fetching results...")
        self["key_red"] = Label("Exit")
        self["key_green"] = Label("Download")

        self.list_data = []
        if eListboxPythonMultiContent is not None:
            self["list"] = MenuList([], enableWrapAround=True, content=eListboxPythonMultiContent)
            self["list"].l.setFont(0, gFont("Regular", scale_coord(24)))
            self["list"].l.setItemHeight(scale_coord(50))
        else:
            self["list"] = MenuList([])
            try:
                self["list"].l.setItemHeight(scale_coord(50))
            except Exception:
                pass

        self["actions"] = ActionMap(["SetupActions", "ColorActions", "DirectionActions"], {
            "ok": self.download_selected,
            "green": self.download_selected,
            "cancel": self.close,
            "red": self.close,
            "up": self.move_up,
            "down": self.move_down
        }, -1)

        self.onLayoutFinish.append(self.start_search)

    def move_up(self):
        self["list"].instance.moveSelection(self["list"].instance.moveUp)

    def move_down(self):
        self["list"].instance.moveSelection(self["list"].instance.moveDown)

    def start_search(self):
        if not getattr(self, "api_key", None):
            self.api_key = read_subdl_api_key()

        if not self.api_key:
            write_subdl_log("CONFIG ERROR", "No SubDL API Key found! Search aborted.")
            self["info"].setText("Error: No SubDL API Key configured.")
            self.session.openWithCallback(
                lambda _: self.close(),
                MessageBox,
                "No SubDL API Key found!\n\n"
                "Please insert your SubDL API key in:\n"
                "1. Plugin Settings -> SubDL API Key\n"
                "OR\n"
                "2. File: /etc/enigma2/mystreamer/subdl_key",
                MessageBox.TYPE_WARNING,
                timeout=8
            )
            return

        raw_query = str(self.query or "Unknown").strip()
        media_type = getattr(self, "media_type", "movie") or "movie"
        season_num = getattr(self, "season_num", None)
        episode_num = getattr(self, "episode_num", None)
        series_name = getattr(self, "series_name", None)

        # Parse title, season, episode, year
        try:
            from .backdrop_resolver import parse_tv_info, parse_movie_info, is_tv_item
            if is_tv_item(raw_query) or media_type == "tv":
                tv_data = parse_tv_info(raw_query)
                media_type = "tv"
                clean_query = tv_data.get("series_title") or raw_query
                year = tv_data.get("year")
                if season_num is None:
                    season_num = tv_data.get("season")
                if episode_num is None:
                    episode_num = tv_data.get("episode")
            else:
                mov_data = parse_movie_info(raw_query)
                clean_query = mov_data.get("title") or raw_query
                year = mov_data.get("year")
        except Exception:
            clean_query = raw_query
            year = None

        # Clean release dots/dashes
        clean_query = re.sub(r'(?<=[a-zA-Z0-9])\.(?=[a-zA-Z0-9])', ' ', clean_query)
        clean_query = ' '.join(clean_query.split()).strip()
        if not clean_query:
            clean_query = raw_query

        self.clean_query = clean_query
        self.year = year
        self.media_type = media_type
        self.season_num = season_num
        self.episode_num = episode_num

        session_target = f"Title='{clean_query}', Type='{media_type}'"
        if media_type == "tv":
            session_target += f", Season={season_num}, Episode={episode_num}"
        session_target += f", Year='{year or 'None'}', Lang='{self.sub_lang.upper()}'"

        write_subdl_session_start(session_target)

        ui_status = f"Searching: {clean_query}"
        if media_type == "tv":
            se_part = []
            if season_num is not None:
                se_part.append(f"S{season_num:02d}")
            if episode_num is not None:
                se_part.append(f"E{episode_num:02d}")
            if se_part:
                ui_status += f" {''.join(se_part)}"
        ui_status += f" ({self.sub_lang.upper()})..."

        self["info"].setText(ui_status)
        threading.Thread(
            target=self._search_thread,
            args=(clean_query, year, media_type, season_num, episode_num)
        ).start()

    def _search_thread(self, clean_query, year=None, media_type="movie", season_num=None, episode_num=None):
        results = []

        def execute_query(url_to_fetch, log_description):
            write_subdl_log("SUBDL LINK USED", url_to_fetch)
            try:
                req = urllib.request.Request(
                    url_to_fetch, headers={"User-Agent": get_current_user_agent()}
                )
                with urllib.request.urlopen(req, timeout=12, context=get_ssl_context()) as response:
                    resp_bytes = response.read()
                    data = json.loads(resp_bytes.decode('utf-8'))
                    subs = data.get("subtitles") or []
                    return subs
            except Exception as e:
                if "403" in str(e):
                    self.is_403 = True
                    write_subdl_log("AUTH ERROR", "SubDL API returned 403 Forbidden! API key is missing or invalid.")
                write_subdl_log("API ERROR", f"{log_description} request failed: {e}")
                return []

        base_url = "https://api.subdl.com/api/v1/subtitles"
        lang_param = f"&languages={self.sub_lang.upper()}"

        if media_type == "tv":
            params = f"?api_key={self.api_key}&film_name={urllib.parse.quote(clean_query)}&type=tv{lang_param}"
            if season_num is not None:
                params += f"&season_number={season_num}"
            if episode_num is not None:
                params += f"&episode_number={episode_num}"
            if year:
                params_with_year = params + f"&year={year}"
                results = execute_query(base_url + params_with_year, "Primary TV with year")
            if not results:
                results = execute_query(base_url + params, "Primary TV without year")

            if not results and season_num is not None and episode_num is not None:
                fb_season_url = f"{base_url}?api_key={self.api_key}&film_name={urllib.parse.quote(clean_query)}&type=tv&season_number={season_num}{lang_param}"
                results = execute_query(fb_season_url, f"Fallback TV Season {season_num}")

            if not results:
                fb_tv_url = f"{base_url}?api_key={self.api_key}&film_name={urllib.parse.quote(clean_query)}&type=tv{lang_param}"
                results = execute_query(fb_tv_url, "Fallback TV show only")

            if not results:
                simplified = re.split(r'[:\-&–—]', clean_query)[0].strip()
                if simplified and len(simplified) >= 3 and simplified.lower() != clean_query.lower():
                    fb_simp_params = f"?api_key={self.api_key}&film_name={urllib.parse.quote(simplified)}&type=tv{lang_param}"
                    if season_num is not None:
                        fb_simp_params += f"&season_number={season_num}"
                    if episode_num is not None:
                        fb_simp_params += f"&episode_number={episode_num}"
                    results = execute_query(base_url + fb_simp_params, f"Fallback simplified TV '{simplified}'")

            if not results:
                fb_gen_url = f"{base_url}?api_key={self.api_key}&film_name={urllib.parse.quote(clean_query)}{lang_param}"
                results = execute_query(fb_gen_url, "Fallback General Search")

        else:
            year_param = f"&year={year}" if year else ""
            url = f"{base_url}?api_key={self.api_key}&film_name={urllib.parse.quote(clean_query)}{lang_param}{year_param}"
            results = execute_query(url, "Primary Movie with year")

            if not results and year:
                fb_no_year = f"{base_url}?api_key={self.api_key}&film_name={urllib.parse.quote(clean_query)}{lang_param}"
                results = execute_query(fb_no_year, "Fallback Movie without year")

            if not results:
                simplified = re.split(r'[:\-&–—]', clean_query)[0].strip()
                if simplified and len(simplified) >= 3 and simplified.lower() != clean_query.lower():
                    fb_simp_url = f"{base_url}?api_key={self.api_key}&film_name={urllib.parse.quote(simplified)}{lang_param}"
                    results = execute_query(fb_simp_url, f"Fallback simplified Movie '{simplified}'")

        if results:
            write_subdl_log("ITEMS FOUND", f"Total items found: {len(results)}")
            for idx, item in enumerate(results):
                lang = (item.get('language') or item.get('lang') or 'UNK').upper()
                rel_name = item.get('release_name') or item.get('name') or 'Subtitle'
                sub_url = item.get('url') or ''
                s_val = item.get('season') or item.get('season_number')
                e_val = item.get('episode') or item.get('episode_number')
                extra = f" (S{s_val}E{e_val})" if (s_val is not None or e_val is not None) else ""
                write_subdl_log("ITEMS FOUND", f"  #{idx + 1} [{lang}] {rel_name}{extra} | URL: {sub_url}")
        else:
            write_subdl_log("ITEMS FOUND", f"0 items found for '{clean_query}'.")

        self.raw_results = results
        reactor.callFromThread(self.update_list)

    def update_list(self):
        self.list_data = []
        rendered_items = []
        if not self.raw_results:
            self["title_label"].setText("No Subtitles Found")
            if getattr(self, "is_403", False):
                self["info"].setText("Error 403: Invalid or missing SubDL API key!")
                self.session.open(
                    MessageBox,
                    "SubDL API Error: 403 Forbidden!\n\n"
                    "Your SubDL API key is missing or invalid.\n"
                    "Please insert your SubDL API key alone in:\n"
                    "1. File: mystreamer_subdl_api.txt (in plugin folder)\n"
                    "2. File: /etc/enigma2/mystreamer/mystreamer_subdl_api.txt\n"
                    "OR in Plugin Settings -> SubDL API Key",
                    MessageBox.TYPE_ERROR,
                    timeout=8
                )
            else:
                self["info"].setText("0 results found. Check /tmp/subdl_search.log for details.")
            self["list"].setList([])
        else:
            self["title_label"].setText(f"Subtitles Found ({len(self.raw_results)})")
            self["info"].setText("Press GREEN or OK to download and apply subtitle")
            for sub in self.raw_results:
                lang = (sub.get('language') or sub.get('lang') or 'UNK').upper()
                rel_name = sub.get('release_name') or sub.get('name') or 'Subtitle'
                sub_url = sub.get('url') or ''
                s_val = sub.get('season') or sub.get('season_number')
                e_val = sub.get('episode') or sub.get('episode_number')
                extra = f" (S{s_val}E{e_val})" if (s_val is not None or e_val is not None) else ""

                item_data = {
                    "url": sub_url,
                    "rel_name": f"{rel_name}{extra}",
                    "lang": lang
                }
                self.list_data.append(item_data)
                rendered_items.append(build_subdl_entry(item_data))

        self["list"].setList(rendered_items)

    def download_selected(self):
        current = self["list"].getCurrent()
        if not current:
            return
        if isinstance(current, (list, tuple)) and len(current) > 0:
            item_data = current[0] if isinstance(current[0], dict) else getattr(self, "list_data", [{}])[self["list"].getSelectedIndex()]
        else:
            idx = self["list"].getSelectedIndex()
            if idx < 0 or idx >= len(self.list_data):
                return
            item_data = self.list_data[idx]

        sub_url = item_data.get("url")
        if not sub_url:
            return

        rel_name = item_data.get("rel_name", "Unknown")
        lang = item_data.get("lang", "UNK")
        idx = self["list"].getSelectedIndex()
        write_subdl_log("ITEM SELECTED", f"#{idx + 1} [{lang}] {rel_name} | URL: {sub_url}")

        self["info"].setText("Downloading and extracting subtitle...")
        threading.Thread(target=self._download_thread, args=(sub_url, rel_name)).start()

    def _download_thread(self, url_suffix, rel_name=""):
        if url_suffix.startswith("http://") or url_suffix.startswith("https://"):
            primary_url = url_suffix
        else:
            if not url_suffix.startswith("/"):
                url_suffix = "/" + url_suffix
            primary_url = f"https://dl.subdl.com{url_suffix}"

        write_subdl_log("DOWNLOADING", f"Target requested URL: {primary_url}")

        clean_url = primary_url.split("?")[0]
        key = getattr(self, "api_key", "") or read_subdl_api_key() or ""

        candidates = []
        if clean_url != primary_url:
            candidates.append(clean_url)
        candidates.append(primary_url)
        if key and "?" not in primary_url:
            candidates.append(f"{primary_url}?api_key={key}")
        if clean_url.endswith(".zip"):
            extless = clean_url[:-4]
            if extless not in candidates:
                candidates.append(extless)
            if key:
                auth_extless = f"{extless}?api_key={key}"
                if auth_extless not in candidates:
                    candidates.append(auth_extless)

        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
            "Referer": "https://subdl.com/",
            "Accept": "text/html,application/xhtml+xml,application/xml,application/zip,*/*",
            "Accept-Language": "en-US,en;q=0.9",
        }
        if key:
            headers["x-api-key"] = key

        raw_payload = None
        last_error = None

        for cand_idx, target_url in enumerate(candidates, 1):
            write_subdl_log("DOWNLOADING", f"Candidate #{cand_idx}/{len(candidates)}: {target_url}")
            for attempt in range(1, 3):
                try:
                    req = urllib.request.Request(target_url, headers=headers)
                    with urllib.request.urlopen(req, timeout=15, context=get_ssl_context()) as response:
                        data = response.read()
                        if data and len(data) > 0:
                            raw_payload = data
                            write_subdl_log(
                                "DOWNLOAD SUCCESS",
                                f"Candidate #{cand_idx} succeeded on attempt {attempt}: {len(data)} bytes received."
                            )
                            break
                except Exception as e:
                    last_error = e
                    err_msg = str(e)
                    write_subdl_log(
                        "DOWNLOAD ATTEMPT FAILED",
                        f"Candidate #{cand_idx} attempt {attempt} failed: {err_msg}"
                    )
                    if any(k in err_msg for k in ("500", "429", "timeout", "timed out")):
                        if attempt < 2:
                            time.sleep(1.5)
                    else:
                        break

            if raw_payload:
                break

        success_path = None
        error_detail = None

        if not raw_payload:
            error_detail = str(last_error or "Download failed")
            write_subdl_log("DOWNLOAD ERROR", f"All download candidates failed. Last error: {error_detail}")
        else:
            try:
                extracted_bytes = None
                extracted_name = None

                is_zip = False
                try:
                    if zipfile.is_zipfile(io.BytesIO(raw_payload)) or raw_payload.startswith(b"PK"):
                        is_zip = True
                except Exception:
                    is_zip = False

                if is_zip:
                    with zipfile.ZipFile(io.BytesIO(raw_payload)) as z:
                        srt_files = [f for f in z.namelist() if f.lower().endswith(('.srt', '.vtt'))]
                        if srt_files:
                            preferred = [f for f in srt_files if f.lower().endswith('.srt')]
                            if not preferred:
                                preferred = srt_files
                            largest_srt = max(preferred, key=lambda f: z.getinfo(f).file_size)
                            extracted_name = largest_srt
                            extracted_bytes = z.read(largest_srt)
                        else:
                            write_subdl_log("DOWNLOAD ERROR", "ZIP archive downloaded but contains no .srt or .vtt files.")
                            error_detail = "ZIP archive contains no subtitles."
                else:
                    extracted_bytes = raw_payload
                    extracted_name = "direct_subtitle.srt"

                if extracted_bytes:
                    # Fix Arabic Windows-1256 / UTF-8 Encodings
                    try:
                        text = extracted_bytes.decode('utf-8')
                    except UnicodeDecodeError:
                        try:
                            text = extracted_bytes.decode('windows-1256')
                        except Exception:
                            try:
                                text = extracted_bytes.decode('iso-8859-6')
                            except Exception:
                                text = extracted_bytes.decode('latin-1', errors='ignore')

                    # Remove unicode BOM and invisible RTL unicode markers
                    text = text.replace('\ufeff', '').replace('\u200e', '').replace('\u200f', '').replace('\u202a', '').replace('\u202b', '').replace('\u202c', '')

                    out_path = "/tmp/mystreamer_sub.srt"
                    with open(out_path, "w", encoding="utf-8") as out_f:
                        out_f.write(text)

                    success_path = out_path
                    write_subdl_log(
                        "DOWNLOAD COMPLETE",
                        f"Saved '{extracted_name}' ({len(text)} chars) to {out_path} - SUCCESS"
                    )
            except Exception as e:
                error_detail = str(e)
                write_subdl_log("DOWNLOAD ERROR", f"Failed extracting subtitle: {e}")

        reactor.callFromThread(self._download_done, success_path, error_detail)

    def _download_done(self, path, error_msg=None):
        if path:
            self.session.openWithCallback(
                lambda r: self.close(path),
                MessageBox,
                "Subtitle downloaded and applied successfully!",
                MessageBox.TYPE_INFO,
                timeout=3
            )
        else:
            msg = "Error downloading subtitle from SubDL."
            if error_msg:
                if "500" in error_msg:
                    msg += (
                        "\n\nSubDL server returned HTTP 500 (Server busy / Database timeout).\n"
                        "Please try again in a few seconds."
                    )
                elif "403" in error_msg:
                    msg += (
                        "\n\nSubDL returned 403 Forbidden.\n"
                        "Please verify your API key in Settings."
                    )
                else:
                    msg += f"\n\nDetails: {error_msg}"
            msg += "\n\nCheck /tmp/subdl_search.log for full details."
            self.session.open(
                MessageBox,
                msg,
                MessageBox.TYPE_ERROR,
                timeout=8
            )
