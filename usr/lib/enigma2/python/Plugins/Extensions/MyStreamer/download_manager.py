# -*- coding: utf-8 -*-
"""Background download manager and Downloader screen for MyStreamer."""
import os
import time
import threading
import urllib.error
import urllib.parse
import urllib.request

try:
    from enigma import (  # type: ignore
        RT_HALIGN_LEFT,
        RT_HALIGN_RIGHT,
        RT_VALIGN_CENTER,
        eListboxPythonMultiContent,
        eTimer,
        gFont,
        ePoint,
        eSize,
    )
    from Components.ActionMap import ActionMap
    from Components.config import config
    from Components.Label import Label
    from Components.MenuList import MenuList
    from Screens.Screen import Screen
    from Screens.MessageBox import MessageBox
    from Tools.LoadPixmap import LoadPixmap
except ImportError:
    # Desktop test environment fallback
    RT_HALIGN_LEFT = 0
    RT_HALIGN_RIGHT = 1
    RT_VALIGN_CENTER = 2
    eListboxPythonMultiContent = None
    eTimer = None
    gFont = None
    ePoint = None
    eSize = None
    ActionMap = None
    config = None
    Label = None
    MenuList = None

    class Screen(dict):
        def __init__(self, session=None):
            dict.__init__(self)
            self.onLayoutFinish = []
            self.onClose = []

        def close(self, *args, **kwargs):
            pass

    MessageBox = None
    LoadPixmap = None

from .res_utils import get_adapted_skin, scale_coord, is_wqhd

try:
    from PIL import Image, ImageDraw, ImageChops
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

CACHE_FILE = "/etc/enigma2/mystreamer/download_query.txt"
IMG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "img")
SEL_DOWNLOADER_PATH = os.path.join(IMG_DIR, "sel_downloader.png")
SEL_DOWNLOADER_WQHD_PATH = os.path.join(IMG_DIR, "sel_downloader_wqhd.png")
_ROUNDED_PROGRESS_CACHE = {}


def _get_cache_dir():
    d = "/tmp/mystreamer_cache"
    try:
        if not os.path.exists(d):
            os.makedirs(d, exist_ok=True)
        return d
    except Exception:
        import tempfile
        td = os.path.join(tempfile.gettempdir(), "mystreamer_cache")
        try:
            os.makedirs(td, exist_ok=True)
        except Exception:
            pass
        return td


def get_rounded_progress_pixmap(pct, theme_color_int=0x15DBD4, width=1710, height=20):
    """Generate or retrieve a cached pill-shaped progress bar pixmap with smooth rounded corners."""
    if not HAS_PIL or LoadPixmap is None:
        return None

    pct = max(0, min(100, int(pct)))
    cache_key = (pct, theme_color_int, width, height)
    if cache_key in _ROUNDED_PROGRESS_CACHE:
        return _ROUNDED_PROGRESS_CACHE[cache_key]

    cache_dir = _get_cache_dir()
    file_path = os.path.join(
        cache_dir, f"pbar_{theme_color_int:06X}_{pct}_{width}_{height}.png"
    )

    if not os.path.exists(file_path):
        try:
            scale = 2
            sw, sh = width * scale, height * scale
            radius = sh // 2

            im = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
            draw = ImageDraw.Draw(im)

            bg_rgb = (24, 26, 36)
            border_rgb = (54, 58, 78)
            draw.rounded_rectangle(
                [0, 0, sw - 1, sh - 1],
                radius=radius,
                fill=(*bg_rgb, 255),
                outline=(*border_rgb, 255),
                width=scale,
            )

            if pct > 0:
                fill_w = int((sw - 2 * scale) * (pct / 100.0))
                if fill_w > 0:
                    r = (theme_color_int >> 16) & 0xFF
                    g = (theme_color_int >> 8) & 0xFF
                    b = theme_color_int & 0xFF
                    theme_rgb = (r, g, b)

                    fill_img = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
                    fill_draw = ImageDraw.Draw(fill_img)
                    fill_draw.rounded_rectangle(
                        [
                            scale,
                            scale,
                            scale + max(sh - 2 * scale, fill_w),
                            sh - scale - 1,
                        ],
                        radius=radius - scale,
                        fill=(*theme_rgb, 255),
                    )

                    mask = Image.new("L", (sw, sh), 0)
                    mask_draw = ImageDraw.Draw(mask)
                    mask_draw.rounded_rectangle(
                        [
                            scale,
                            scale,
                            sw - scale - 1,
                            sh - scale - 1,
                        ],
                        radius=radius - scale,
                        fill=255,
                    )

                    clip = Image.new("L", (sw, sh), 0)
                    clip_draw = ImageDraw.Draw(clip)
                    clip_draw.rectangle([0, 0, scale + fill_w, sh], fill=255)

                    final_mask = ImageChops.multiply(mask, clip)
                    im.paste(fill_img, (0, 0), final_mask)

            final = im.resize((width, height), Image.Resampling.LANCZOS)
            final.save(file_path, "PNG")
        except Exception:
            return None

    try:
        pix = LoadPixmap(file_path)
        if pix:
            _ROUNDED_PROGRESS_CACHE[cache_key] = pix
            return pix
    except Exception:
        pass

    return None


def get_download_theme_color_hex():
    """Retrieve the integer hex color matching MyStreamer's glow setting."""
    try:
        from .config import config as my_cfg
        color_key = my_cfg.plugins.mystreamer.glow_color.value
        colors = {
            "purple": 0x735DF3,
            "cyan": 0x15DBD4,
            "gold": 0xFFB800,
            "red": 0xE50914,
            "blue": 0x0084FF,
            "green": 0x00E676,
            "white": 0xFFFFFF,
        }
        return colors.get(color_key, 0x15DBD4)
    except Exception:
        return 0x15DBD4


def get_glow_hex():
    """Return hex string for skin elements."""
    try:
        from .config import config as my_cfg
        color_key = my_cfg.plugins.mystreamer.glow_color.value
        colors = {
            "purple": "#735DF3",
            "cyan": "#15DBD4",
            "gold": "#FFB800",
            "red": "#E50914",
            "blue": "#0084FF",
            "green": "#00E676",
            "white": "#FFFFFF",
        }
        return colors.get(color_key, "#15DBD4")
    except Exception:
        return "#15DBD4"


def build_download_entry(job):
    """Construct multi-content list entry for a download job."""
    pct = int(job.downloaded / job.total * 100) if job.total > 0 else 0
    dl_mb = job.downloaded / 1048576.0
    tot_mb = job.total / 1048576.0
    speed_text = job.get_speed_text()

    if job.status == "Downloading":
        if job.total > 0:
            status_text = f"{dl_mb:.1f} MB / {tot_mb:.1f} MB ({pct}%)  [{speed_text}]"
        else:
            status_text = f"{dl_mb:.1f} MB downloaded  [{speed_text}]"
    elif job.status == "Completed":
        status_text = f"[Completed] {dl_mb:.1f} MB"
    elif job.status == "Paused":
        status_text = f"[Paused] {dl_mb:.1f} MB / {tot_mb:.1f} MB ({pct}%)"
    elif job.status == "Stopped":
        status_text = f"[Stopped] {dl_mb:.1f} MB"
    else:
        status_text = f"[{job.status}] {dl_mb:.1f} MB / {tot_mb:.1f} MB"

    res = [{"job": job}]
    if eListboxPythonMultiContent:
        theme_color = get_download_theme_color_hex()
        # Title text (Font 0 = 28px)
        res.append((
            eListboxPythonMultiContent.TYPE_TEXT,
            scale_coord(25), scale_coord(14), scale_coord(
                1150), scale_coord(42), 0,
            RT_HALIGN_LEFT | RT_VALIGN_CENTER,
            job.title, 0xFFFFFF, 0xFFFFFF
        ))
        # Status / progress text (Font 1 = 22px, selected = white)
        res.append((
            eListboxPythonMultiContent.TYPE_TEXT,
            scale_coord(1190), scale_coord(
                14), scale_coord(545), scale_coord(42), 1,
            RT_HALIGN_RIGHT | RT_VALIGN_CENTER,
            status_text, theme_color, 0xFFFFFF
        ))
        # Pill-shaped progress bar with smooth rounded corners
        pbar_pix = get_rounded_progress_pixmap(
            pct, theme_color, scale_coord(1710), scale_coord(20))
        if pbar_pix:
            res.append((
                eListboxPythonMultiContent.TYPE_PIXMAP_ALPHABLEND,
                scale_coord(25), scale_coord(
                    68), scale_coord(1710), scale_coord(20),
                pbar_pix
            ))
        else:
            # Fallback to standard rectangular progress
            res.append((
                eListboxPythonMultiContent.TYPE_PROGRESS,
                scale_coord(25), scale_coord(
                    68), scale_coord(1710), scale_coord(20),
                pct, 1,
                theme_color, theme_color,
                0x222228, 0x222228
            ))
    return res


class DownloadJob:
    """Represents a single background download task."""

    def __init__(self, url, dest_path, title, headers=None, initial_status="Queued"):
        self.url = url
        self.dest_path = dest_path
        self.title = title
        self.headers = headers or {}
        self.status = initial_status
        self.downloaded = 0
        self.total = 0
        self.speed = 0.0
        self.stop_event = threading.Event()
        self.thread = None

        if os.path.exists(self.dest_path):
            try:
                self.downloaded = os.path.getsize(self.dest_path)
            except Exception:
                self.downloaded = 0

    def get_speed_text(self):
        """Format current download speed."""
        if self.speed <= 0 or self.status != "Downloading":
            return "-- KB/s"
        if self.speed >= 1048576:
            return f"{self.speed / 1048576.0:.2f} MB/s"
        return f"{self.speed / 1024.0:.0f} KB/s"

    def start(self):
        """Start or resume background download."""
        if self.status in ["Downloading", "Completed"]:
            return
        self.stop_event.clear()
        self.status = "Downloading"
        self.thread = threading.Thread(
            target=self._download_worker, daemon=True)
        self.thread.start()

    def pause(self):
        """Pause active download."""
        if self.status == "Downloading":
            self.status = "Paused"
            self.stop_event.set()

    def stop(self):
        """Stop active download."""
        self.status = "Stopped"
        self.stop_event.set()

    def _download_worker(self):
        """Worker thread supporting resumable HTTP download or m3u8 playlist streams."""
        try:
            # Check for m3u8 playlist
            clean_url = self.url.split("#")[0].split("?")[0].lower()
            if clean_url.endswith(".m3u8"):
                self._download_m3u8_stream()
                return

            from .config import get_current_user_agent
            ua = get_current_user_agent()
            req_headers = {"User-Agent": ua}
            req_headers.update(self.headers)

            if os.path.exists(self.dest_path):
                self.downloaded = os.path.getsize(self.dest_path)
                if self.downloaded > 0:
                    req_headers["Range"] = f"bytes={self.downloaded}-"
            else:
                self.downloaded = 0

            # Strip fragments for HTTP request
            target_url = self.url.split("#")[0]
            req = urllib.request.Request(target_url, headers=req_headers)

            with urllib.request.urlopen(req, timeout=20) as resp:
                code = resp.getcode()
                if code in (200, 206):
                    cl = int(resp.headers.get("Content-Length", 0))
                    if code == 200:
                        mode = "wb"
                        self.downloaded = 0
                        self.total = cl
                    else:
                        mode = "ab"
                        self.total = self.downloaded + cl

                    last_time = time.time()
                    bytes_since_last = 0

                    with open(self.dest_path, mode) as out_f:
                        while not self.stop_event.is_set():
                            chunk = resp.read(65536)
                            if not chunk:
                                if not self.stop_event.is_set():
                                    self.status = "Completed"
                                    if os.path.exists(self.dest_path):
                                        self.downloaded = os.path.getsize(
                                            self.dest_path)
                                        self.total = self.downloaded
                                break
                            out_f.write(chunk)
                            chunk_len = len(chunk)
                            self.downloaded += chunk_len
                            bytes_since_last += chunk_len

                            now = time.time()
                            elapsed = now - last_time
                            if elapsed >= 1.0:
                                self.speed = bytes_since_last / elapsed
                                bytes_since_last = 0
                                last_time = now

        except urllib.error.HTTPError as e:
            if e.code == 416:
                # File already fully downloaded
                self.status = "Completed"
                if os.path.exists(self.dest_path):
                    self.total = os.path.getsize(self.dest_path)
                    self.downloaded = self.total
            else:
                self.status = f"Error: HTTP {e.code}"
        except Exception as e:
            if not self.stop_event.is_set():
                self.status = f"Error: {str(e)[:25]}"

        self.speed = 0.0

    def _download_m3u8_stream(self):
        """Download HLS .m3u8 playlist segments as a single .ts file."""
        try:
            from .config import get_current_user_agent
            ua = get_current_user_agent()
            req_headers = {"User-Agent": ua}
            req_headers.update(self.headers)

            target_url = self.url.split("#")[0]
            req = urllib.request.Request(target_url, headers=req_headers)
            with urllib.request.urlopen(req, timeout=15) as resp:
                m3u8_content = resp.read().decode("utf-8", "ignore")

            lines = [line.strip()
                     for line in m3u8_content.splitlines() if line.strip()]

            # Handle master playlist: look for sub-playlist
            sub_playlists = [pl_line for pl_line in lines if not pl_line.startswith(
                "#") and ".m3u8" in pl_line.lower()]
            if sub_playlists:
                sub_url = urllib.parse.urljoin(target_url, sub_playlists[-1])
                req = urllib.request.Request(sub_url, headers=req_headers)
                with urllib.request.urlopen(req, timeout=15) as resp:
                    m3u8_content = resp.read().decode("utf-8", "ignore")
                lines = [line.strip()
                         for line in m3u8_content.splitlines() if line.strip()]
                target_url = sub_url

            segments = [seg_line for seg_line in lines if not seg_line.startswith("#")]
            if not segments:
                self.status = "Error: No segments found"
                return

            self.total = len(segments) * 1048576  # Approximate 1MB per segment
            mode = "ab" if os.path.exists(self.dest_path) else "wb"
            if mode == "ab":
                self.downloaded = os.path.getsize(self.dest_path)
            else:
                self.downloaded = 0

            with open(self.dest_path, mode) as out_f:
                for seg_line in segments:
                    if self.stop_event.is_set():
                        break
                    seg_url = urllib.parse.urljoin(target_url, seg_line)
                    seg_req = urllib.request.Request(
                        seg_url, headers=req_headers)
                    with urllib.request.urlopen(seg_req, timeout=15) as s_resp:
                        seg_data = s_resp.read()
                        out_f.write(seg_data)
                        self.downloaded += len(seg_data)

            if not self.stop_event.is_set():
                self.status = "Completed"
                self.total = self.downloaded

        except Exception as e:
            if not self.stop_event.is_set():
                self.status = f"Error: {str(e)[:25]}"
        self.speed = 0.0


class DownloadEngine:
    """Singleton managing all download tasks."""
    jobs = []
    _loaded = False
    _lock = threading.Lock()

    @classmethod
    def load_jobs(cls):
        """Load registered jobs from disk cache."""
        with cls._lock:
            if cls._loaded:
                return
            cls._loaded = True
            try:
                folder = os.path.dirname(CACHE_FILE)
                if folder and not os.path.exists(folder):
                    os.makedirs(folder, exist_ok=True)
                if os.path.exists(CACHE_FILE):
                    with open(CACHE_FILE, "r", encoding="utf-8") as f:
                        for line in f:
                            parts = line.strip().split(" | ")
                            if len(parts) >= 2:
                                filename = parts[0]
                                url = parts[1]
                                title = parts[2] if len(parts) > 2 else filename.rsplit(".", 1)[
                                    0].replace("_", " ")
                                last_status = parts[3] if len(
                                    parts) > 3 else "Paused"
                                cls._add_internal(
                                    url, filename, title, initial_status=last_status, auto_start=False)
            except Exception:
                pass

    @classmethod
    def save_jobs(cls):
        """Save jobs list to disk cache."""
        with cls._lock:
            try:
                folder = os.path.dirname(CACHE_FILE)
                if folder and not os.path.exists(folder):
                    os.makedirs(folder, exist_ok=True)
                with open(CACHE_FILE, "w", encoding="utf-8") as f:
                    for job in cls.jobs:
                        filename = os.path.basename(job.dest_path)
                        st = job.status if job.status in [
                            "Completed", "Paused", "Stopped"] else "Paused"
                        f.write(
                            f"{filename} | {job.url} | {job.title} | {st}\n")
            except Exception:
                pass

    @classmethod
    def _add_internal(cls, url, filename, title, headers=None, initial_status="Queued", auto_start=False):
        dest_dir = "/media/hdd/movie/"
        try:
            if config and hasattr(config.plugins, "mystreamer") and hasattr(config.plugins.mystreamer, "download_location"):
                dest_dir = config.plugins.mystreamer.download_location.value
        except Exception:
            pass

        try:
            if not os.path.exists(dest_dir):
                os.makedirs(dest_dir, exist_ok=True)
        except Exception:
            dest_dir = "/tmp/"

        dest_path = os.path.join(dest_dir, filename)

        # Check if already present
        for existing in cls.jobs:
            if existing.dest_path == dest_path or existing.url == url:
                if auto_start:
                    existing.start()
                return existing

        job = DownloadJob(url, dest_path, title,
                          headers=headers, initial_status=initial_status)
        cls.jobs.append(job)
        if auto_start:
            job.start()
        return job

    @classmethod
    def add_job(cls, url, filename, title, headers=None, auto_start=True):
        """Public method to register and start a new download."""
        cls.load_jobs()
        job = cls._add_internal(url, filename, title,
                                headers=headers, auto_start=auto_start)
        cls.save_jobs()
        return job

    @classmethod
    def remove_job(cls, job, delete_file=False):
        """Remove a job from manager, optionally deleting local file."""
        job.stop()
        if job in cls.jobs:
            cls.jobs.remove(job)
            cls.save_jobs()
        if delete_file and os.path.exists(job.dest_path):
            try:
                os.remove(job.dest_path)
            except Exception:
                pass


class DownloaderScreen(Screen):
    """Full-screen modern Download Manager for MyStreamer."""

    def __init__(self, session):
        self.session = session
        DownloadEngine.load_jobs()

        glow_hex = get_glow_hex()
        bg_pix = os.path.join(IMG_DIR, "bg.png")
        if not os.path.exists(bg_pix):
            bg_pix = "/usr/lib/enigma2/python/Plugins/Extensions/MyStreamer/img/bg.png"
        bg_clause = f'<ePixmap position="0,0" size="1920,1080" zPosition="-1" pixmap="{bg_pix}" alphatest="off" />\n' if os.path.exists(
            bg_pix) else ""
        if is_wqhd() and os.path.exists(SEL_DOWNLOADER_WQHD_PATH):
            sel_pix = SEL_DOWNLOADER_WQHD_PATH
        elif os.path.exists(SEL_DOWNLOADER_PATH):
            sel_pix = SEL_DOWNLOADER_PATH
        else:
            sel_pix = ""

        self.skin = get_adapted_skin(f"""
        <screen name="DownloaderScreen" position="center,center" size="1920,1080" title="Download Manager" backgroundColor="#101015" flags="wfNoBorder">
            {bg_clause}
            <eLabel position="0,0" size="1920,4" backgroundColor="{glow_hex}" zPosition="10" />
            <widget name="provider_name" position="80,18" size="700,32" font="Regular;24" foregroundColor="{glow_hex}" transparent="1" zPosition="5" />
            <widget name="clock" position="1580,20" size="260,36" font="Regular;30" foregroundColor="{glow_hex}" transparent="1" />
            <widget name="title_label" position="80,55" size="1300,60" font="Regular;42" foregroundColor="{glow_hex}" transparent="1" />
            <widget name="dest_label" position="80,118" size="1760,32" font="Regular;20" foregroundColor="#888888" transparent="1" />

            <eLabel position="74,154" size="1772,762" backgroundColor="#151722" cornerRadius="10" zPosition="0" />
            <widget name="list" position="80,160" size="1760,750" itemHeight="110" scrollbarMode="showNever" transparent="0" backgroundColor="#151722" zPosition="1" selectionPixmap="{sel_pix}" />

            <eLabel position="1848,160" size="6,750" zPosition="2" backgroundColor="#2b2626" cornerRadius="3" />
            <widget name="scrollbar_thumb" position="1848,160" size="6,100" backgroundColor="{glow_hex}" zPosition="3" transparent="0" cornerRadius="3" />

            <widget name="info" position="80,925" size="1760,36" font="Regular;22" foregroundColor="#AAAAAA" halign="center" transparent="1" />

            <!-- Colored action buttons in LukaTV Style -->
            <eLabel position="80,1005" size="250,50" backgroundColor="#1a222c" cornerRadius="8" zPosition="1" />
            <eLabel position="80,1049" size="250,6" backgroundColor="#e53935" cornerRadius="3" zPosition="2" />
            <widget name="key_red" position="80,1005" size="250,44" font="Regular;24" halign="center" valign="center" foregroundColor="#FFFFFF" transparent="1" zPosition="3" />

            <eLabel position="350,1005" size="250,50" backgroundColor="#1a222c" cornerRadius="8" zPosition="1" />
            <eLabel position="350,1049" size="250,6" backgroundColor="#43a047" cornerRadius="3" zPosition="2" />
            <widget name="key_green" position="350,1005" size="250,44" font="Regular;24" halign="center" valign="center" foregroundColor="#FFFFFF" transparent="1" zPosition="3" />

            <eLabel position="620,1005" size="250,50" backgroundColor="#1a222c" cornerRadius="8" zPosition="1" />
            <eLabel position="620,1049" size="250,6" backgroundColor="#fdd835" cornerRadius="3" zPosition="2" />
            <widget name="key_yellow" position="620,1005" size="250,44" font="Regular;24" halign="center" valign="center" foregroundColor="#FFFFFF" transparent="1" zPosition="3" />

            <eLabel position="890,1005" size="250,50" backgroundColor="#1a222c" cornerRadius="8" zPosition="1" />
            <eLabel position="890,1049" size="250,6" backgroundColor="#1e88e5" cornerRadius="3" zPosition="2" />
            <widget name="key_blue" position="890,1005" size="250,44" font="Regular;24" halign="center" valign="center" foregroundColor="#FFFFFF" transparent="1" zPosition="3" />
        </screen>
        """)

        Screen.__init__(self, session)

        self["title_label"] = Label("MyStreamer — Media Downloader")
        self["provider_name"] = Label("MyStreamer Downloader")
        self["clock"] = Label("")

        dest_dir = "/media/hdd/movie/"
        try:
            if config and hasattr(config.plugins, "mystreamer") and hasattr(config.plugins.mystreamer, "download_location"):
                dest_dir = config.plugins.mystreamer.download_location.value
        except Exception:
            pass
        self["dest_label"] = Label(f"Save Path: {dest_dir}")
        self["info"] = Label(
            "GREEN: Start/Resume | YELLOW: Pause | BLUE: Stop | RED: Delete")

        self["key_red"] = Label("Delete")
        self["key_green"] = Label("Start/Resume")
        self["key_yellow"] = Label("Pause")
        self["key_blue"] = Label("Stop")
        self["scrollbar_thumb"] = Label()

        self["list"] = MenuList([], enableWrapAround=True,
                                content=eListboxPythonMultiContent)
        if hasattr(self["list"], "l") and self["list"].l:
            self["list"].l.setFont(0, gFont("Regular", scale_coord(28)))
            self["list"].l.setFont(1, gFont("Regular", scale_coord(22)))
            self["list"].l.setItemHeight(scale_coord(110))

        if hasattr(self["list"], "onSelectionChanged"):
            self["list"].onSelectionChanged.append(self.update_scrollbar)

        self["actions"] = ActionMap(["ColorActions", "SetupActions", "OkCancelActions"], {
            "cancel": self.close,
            "red": self.delete_job,
            "green": self.resume_job,
            "yellow": self.pause_job,
            "blue": self.stop_job,
            "ok": self.toggle_job_action,
        }, -1)

        self.clock_timer = eTimer()
        self.clock_timer.callback.append(self.update_clock)

        self.refresh_timer = eTimer()
        self.refresh_timer.callback.append(self.update_list)

        self.onLayoutFinish.extend(
            (self.start_timers, self.update_list, self._apply_selection_pixmap))
        self.onClose.extend((self.clock_timer.stop, self.refresh_timer.stop))

    def _apply_selection_pixmap(self):
        try:
            if hasattr(self["list"], "instance") and self["list"].instance:
                if os.path.exists(SEL_DOWNLOADER_PATH) and LoadPixmap:
                    pix = LoadPixmap(SEL_DOWNLOADER_PATH)
                    if pix and hasattr(self["list"].instance, "setSelectionPixmap"):
                        self["list"].instance.setSelectionPixmap(pix)
                if hasattr(self["list"].instance, "setSelectionEnable"):
                    self["list"].instance.setSelectionEnable(1)
        except Exception:
            pass

    def start_timers(self):
        self.update_clock()
        self.clock_timer.start(1000, False)
        self.refresh_timer.start(1000, False)

    def update_clock(self):
        now_str = time.strftime("%H:%M:%S")
        self["clock"].setText(now_str)

    def update_scrollbar(self):
        if not self.get("scrollbar_thumb") or not getattr(self["scrollbar_thumb"], "instance", None):
            return
        total = len(DownloadEngine.jobs)
        visible = 6
        if total <= visible:
            self["scrollbar_thumb"].hide()
        else:
            self["scrollbar_thumb"].show()
            track_h = scale_coord(750)
            thumb_height = max(scale_coord(40), int(
                track_h * (visible / float(total))))
            scroll_range = track_h - thumb_height
            try:
                idx = self["list"].getSelectedIndex()
            except Exception:
                idx = 0
            percent = float(idx) / float(total - 1) if total > 1 else 0
            thumb_y = scale_coord(160) + int(percent * scroll_range)
            self["scrollbar_thumb"].instance.move(
                ePoint(scale_coord(1848), thumb_y))
            self["scrollbar_thumb"].instance.resize(
                eSize(scale_coord(6), thumb_height))

    def update_list(self):
        list_data = []
        for job in DownloadEngine.jobs:
            list_data.append(build_download_entry(job))
        self["list"].setList(list_data)
        self.update_scrollbar()

        if not DownloadEngine.jobs:
            self["info"].setText(
                "No downloads in queue. Start downloads from any movie or episode detail screen.")

    def toggle_job_action(self):
        sel = self["list"].getCurrent()
        if sel and len(sel) > 0 and isinstance(sel[0], dict) and "job" in sel[0]:
            job = sel[0]["job"]
            if job.status == "Downloading":
                job.pause()
            else:
                job.start()
            self.update_list()

    def resume_job(self):
        sel = self["list"].getCurrent()
        if sel and len(sel) > 0 and isinstance(sel[0], dict) and "job" in sel[0]:
            job = sel[0]["job"]
            job.start()
            self.update_list()

    def pause_job(self):
        sel = self["list"].getCurrent()
        if sel and len(sel) > 0 and isinstance(sel[0], dict) and "job" in sel[0]:
            job = sel[0]["job"]
            job.pause()
            self.update_list()

    def stop_job(self):
        sel = self["list"].getCurrent()
        if sel and len(sel) > 0 and isinstance(sel[0], dict) and "job" in sel[0]:
            job = sel[0]["job"]
            job.stop()
            self.update_list()

    def delete_job(self):
        sel = self["list"].getCurrent()
        if sel and len(sel) > 0 and isinstance(sel[0], dict) and "job" in sel[0]:
            job = sel[0]["job"]
            DownloadEngine.remove_job(job)
            self.update_list()
