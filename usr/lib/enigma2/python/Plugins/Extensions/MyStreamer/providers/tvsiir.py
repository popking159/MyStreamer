# -*- coding: utf-8 -*-
"""
TvSiir (Sir TV) Provider for MyStreamer.
Scrapes live football matches, tournament fixtures, and resolves
direct HLS (m3u8) streams from SirTV / Hes-Goals streaming infrastructure.
Includes an embedded local HLS proxy to strip fake JPEG transport headers (0x44f2 bytes)
on-the-fly for flawless native playback on Enigma2 (GStreamer & Exteplayer3).
"""

import base64
import hashlib
import http.server
import json
import random
import re
import socketserver
import string
import threading
import time
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log

BASE_URL = "https://tvsiir.co"
PLAYER_HOST = "n1.sirftv.com"
DEFAULT_PID = "87350"
DEFAULT_XOR_KEY = "k9f2m7x1"
JPEG_STRIP_OFFSET = 0x44f2  # 17650 bytes dummy JPEG prefix

session = requests.Session()
adapter = requests.adapters.HTTPAdapter(
    pool_connections=10, pool_maxsize=10, max_retries=3
)
session.mount("http://", adapter)
session.mount("https://", adapter)

# ------------------------------------------------------------------------------
# LOCAL HLS PROXY SERVER (STRIPS FAKE JPEG PREFIX ON-THE-FLY)
# ------------------------------------------------------------------------------
_PROXY_SERVER = None
_PROXY_PORT = 19888
_PROXY_LOCK = threading.Lock()
_PROXY_SESSION = requests.Session()
_proxy_adapter = requests.adapters.HTTPAdapter(
    pool_connections=25, pool_maxsize=25, max_retries=2
)
_PROXY_SESSION.mount("http://", _proxy_adapter)
_PROXY_SESSION.mount("https://", _proxy_adapter)


class TvsiirProxyHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Silence default stderr logging
        pass

    def do_GET(self):
        try:
            parsed = urllib.parse.urlparse(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            target_url = qs.get("url", [""])[0]
            ref = qs.get("ref", ["https://912acsss8af382.sirtv.top/playerv5.php"])[0]

            if not target_url:
                self.send_response(400)
                self.end_headers()
                return

            req_headers = {
                "User-Agent": get_current_user_agent(),
                "Referer": ref,
                "Origin": "https://912acsss8af382.sirtv.top",
            }

            if parsed.path.endswith("/master.m3u8"):
                resp = _PROXY_SESSION.get(
                    target_url, headers=req_headers, timeout=8, verify=False
                )
                if resp.status_code != 200:
                    self.send_response(resp.status_code)
                    self.end_headers()
                    return

                rewritten_lines = []
                for line in resp.text.splitlines():
                    sline = line.strip()
                    if sline and not sline.startswith("#"):
                        sub_abs = urllib.parse.urljoin(target_url, sline)
                        proxy_sub = (
                            f"http://127.0.0.1:{_PROXY_PORT}/tvsiir/sub.m3u8?"
                            f"url={urllib.parse.quote(sub_abs)}&ref={urllib.parse.quote(ref)}"
                        )
                        rewritten_lines.append(proxy_sub)
                    else:
                        rewritten_lines.append(line)

                body = "\n".join(rewritten_lines).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/vnd.apple.mpegurl")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(body)

            elif parsed.path.endswith("/sub.m3u8"):
                resp = _PROXY_SESSION.get(
                    target_url, headers=req_headers, timeout=8, verify=False
                )
                if resp.status_code != 200:
                    self.send_response(resp.status_code)
                    self.end_headers()
                    return

                rewritten_lines = []
                for line in resp.text.splitlines():
                    sline = line.strip()
                    if sline and not sline.startswith("#"):
                        chunk_abs = urllib.parse.urljoin(target_url, sline)
                        proxy_chunk = (
                            f"http://127.0.0.1:{_PROXY_PORT}/tvsiir/chunk.ts?"
                            f"url={urllib.parse.quote(chunk_abs)}&ref={urllib.parse.quote(ref)}"
                        )
                        rewritten_lines.append(proxy_chunk)
                    else:
                        rewritten_lines.append(line)

                body = "\n".join(rewritten_lines).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/vnd.apple.mpegurl")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(body)

            elif parsed.path.endswith("/chunk.ts"):
                resp = _PROXY_SESSION.get(
                    target_url, headers=req_headers, timeout=8, verify=False
                )
                if resp.status_code != 200:
                    self.send_response(resp.status_code)
                    self.end_headers()
                    return

                data = resp.content
                # Strip dummy JPEG header (0x44f2 = 17650 bytes) if present
                if len(data) > JPEG_STRIP_OFFSET and (
                    data[:2] == b"\xff\xd8" or data[JPEG_STRIP_OFFSET] == 0x47
                ):
                    data = data[JPEG_STRIP_OFFSET:]

                self.send_response(200)
                self.send_header("Content-Type", "video/MP2T")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "public, max-age=3600")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(data)

            else:
                self.send_response(404)
                self.end_headers()

        except Exception as e:
            try:
                write_log(f"TvSiir proxy error: {e}")
                self.send_response(500)
                self.end_headers()
            except Exception:
                pass


class ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def _get_or_start_proxy():
    global _PROXY_SERVER, _PROXY_PORT
    with _PROXY_LOCK:
        if _PROXY_SERVER is not None:
            return _PROXY_PORT

        for port_cand in range(19888, 19920):
            try:
                server = ThreadedHTTPServer(("127.0.0.1", port_cand), TvsiirProxyHandler)
                _PROXY_SERVER = server
                _PROXY_PORT = port_cand
                t = threading.Thread(target=server.serve_forever, daemon=True)
                t.start()
                write_log(f"TvSiir: Local HLS proxy server started on port {port_cand}")
                return _PROXY_PORT
            except Exception as e:
                write_log(f"TvSiir: Port {port_cand} unavailable: {e}")

        return 19888


# ------------------------------------------------------------------------------
# PROVIDER UTILITIES
# ------------------------------------------------------------------------------

def get_headers(referer=None):
    return {
        "User-Agent": get_current_user_agent(),
        "Referer": referer or f"{BASE_URL}/",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "ar,en-US;q=0.8,en;q=0.6",
    }


def _normalize_url(url, base=BASE_URL):
    if not url:
        return ""
    u = str(url).strip()
    if u.startswith("//"):
        return "https:" + u
    if not u.startswith("http://") and not u.startswith("https://"):
        return urllib.parse.urljoin(f"{base}/", u)
    return u


def _request_get(url, referer=None, timeout=10):
    norm_url = _normalize_url(url)
    try:
        resp = session.get(
            norm_url,
            headers=get_headers(referer=referer),
            timeout=timeout,
            verify=False,
        )
        if resp.status_code == 200:
            return resp
        write_log(f"TvSiir _request_get status {resp.status_code} for {norm_url}")
    except Exception as e:
        write_log(f"TvSiir _request_get error on {norm_url}: {e}")
    return None


def clean_title(title):
    if not title:
        return ""
    t = str(title).strip()
    t = re.sub(
        r"[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]", " ", t
    )
    t = re.sub(r"\s+", " ", t).strip()
    return t


def clean_tab_name(name):
    if not name:
        return "سيرفر البث"
    t = re.sub(r"\[flag:[a-z]+\]", "", name).strip()
    label_map = {
        "AR": "تعليق عربي (AR HD)",
        "AR 1": "تعليق عربي 1 (AR 1 HD)",
        "AR 2": "تعليق عربي 2 (AR 2 HD)",
        "AR 3": "تعليق عربي 3 (AR 3 HD)",
        "EN": "تعليق إنجليزي (English HD)",
        "FR": "تعليق فرنسي (French HD)",
        "ES": "تعليق إسباني (Spanish HD)",
    }
    return label_map.get(t.upper(), t)


def _base36encode(number):
    chars = "0123456789abcdefghijklmnopqrstuvwxyz"
    if number == 0:
        return "0"
    res = ""
    n = number
    while n:
        n, i = divmod(n, 36)
        res = chars[i] + res
    return res


def _rnd_str(length=4):
    chars = string.ascii_letters + string.digits
    return "".join(random.choice(chars) for _ in range(length))


def generate_stream_url(path, active_domains, secret_key):
    """
    Constructs the signed streaming CDN endpoint with fresh timestamp, nonce,
    and HMAC-MD5 token based on SirTV / playerv5 player logic.
    """
    if not path or not active_domains or not secret_key:
        return ""

    orig_path = path[1:] if path.startswith("/") else path
    p = orig_path
    if p.startswith("kooora/"):
        p = p[7:]

    if p.startswith("tw/"):
        domain = random.choice(active_domains).rstrip("/")
        return f"{domain}/tw/stream?channel={p[3:]}"
    elif p.startswith("mx/"):
        stream_path = f"kooora/{p[3:]}_mux"
    elif p.startswith("kc/"):
        stream_path = f"kooora/{p[3:]}_kc"
    elif p.startswith("loco/"):
        stream_path = f"kooora/{p[5:]}_loco"
    elif p.startswith("sc/"):
        stream_path = f"kooora/{p[3:]}_sc"
    elif p.startswith("cf/"):
        stream_path = f"kooora/{p[3:]}"
    else:
        stream_path = orig_path

    if stream_path.endswith(".m3u8"):
        stream_path = stream_path[:-5]

    sid = "".join(random.choice("0123456789abcdef") for _ in range(32))
    check_p = stream_path
    if not check_p.startswith("kooora/"):
        check_p = f"kooora/{check_p}"

    to_hash = (check_p + sid + secret_key).encode("utf-8")
    token = hashlib.md5(to_hash).hexdigest().lower()

    now_ts = int(time.time())
    nonce = _rnd_str(4) + _base36encode(now_ts % 100000)

    domain = random.choice(active_domains)
    if not domain.endswith("/"):
        domain += "/"

    return f"{domain}{stream_path}?ts={now_ts}&nonce={nonce}&token={token}&sid={sid}"


def get_categories():
    """Returns main match sections and tournament tabs for TvSiir."""
    write_log("TvSiir fetching categories")
    categories = [
        {
            "title": "مباريات اليوم (Today's Matches)",
            "url": f"{BASE_URL}/live-hd/",
            "icon": "cat_mix.png",
        },
        {
            "title": "بث مباشر HD (Live HD Streams)",
            "url": f"{BASE_URL}/live-hd/",
            "icon": "cat_mix.png",
        },
        {
            "title": "مباريات الغد (Tomorrow's Matches)",
            "url": f"{BASE_URL}/tomorrow-matches/",
            "icon": "cat_mix.png",
        },
        {
            "title": "مباريات الأمس (Yesterday's Matches)",
            "url": f"{BASE_URL}/yesterday-matches/",
            "icon": "cat_mix.png",
        },
        {
            "title": "كورة اون لاين (Kora Online)",
            "url": f"{BASE_URL}/kora-online/",
            "icon": "cat_mix.png",
        },
        {
            "title": "Hes Goals (هيس جول)",
            "url": f"{BASE_URL}/hes-goals/",
            "icon": "cat_mix.png",
        },
    ]
    return categories


def _parse_match_card(card):
    a = card.find("a", href=True)
    if not a:
        return None
    match_url = _normalize_url(a["href"], BASE_URL)

    tm1_el = card.select_one(".TM1 .TM_Name")
    tm2_el = card.select_one(".TM2 .TM_Name")
    tm1 = tm1_el.get_text(strip=True) if tm1_el else ""
    tm2 = tm2_el.get_text(strip=True) if tm2_el else ""

    img1 = card.select_one(".TM1 .TM_Logo img")
    img2 = card.select_one(".TM2 .TM_Logo img")
    logo1 = ""
    logo2 = ""
    if img1:
        raw1 = img1.get("data-src") or img1.get("src") or ""
        if "data:image" in raw1:
            raw1 = img1.get("data-src") or ""
        logo1 = _normalize_url(raw1, BASE_URL)
    if img2:
        raw2 = img2.get("data-src") or img2.get("src") or ""
        if "data:image" in raw2:
            raw2 = img2.get("data-src") or ""
        logo2 = _normalize_url(raw2, BASE_URL)

    time_el = card.find(class_="MT_Time")
    match_time = time_el.get_text(strip=True) if time_el else ""

    res_el = card.find(class_="MT_Result")
    result_txt = res_el.get_text(" ", strip=True) if res_el else ""

    stat_el = card.find(class_="MT_Stat")
    status = stat_el.get_text(strip=True) if stat_el else ""

    card_classes = card.get("class", [])
    is_live = (
        "live" in card_classes
        or "مباشر" in status
        or "'" in status
        or any(ch.isdigit() for ch in status)
    )
    is_finished = "انتهت" in status or "finished" in card_classes

    info_lis = card.select(".MT_Info ul li")
    ch_name = info_lis[0].get_text(strip=True) if len(info_lis) > 0 else ""
    comm = info_lis[1].get_text(strip=True) if len(info_lis) > 1 else ""
    league = info_lis[2].get_text(strip=True) if len(info_lis) > 2 else ""

    match_name = f"{tm1} ضد {tm2}" if (tm1 and tm2) else clean_title(a.get("title") or "مباراة")
    if is_live:
        formatted_title = f"🔴 [مباشر] {match_name} ({result_txt or '0-0'}) - {match_time}"
    elif is_finished:
        formatted_title = f"🏁 [انتهت {result_txt}] {match_name}"
    else:
        formatted_title = f"⏳ [{match_time or 'قريباً'}] {match_name}"

    if league and league != "غير معروف":
        formatted_title += f" | {league}"
    if ch_name and ch_name != "غير معروف":
        formatted_title += f" 📺 {ch_name}"

    poster = logo1 or logo2
    backdrop = logo2 or logo1

    params = {}
    if tm1:
        params["t1"] = tm1
    if tm2:
        params["t2"] = tm2
    if ch_name:
        params["ch"] = ch_name
    if comm:
        params["comm"] = comm
    if league:
        params["lg"] = league
    if match_time:
        params["time"] = match_time
    if result_txt:
        params["score"] = result_txt
    if status:
        params["stat"] = status

    if params:
        sep = "&" if "?" in match_url else "?"
        match_url = f"{match_url}{sep}{urllib.parse.urlencode(params)}"

    status_txt = "مباشر" if is_live else ("انتهت" if is_finished else (status or "لم تبدأ"))

    return {
        "title": formatted_title,
        "original_title": match_name,
        "url": match_url,
        "poster": poster,
        "backdrop": backdrop,
        "year": match_time,
        "duration": ch_name or "90'",
        "quality": "HD",
        "rating": result_txt or ("LIVE" if is_live else "HD"),
        "type": "movie",
        "is_match": True,
        "team1": tm1,
        "team2": tm2,
        "logo1": logo1,
        "logo2": logo2,
        "score": result_txt,
        "match_time": match_time,
        "status": status_txt,
        "is_live": is_live,
        "is_finished": is_finished,
        "channel": ch_name,
        "commentator": comm,
        "league": league,
    }


def get_items_list(url, page=1):
    write_log(f"TvSiir fetching items: {url}")
    items = []

    target_url = url
    if "today-matches" in url:
        target_url = f"{BASE_URL}/live-hd/"

    try:
        resp = _request_get(target_url, referer=f"{BASE_URL}/")
        if not resp:
            # Fallback to root or live-hd
            fallback_url = f"{BASE_URL}/live-hd/" if target_url != f"{BASE_URL}/live-hd/" else f"{BASE_URL}/"
            resp = _request_get(fallback_url, referer=f"{BASE_URL}/")

        if resp and resp.text:
            soup = BeautifulSoup(resp.text, "html.parser")
            cards = soup.select(".AY_Match")
            seen_urls = set()

            for card in cards:
                parsed = _parse_match_card(card)
                if not parsed or parsed["url"] in seen_urls:
                    continue
                seen_urls.add(parsed["url"])
                items.append(parsed)

    except Exception as e:
        write_log(f"TvSiir get_items_list error: {e}")

    write_log(f"TvSiir loaded {len(items)} matches from {url}")
    return items


def get_series_episodes(series_url):
    return []


def _extract_match_ids(url, page_text=None):
    """Extracts match_id (m) and player_id (p) from URL or page HTML."""
    m_id = None
    p_id = DEFAULT_PID

    if "m=" in url:
        parsed = urllib.parse.urlparse(url)
        qs = urllib.parse.parse_qs(parsed.query)
        m_id = qs.get("m", [None])[0]
        p_id = qs.get("p", [DEFAULT_PID])[0]

    if not m_id and page_text:
        m_hes = re.search(r"https?://[^\s'\"<>]*hes-goals[^\s'\"<>]*", page_text)
        if m_hes:
            parsed = urllib.parse.urlparse(m_hes.group(0))
            qs = urllib.parse.parse_qs(parsed.query)
            m_id = qs.get("m", [None])[0]
            p_id = qs.get("p", [DEFAULT_PID])[0]

        if not m_id:
            m_raw = re.search(r"[?&]m=(\d+)", page_text)
            if m_raw:
                m_id = m_raw.group(1)

    return m_id, p_id


def get_movie_details(url):
    write_log(f"TvSiir fetching details: {url}")
    details = {
        "title": "",
        "original_title": "",
        "url": url,
        "poster": "",
        "backdrop": "",
        "plot": "",
        "rating": "LIVE",
        "year": "",
        "genre": "كرة قدم, بث مباشر",
        "quality": "HD",
        "options": [],
        "type": "movie",
    }

    parsed_req = urllib.parse.urlparse(url)
    q_params = urllib.parse.parse_qs(parsed_req.query)

    t1 = q_params.get("t1", [""])[0]
    t2 = q_params.get("t2", [""])[0]
    ch_param = q_params.get("ch", [""])[0]
    comm_param = q_params.get("comm", [""])[0]
    lg_param = q_params.get("lg", [""])[0]
    time_param = q_params.get("time", [""])[0]
    score_param = q_params.get("score", [""])[0]
    stat_param = q_params.get("stat", [""])[0]

    if t1 and t2:
        match_title = f"{t1} ضد {t2}"
    else:
        match_title = "مباراة اليوم بث مباشر"

    details["title"] = match_title
    details["original_title"] = match_title
    details["year"] = time_param
    details["rating"] = score_param or ("LIVE" if stat_param == "مباشر" else "HD")

    plot_parts = []
    if lg_param and lg_param != "غير معروف":
        plot_parts.append(f"البطولة: {lg_param}")
    if ch_param and ch_param != "غير معروف":
        plot_parts.append(f"القناة الناقلة: {ch_param}")
    if comm_param and comm_param != "غير معروف":
        plot_parts.append(f"التعليق: {comm_param}")
    if time_param:
        plot_parts.append(f"التوقيت: {time_param}")
    if score_param:
        plot_parts.append(f"النتيجة: {score_param}")
    plot_parts.append("بث مباشر لمباراة اليوم بدون تقطيع وبأعلى جودة متاحة عبر سيرفرات Sir TV.")
    details["plot"] = "\n".join(plot_parts)

    options = []

    m_id, p_id = _extract_match_ids(url)
    page_text = ""

    if not m_id:
        # Fetch the match page on tvsiir.co to find stream links
        r_page = _request_get(url)
        if r_page:
            page_text = r_page.text
            m_id, p_id = _extract_match_ids(url, page_text=page_text)

    if not m_id:
        write_log(f"TvSiir: could not extract match_id from {url}")
        details["options"] = []
        return details

    player_url = f"https://{PLAYER_HOST}/hard/2908c7d4425d{p_id}.html?match={m_id}"
    write_log(f"TvSiir: fetching player wrapper {player_url}")

    r_wrap = _request_get(player_url, referer=f"{BASE_URL}/")
    if not r_wrap:
        write_log("TvSiir: failed to fetch player wrapper")
        details["options"] = []
        return details

    m_src = re.search(
        r"window\.__playerSrc\s*=\s*'([^']+)'\s*\+\s*encodeURIComponent\(m\)\s*\+\s*'([^']+)'",
        r_wrap.text,
    )
    if not m_src:
        m_src = re.search(r"src\s*=\s*['\"]([^'\"]*playerv5\.php[^'\"]*)['\"]", r_wrap.text)
        stream_page_url = m_src.group(1) if m_src else ""
    else:
        stream_page_url = f"{m_src.group(1)}{m_id}{m_src.group(2)}"

    if not stream_page_url:
        write_log("TvSiir: could not find playerv5 stream_page_url")
        details["options"] = []
        return details

    write_log(f"TvSiir: fetching stream page {stream_page_url}")
    r_stream = _request_get(stream_page_url, referer=player_url)
    if not r_stream:
        write_log("TvSiir: failed to fetch playerv5 stream page")
        details["options"] = []
        return details

    # Extract tabsConfig and secret _s
    m_0x = re.search(r'var _0x="([^"]+)"', r_stream.text)
    m_k = re.search(r'var k="([^"]+)"', r_stream.text)
    xor_key = m_k.group(1) if m_k else DEFAULT_XOR_KEY

    m_e = re.search(r'var _e="([^"]+)"', r_stream.text)
    secret_key = ""
    if m_e:
        try:
            secret_key = base64.b64decode(m_e.group(1)).decode("utf-8")
        except Exception:
            pass

    tabs_config = {}
    if m_0x:
        try:
            raw_d = base64.b64decode(m_0x.group(1))
            k_len = len(xor_key)
            dec_chars = [chr(b ^ ord(xor_key[i % k_len])) for i, b in enumerate(raw_d)]
            tabs_config = json.loads("".join(dec_chars))
        except Exception as e:
            write_log(f"TvSiir tabs_config decode error: {e}")

    active_domains = tabs_config.get("activeDomains", [])
    tabs = tabs_config.get("tabs", [])
    write_log(f"TvSiir: found {len(tabs)} tabs in tabsConfig")

    for idx, tab in enumerate(tabs):
        tab_name = clean_tab_name(tab.get("name") or f"Server {idx + 1}")
        direct_url = tab.get("url") or tab.get("mobile_url")
        tab_path = tab.get("path") or tab.get("mobile_path")

        if direct_url:
            options.append({
                "title": f"[بث مباشر] - {tab_name}",
                "action": "watch",
                "watch_url": direct_url,
                "server": tab_name,
                "host": "SirTV",
                "server_name": f"SirTV - {tab_name}",
                "quality": "HD",
                "size": "LIVE",
            })
        elif tab_path and secret_key and active_domains:
            # Construct resolver URL to generate fresh token at watch time
            watch_params = {
                "path": tab_path,
                "s": secret_key,
                "domains": ",".join(active_domains),
                "ref": stream_page_url,
            }
            token_watch_url = f"{BASE_URL}/stream?{urllib.parse.urlencode(watch_params)}"
            options.append({
                "title": f"[بث مباشر] - {tab_name}",
                "action": "watch",
                "watch_url": token_watch_url,
                "server": tab_name,
                "host": "SirTV",
                "server_name": f"SirTV - {tab_name}",
                "quality": "HD",
                "size": "LIVE",
            })

    # Only fall back to random pools if tabs list is empty
    if not options:
        random_pools = tabs_config.get("random_pools", {})
        for p_name, p_urls in random_pools.items():
            if isinstance(p_urls, list) and p_urls:
                first_pool_url = p_urls[0]
                options.append({
                    "title": f"[بث مباشر] - سيرفر بديل ({p_name})",
                    "action": "watch",
                    "watch_url": first_pool_url,
                    "server": f"Backup {p_name}",
                    "host": "SirTV",
                    "server_name": f"SirTV - {p_name}",
                    "quality": "HD",
                    "size": "LIVE",
                })

    details["options"] = options
    write_log(f"TvSiir loaded {len(options)} options for: {details['title']}")
    return details


def get_video_stream_url(watch_url):
    """
    Resolves the watch link into a playable direct HLS dict.
    Routes streams through the embedded local proxy to transparently
    strip the 0x44f2 (17,650 byte) fake JPEG headers on TS chunks.
    """
    write_log(f"TvSiir resolving stream for: {watch_url}")
    if not watch_url:
        return None

    try:
        proxy_port = _get_or_start_proxy()

        # 1. Parameterized SirTV stream link
        if "/stream?" in watch_url:
            parsed = urllib.parse.urlparse(watch_url)
            qs = urllib.parse.parse_qs(parsed.query)

            tab_path = qs.get("path", [""])[0]
            secret_key = qs.get("s", [""])[0]
            domains_str = qs.get("domains", [""])[0]
            stream_ref = qs.get("ref", ["https://912acsss8af382.sirtv.top/playerv5.php"])[0]

            domains_list = [d.strip() for d in domains_str.split(",") if d.strip()]
            if tab_path and secret_key and domains_list:
                stream_m3u8 = generate_stream_url(tab_path, domains_list, secret_key)
                if stream_m3u8:
                    write_log(f"TvSiir generated direct m3u8: {stream_m3u8}")
                    # Wrap via local proxy to strip chunk fake JPEG header
                    proxy_m3u8 = (
                        f"http://127.0.0.1:{proxy_port}/tvsiir/master.m3u8?"
                        f"url={urllib.parse.quote(stream_m3u8)}&ref={urllib.parse.quote(stream_ref)}"
                    )
                    write_log(f"TvSiir local proxy master URL: {proxy_m3u8}")
                    return {
                        "type": "hls",
                        "stream_url": proxy_m3u8,
                        "referer": "",
                        "user_agent": "",
                    }

        # 2. Direct streaming link (e.g. from direct tabs, cloudfront, or .m3u8)
        if any(k in watch_url for k in [".m3u8", "live--koora.com", "cloudfront.net"]):
            proxy_m3u8 = (
                f"http://127.0.0.1:{proxy_port}/tvsiir/master.m3u8?"
                f"url={urllib.parse.quote(watch_url)}&ref={urllib.parse.quote('https://912acsss8af382.sirtv.top/playerv5.php')}"
            )
            return {
                "type": "hls",
                "stream_url": proxy_m3u8,
                "referer": "",
                "user_agent": "",
            }

        # 3. Match / hes-goals page URL passed directly
        if "hes-goals" in watch_url or "m=" in watch_url or "tvsiir.co/matches" in watch_url:
            details = get_movie_details(watch_url)
            opts = details.get("options", [])
            if opts:
                first_opt_url = opts[0].get("watch_url")
                if first_opt_url and first_opt_url != watch_url:
                    return get_video_stream_url(first_opt_url)

    except Exception as e:
        write_log(f"TvSiir get_video_stream_url error: {e}")

    return None
