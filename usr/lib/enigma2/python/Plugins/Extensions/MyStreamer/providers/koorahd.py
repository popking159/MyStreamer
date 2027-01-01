import base64
import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://koorahd.net"
ROMABAR_BASE = "https://www.romabar.info"
MATCHLIVE_BASE = "https://pl.matchlivehd.com"
SYRIA_BASE = "https://1cdn.syria-player.info"
SCHEDULE_URL = "https://schedule.koora-tv.click/kooratv.txt"

session = requests.Session()
adapter = requests.adapters.HTTPAdapter(
    pool_connections=10, pool_maxsize=10, max_retries=3)
session.mount("http://", adapter)
session.mount("https://", adapter)


def get_headers(referer=None):
    return {
        "User-Agent": get_current_user_agent(),
        "Referer": referer or f"{BASE_URL}/",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "ar,en-US;q=0.7,en;q=0.3",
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
        resp = session.get(norm_url, headers=get_headers(
            referer=referer), timeout=timeout)
        if resp.status_code == 200:
            return resp
        write_log(
            f"KooraHD _request_get status {resp.status_code} for {norm_url}")
    except Exception as e:
        write_log(f"KooraHD _request_get error on {norm_url}: {e}")
    return None


def clean_title(title):
    if not title:
        return ""
    t = str(title).strip()
    t = re.sub(
        r"[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def get_categories():
    write_log("KooraHD fetching categories")
    categories = [
        {
            "title": "مباريات اليوم (Today's Matches)",
            "url": f"{BASE_URL}/matches-today/",
            "icon": "cat_mix.png",
        },
        {
            "title": "مباريات الأمس (Yesterday's Matches)",
            "url": f"{BASE_URL}/matches-yesterday/",
            "icon": "cat_mix.png",
        },
        {
            "title": "مباريات الغد (Tomorrow's Matches)",
            "url": f"{BASE_URL}/matches-tomorrow/",
            "icon": "cat_mix.png",
        },
        {
            "title": "قنوات بي إن سبورتس (beIN Sports 1-10)",
            "url": f"{BASE_URL}/channels/bein",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "قنوات الكأس و SSC وثمانية (Al Kass, SSC & Thmanyah)",
            "url": f"{BASE_URL}/channels/arab",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "جميع القنوات الرياضية (All Sports Channels)",
            "url": f"{BASE_URL}/channels/all",
            "icon": "cat_tvshow.png",
        },
    ]
    return categories


KNOWN_CHANNELS = [
    # beIN Sports
    {"slug": "bein-1", "syria_slug": "bein1",
        "title": "beIN Sports 1 HD (بي إن سبورتس 1)", "group": "bein", "num": 1},
    {"slug": "bein-2", "syria_slug": "bein2",
        "title": "beIN Sports 2 HD (بي إن سبورتس 2)", "group": "bein", "num": 2},
    {"slug": "bein-3", "syria_slug": "bein3",
        "title": "beIN Sports 3 HD (بي إن سبورتس 3)", "group": "bein", "num": 3},
    {"slug": "bein-4", "syria_slug": "bein4",
        "title": "beIN Sports 4 HD (بي إن سبورتس 4)", "group": "bein", "num": 4},
    {"slug": "bein-5", "syria_slug": "bein5",
        "title": "beIN Sports 5 HD (بي إن سبورتس 5)", "group": "bein", "num": 5},
    {"slug": "bein-6", "syria_slug": "bein6",
        "title": "beIN Sports 6 HD (بي إن سبورتس 6)", "group": "bein", "num": 6},
    {"slug": "bein-7", "syria_slug": "bein7",
        "title": "beIN Sports 7 HD (بي إن سبورتس 7)", "group": "bein", "num": 7},
    {"slug": "bein-8", "syria_slug": "bein8",
        "title": "beIN Sports 8 HD (بي إن سبورتس 8)", "group": "bein", "num": 8},
    {"slug": "bein-9", "syria_slug": "bein9",
        "title": "beIN Sports 9 HD (بي إن سبورتس 9)", "group": "bein", "num": 9},
    {"slug": "bein-10", "syria_slug": "bein10",
        "title": "beIN Sports 10 HD (بي إن سبورتس 10)", "group": "bein", "num": 10},
    # Arab & International Sports
    {"slug": "alkass-1", "syria_slug": "alkass1",
        "title": "Al Kass 1 HD (قناة الكأس 1)", "group": "arab", "num": 11},
    {"slug": "alkass-2", "syria_slug": "alkass2",
        "title": "Al Kass 2 HD (قناة الكأس 2)", "group": "arab", "num": 12},
    {"slug": "thmanya1", "syria_slug": "ssc1",
        "title": "Thmanyah 1 / SSC 1 HD (ثمانية 1)", "group": "arab", "num": 13},
    {"slug": "thmanya-2", "syria_slug": "ssc2",
        "title": "Thmanyah 2 / SSC 2 HD (ثمانية 2)", "group": "arab", "num": 14},
    {"slug": "ssc1", "syria_slug": "ssc1",
        "title": "SSC Sport 1 HD (إس إس سي 1)", "group": "arab", "num": 15},
    {"slug": "ssc2", "syria_slug": "ssc2",
        "title": "SSC Sport 2 HD (إس إس سي 2)", "group": "arab", "num": 16},
    {"slug": "on-time-1", "syria_slug": "ontime1",
        "title": "On Time Sports 1 (أون تايم 1)", "group": "arab", "num": 17},
    {"slug": "ad-sport-1", "syria_slug": "adsport1",
        "title": "Abu Dhabi Sports 1 (أبوظبي الرياضية 1)", "group": "arab", "num": 18},
]


def _match_channel_from_text(channel_text):
    if not channel_text:
        return None
    txt = channel_text.lower()
    for ch in KNOWN_CHANNELS:
        s = ch["slug"].lower()
        t = ch["title"].lower()
        num_str = str(ch.get("num", ""))
        # Check direct mentions
        if "bein" in txt and ("sport" in txt or "سبورت" in txt):
            m = re.search(r"(\d+)", txt)
            if m and m.group(1) == num_str:
                return ch
        if "كأس" in txt or "alkass" in txt:
            if "1" in txt and "1" in s:
                return ch
            if "2" in txt and "2" in s:
                return ch
        if "ثمانية" in txt or "thmanyah" in txt or "thmanya" in txt or "ssc" in txt:
            if "2" in txt and ("2" in s or "ssc2" in s):
                return ch
            if ("1" in txt or "ثمانية" in txt) and ("thmanya1" in s or "ssc1" in s):
                return ch
        if s in txt or t in txt:
            return ch
    return None


def _parse_match_card(card):
    a = card.find("a", href=True)
    if not a:
        return None

    raw_href = a["href"].strip()
    match_url = _normalize_url(raw_href, BASE_URL)

    # Teams
    right_team = card.find(class_="right-team")
    left_team = card.find(class_="left-team")
    t1_name = right_team.find(class_="team-name").get_text(
        strip=True) if right_team and right_team.find(class_="team-name") else ""
    t2_name = left_team.find(class_="team-name").get_text(
        strip=True) if left_team and left_team.find(class_="team-name") else ""

    # Logos
    logo1 = ""
    logo2 = ""
    if right_team:
        img = right_team.find("img")
        if img:
            logo1 = _normalize_url(
                img.get("data-src") or img.get("src") or "", BASE_URL)
    if left_team:
        img = left_team.find("img")
        if img:
            logo2 = _normalize_url(
                img.get("data-src") or img.get("src") or "", BASE_URL)

    poster = logo1 or logo2
    backdrop = logo2 or logo1

    # Match Center
    center = card.find(class_="match-center")
    match_time = ""
    match_result = ""
    match_date = ""
    if center:
        time_el = center.find(class_="match-time")
        if time_el:
            match_time = time_el.get_text(strip=True)
        res_el = center.find(class_="result")
        if res_el:
            match_result = res_el.get_text(strip=True)
        date_el = center.find(class_="date")
        if date_el:
            match_date = date_el.get_text(strip=True)

    # Status
    classes = card.get("class", [])
    if isinstance(classes, str):
        classes = classes.split()
    is_live = "live" in classes
    is_finished = "end" in classes

    if is_live:
        icon = "🔴 [مباشر]"
    elif is_finished:
        icon = "🏁 [انتهت]"
    else:
        icon = "⏳ [لم تبدأ]"

    # Info list (channel, commentator, league)
    info_lis = [li.get_text(strip=True)
                for li in card.select(".match-info ul li")]
    channel_info = info_lis[0] if len(info_lis) > 0 else ""
    commentator_info = info_lis[1] if len(info_lis) > 1 else ""
    league_info = info_lis[2] if len(info_lis) > 2 else ""

    match_name = f"{t1_name} ضد {t2_name}" if (
        t1_name and t2_name) else clean_title(a.get("title") or "مباراة اليوم")

    score_str = f" ({match_result})" if (
        match_result and match_result != "-") else ""
    time_str = f" ({match_time})" if match_time else ""

    formatted_title = f"{icon} {match_name}{score_str}{time_str}"
    if league_info:
        formatted_title += f" | {league_info}"
    if channel_info and channel_info != "غير معروف":
        formatted_title += f" 📺 {channel_info}"

    # Embed extra metadata into the URL query so details page has immediate context
    params = {}
    if t1_name:
        params["t1"] = t1_name
    if t2_name:
        params["t2"] = t2_name
    if channel_info:
        params["ch"] = channel_info
    if commentator_info:
        params["comm"] = commentator_info
    if league_info:
        params["lg"] = league_info

    if params:
        sep = "&" if "?" in match_url else "?"
        match_url = f"{match_url}{sep}{urllib.parse.urlencode(params)}"

    status_txt = "مباشر" if is_live else (
        "انتهت" if is_finished else "لم تبدأ")
    return {
        "title": formatted_title,
        "original_title": match_name,
        "url": match_url,
        "poster": poster,
        "backdrop": backdrop,
        "year": match_time or match_date,
        "duration": channel_info or "90'",
        "quality": "HD",
        "rating": match_result or ("LIVE" if is_live else "HD"),
        "type": "movie",
        "is_match": True,
        "team1": t1_name,
        "team2": t2_name,
        "logo1": logo1,
        "logo2": logo2,
        "score": match_result,
        "match_time": match_time,
        "match_date": match_date,
        "status": status_txt,
        "is_live": is_live,
        "is_finished": is_finished,
        "channel": channel_info,
        "commentator": commentator_info,
        "league": league_info,
    }


def get_items_list(url):
    write_log(f"KooraHD fetching items: {url}")
    items = []

    # 1. Live TV Channels categories
    if "channels/" in url:
        is_bein = "channels/bein" in url
        is_arab = "channels/arab" in url

        for ch in KNOWN_CHANNELS:
            if is_bein and ch["group"] != "bein":
                continue
            if is_arab and ch["group"] != "arab":
                continue

            ch_url = f"{ROMABAR_BASE}/albaplayer/{ch['slug']}/"
            items.append({
                "title": f"📺 {ch['title']}",
                "original_title": ch["title"],
                "url": ch_url,
                "poster": "",
                "backdrop": "",
                "year": "LIVE",
                "duration": "24/7",
                "quality": "HD",
                "rating": "Live",
                "type": "movie",
            })
        write_log(f"KooraHD loaded {len(items)} channels")
        return items

    # 2. Match schedule pages
    # Default to base url if matches-today is requested
    target_url = url
    if "matches-today" in url:
        target_url = f"{BASE_URL}/"

    resp = _request_get(target_url)
    if not resp:
        # Fallback to homepage
        resp = _request_get(f"{BASE_URL}/")
        if not resp:
            return items

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        match_cards = soup.find_all(
            class_=lambda c: c and "match-container" in c)
        seen_urls = set()

        for card in match_cards:
            parsed = _parse_match_card(card)
            if not parsed or parsed["url"] in seen_urls:
                continue
            seen_urls.add(parsed["url"])
            items.append(parsed)

    except Exception as e:
        write_log(f"KooraHD get_items_list error: {e}")

    write_log(f"KooraHD loaded {len(items)} matches from {url}")
    return items


def get_series_episodes(series_url):
    return []


def _extract_host_name(url):
    if not url:
        return "Server"
    try:
        domain = urllib.parse.urlparse(url).netloc.replace("www.", "").lower()
        if "syria-player" in domain:
            return "SyriaPlayer"
        if "romabar" in domain:
            return "Romabar (AlbaPlayer)"
        if "matchlivehd" in domain:
            return "MatchLiveHD"
        if "yshoot" in domain or "koora-tv" in domain:
            return "KooraTV (HD)"
        if "brightcove" in domain:
            return "Brightcove"
        if "youtube" in domain or "youtu.be" in domain:
            return "YouTube"
        parts = domain.split(".")
        if len(parts) >= 2:
            return parts[-2].capitalize()
        return domain.capitalize()
    except Exception:
        return "Server"


def _fetch_kooratv_schedule():
    """Fetch real-time daily match schedule mapping matches to direct channels."""
    schedule = []
    try:
        r = _request_get(SCHEDULE_URL, timeout=6)
        if r and r.text:
            for line in r.text.strip().split("\n"):
                line = line.strip()
                if "|" in line and "http" in line:
                    parts = line.split("|")
                    schedule.append({
                        "info": parts[0].strip(),
                        "url": parts[1].strip()
                    })
    except Exception as e:
        write_log(f"KooraHD _fetch_kooratv_schedule error: {e}")
    return schedule


def get_movie_details(url):
    write_log(f"KooraHD fetching details: {url}")
    details = {
        "title": "",
        "original_title": "",
        "url": url,
        "poster": "",
        "backdrop": "",
        "plot": "",
        "rating": "LIVE",
        "year": "",
        "genre": "رياضة, بث مباشر",
        "quality": "HD",
        "options": [],
        "type": "movie",
    }

    # Parse query parameters from the url if present
    parsed_req = urllib.parse.urlparse(url)
    q_params = urllib.parse.parse_qs(parsed_req.query)

    t1 = q_params.get("t1", [""])[0]
    t2 = q_params.get("t2", [""])[0]
    ch_param = q_params.get("ch", [""])[0]
    comm_param = q_params.get("comm", [""])[0]
    lg_param = q_params.get("lg", [""])[0]
    match_query = q_params.get("match", [""])[0]

    # CASE A: Live Sports Channel (AlbaPlayer / Romabar / SyriaPlayer)
    if any(k in url for k in ["romabar.info/albaplayer", "matchlivehd.com", "syria-player.info", "albaplayer"]):
        slug = url.rstrip("/").split("/")[-1].split("?")[0]
        # Match channel
        ch_info = next(
            (c for c in KNOWN_CHANNELS if c["slug"] == slug or c["syria_slug"] == slug), None)
        title_str = ch_info["title"] if ch_info else f"قناة {slug.upper()}"

        details["title"] = title_str
        details["original_title"] = title_str
        details["plot"] = f"بث مباشر للقناة الرياضية: {title_str}\nتعمل بجودات متعددة وسيرفرات مباشرة بدون تقطيع."

        syria_slug = ch_info["syria_slug"] if ch_info else slug.replace(
            "-", "")
        options = [
            {
                "title": "[بث مباشر] - سيرفر 1 (SyriaPlayer HD)",
                "action": "watch",
                "watch_url": f"{SYRIA_BASE}/play.php?channel={syria_slug}",
                "server": "SyriaPlayer",
                "host": "SyriaPlayer",
                "server_name": "سيرفر 1 (SyriaPlayer)",
                "quality": "FHD",
                "size": "LIVE",
            },
            {
                "title": "[بث مباشر] - سيرفر 2 (Romabar AlbaPlayer)",
                "action": "watch",
                "watch_url": f"{ROMABAR_BASE}/albaplayer/{slug}/?serv=1",
                "server": "Romabar",
                "host": "Romabar",
                "server_name": "سيرفر 2 (Romabar)",
                "quality": "HD",
                "size": "LIVE",
            },
            {
                "title": "[بث مباشر] - سيرفر 3 (MatchLiveHD)",
                "action": "watch",
                "watch_url": f"{MATCHLIVE_BASE}/albaplayer/{slug}/?serv=1",
                "server": "MatchLiveHD",
                "host": "MatchLiveHD",
                "server_name": "سيرفر 3 (MatchLiveHD)",
                "quality": "HD",
                "size": "LIVE",
            },
            {
                "title": "[بث مباشر] - سيرفر 4 (SyriaPlayer كبديل)",
                "action": "watch",
                "watch_url": f"https://cdn.syria-player.info/{syria_slug}",
                "server": "SyriaPlayer Backup",
                "host": "SyriaPlayer Backup",
                "server_name": "سيرفر 4 (SyriaPlayer Backup)",
                "quality": "HD",
                "size": "LIVE",
            },
        ]
        details["options"] = options
        return details

    # CASE B: Match Page
    if t1 and t2:
        match_title = f"{t1} ضد {t2}"
    elif match_query:
        match_title = f"مباراة {match_query}"
    else:
        match_title = "مباراة اليوم بث مباشر"

    details["title"] = match_title
    details["original_title"] = match_title

    plot_parts = []
    if lg_param:
        plot_parts.append(f"البطولة: {lg_param}")
    if ch_param and ch_param != "غير معروف":
        plot_parts.append(f"القناة الناقلة: {ch_param}")
    if comm_param and comm_param != "غير معروف":
        plot_parts.append(f"التعليق: {comm_param}")
    plot_parts.append(
        "بث مباشر لمباراة اليوم بأعلى جودة مع توفير خيارات متعددة للبث المباشر المتاح.")
    details["plot"] = "\n".join(plot_parts)

    options = []

    # 1. Check if match matches anything in kooratv.txt
    kooratv_schedule = _fetch_kooratv_schedule()
    matched_kooratv = None
    if kooratv_schedule:
        search_terms = [t1, t2, match_query]
        for item in kooratv_schedule:
            info_txt = item["info"].lower()
            if any(term and term.lower() in info_txt for term in search_terms if term):
                matched_kooratv = item["url"]
                break

    if matched_kooratv:
        options.append({
            "title": "[بث مباشر] - سيرفر رئيسي (KooraTV Stream)",
            "action": "watch",
            "watch_url": matched_kooratv,
            "server": "KooraTV",
            "host": "KooraTV",
            "server_name": "KooraTV HD",
            "quality": "HD",
            "size": "LIVE",
        })

    # 2. Check the broadcast channel associated with this match
    matched_channel = _match_channel_from_text(ch_param)
    if matched_channel:
        c_slug = matched_channel["slug"]
        c_syria = matched_channel["syria_slug"]
        c_name = matched_channel["title"]

        options.append({
            "title": f"[بث مباشر] - سيرفر القناة ({c_name} - SyriaPlayer)",
            "action": "watch",
            "watch_url": f"{SYRIA_BASE}/play.php?channel={c_syria}",
            "server": "SyriaPlayer",
            "host": "SyriaPlayer",
            "server_name": c_name,
            "quality": "FHD",
            "size": "LIVE",
        })
        options.append({
            "title": f"[بث مباشر] - سيرفر بديل ({c_name} - AlbaPlayer)",
            "action": "watch",
            "watch_url": f"{ROMABAR_BASE}/albaplayer/{c_slug}/?serv=1",
            "server": "Romabar",
            "host": "Romabar",
            "server_name": c_name,
            "quality": "HD",
            "size": "LIVE",
        })
        options.append({
            "title": f"[بث مباشر] - سيرفر احتياطي ({c_name} - MatchLiveHD)",
            "action": "watch",
            "watch_url": f"{MATCHLIVE_BASE}/albaplayer/{c_slug}/?serv=1",
            "server": "MatchLiveHD",
            "host": "MatchLiveHD",
            "server_name": c_name,
            "quality": "HD",
            "size": "LIVE",
        })

    # 3. If Blogspot / Korahlive / match page has an embed
    clean_url = url.split("?")[0]
    if "blogspot.com" in clean_url or "korahlive" in clean_url:
        resp = _request_get(url)
        if resp:
            soup = BeautifulSoup(resp.text, "html.parser")
            ifr = soup.find("iframe", id="alba-iframe") or soup.find("iframe")
            if ifr and ifr.get("src"):
                ifr_src = _normalize_url(ifr["src"], BASE_URL)
                h_name = _extract_host_name(ifr_src)
                options.append({
                    "title": f"[بث مباشر] - مشغل الصفحة ({h_name})",
                    "action": "watch",
                    "watch_url": ifr_src,
                    "server": h_name,
                    "host": h_name,
                    "server_name": h_name,
                    "quality": "HD",
                    "size": "LIVE",
                })

    # 4. If still no options or very few, add top sports channels as reliable fallbacks
    if len(options) < 2:
        for ch in KNOWN_CHANNELS[:4]:
            options.append({
                "title": f"[بث مباشر] - {ch['title']} (SyriaPlayer)",
                "action": "watch",
                "watch_url": f"{SYRIA_BASE}/play.php?channel={ch['syria_slug']}",
                "server": "SyriaPlayer",
                "host": "SyriaPlayer",
                "server_name": ch["title"],
                "quality": "FHD",
                "size": "LIVE",
            })

    details["options"] = options
    write_log(
        f"KooraHD loaded {len(details['options'])} options for: {details['title']}")
    return details


def get_video_stream_url(watch_url):
    write_log(f"KooraHD resolving video stream: {watch_url}")
    if not watch_url:
        return None

    try:
        # 1. Direct SyriaPlayer page (contains hex-encoded document.write)
        if "syria-player.info" in watch_url:
            r = session.get(watch_url, headers=get_headers(
                referer="https://www.romabar.info/"), timeout=8)
            if r.status_code == 200:
                hex_m = re.search(r'document\.write\("([^"]+)"\)', r.text)
                if hex_m:
                    decoded = bytes.fromhex(hex_m.group(1).replace(
                        r"\x", "")).decode("utf-8", errors="ignore")
                    m3u8s = re.findall(
                        r'''https?://[^\s"'<>]+\.m3u8[^\s"'<>]*''', decoded)
                    if m3u8s:
                        return {
                            "type": "hls",
                            "stream_url": m3u8s[0],
                            "referer": watch_url,
                            "user_agent": get_current_user_agent(),
                        }
                # Check for direct m3u8 in raw text
                m3u8s = re.findall(
                    r'''https?://[^\s"'<>]+\.m3u8[^\s"'<>]*''', r.text)
                if m3u8s:
                    return {
                        "type": "hls",
                        "stream_url": m3u8s[0],
                        "referer": watch_url,
                        "user_agent": get_current_user_agent(),
                    }

        # 2. AlbaPlayer pages (Romabar / MatchLiveHD / yallato)
        if "albaplayer" in watch_url:
            r = session.get(watch_url, headers=get_headers(
                referer=f"{BASE_URL}/"), timeout=8)
            text = r.text

            # Check AlbaPlayerControl base64 decoded payload
            apc = re.findall(
                r'AlbaPlayerControl\([\'"]([a-zA-Z0-9+/=]+)[\'"]', text)
            for a in apc:
                try:
                    dec = base64.b64decode(a).decode("utf-8", errors="ignore")
                    if any(ext in dec for ext in [".m3u8", ".css"]):
                        return {
                            "type": "hls",
                            "stream_url": dec,
                            "referer": watch_url,
                            "user_agent": get_current_user_agent(),
                        }
                except Exception:
                    pass

            # Direct m3u8 in albaplayer page
            m3u8s = re.findall(
                r'''https?://[^\s"'<>]+\.m3u8[^\s"'<>]*''', text)
            for m in m3u8s:
                if any(k in m for k in ["proxy.php", "brightcove", "shootsimo", "hls"]):
                    return {
                        "type": "hls",
                        "stream_url": m,
                        "referer": watch_url,
                        "user_agent": get_current_user_agent(),
                    }

            # Check inner iframes inside albaplayer
            soup = BeautifulSoup(text, "html.parser")
            for ifr in soup.find_all("iframe"):
                src = ifr.get("src")
                if not src:
                    continue
                # Inner syria-player
                if "syria-player.info" in src:
                    return get_video_stream_url(src)
                # Inner brightcove
                if "players.brightcove.net" in src:
                    br = session.get(src, headers=get_headers(
                        referer=watch_url), timeout=6)
                    bm = re.findall(
                        r'''https?://[^\s"'<>]+\.m3u8[^\s"'<>]*''', br.text)
                    if bm:
                        return {
                            "type": "hls",
                            "stream_url": bm[0],
                            "referer": src,
                            "user_agent": get_current_user_agent(),
                        }

        # 3. YShoot channels / dynmeadow
        if "yshoot" in watch_url:
            r = session.get(watch_url, headers=get_headers(
                referer="https://kl4568.blogspot.com/"), timeout=8)
            text = r.text
            m3u8s = re.findall(
                r'''https?://[^\s"'<>]+\.m3u8[^\s"'<>]*''', text)
            if m3u8s:
                return {
                    "type": "hls",
                    "stream_url": m3u8s[0],
                    "referer": watch_url,
                    "user_agent": get_current_user_agent(),
                }
            soup = BeautifulSoup(text, "html.parser")
            for ifr in soup.find_all("iframe"):
                src = ifr.get("src")
                if src and "dynmeadow" in src:
                    dr = session.get(src, headers=get_headers(
                        referer=watch_url), timeout=6)
                    dm = re.findall(
                        r'''https?://[^\s"'<>]+\.m3u8[^\s"'<>]*''', dr.text)
                    if dm:
                        return {
                            "type": "hls",
                            "stream_url": dm[0],
                            "referer": src,
                            "user_agent": get_current_user_agent(),
                        }

        # 4. If URL already is an m3u8 or contains .m3u8
        if ".m3u8" in watch_url or ".css" in watch_url:
            return {
                "type": "hls",
                "stream_url": watch_url,
                "referer": watch_url,
                "user_agent": get_current_user_agent(),
            }

        # 5. Fallback LiteUrlParser
        resolved = LiteUrlParser.resolve(watch_url)
        if resolved:
            return resolved

    except Exception as e:
        write_log(f"KooraHD get_video_stream_url error: {e}")

    return None


def get_direct_file_url(download_url):
    return None


def search(query):
    write_log(f"KooraHD searching: {query}")
    results = []
    if not query:
        return results

    q_lower = query.strip().lower()

    # Search in channels
    for ch in KNOWN_CHANNELS:
        if q_lower in ch["title"].lower() or q_lower in ch["slug"]:
            results.append({
                "title": f"📺 {ch['title']}",
                "original_title": ch["title"],
                "url": f"{ROMABAR_BASE}/albaplayer/{ch['slug']}/",
                "poster": "",
                "backdrop": "",
                "year": "LIVE",
                "duration": "24/7",
                "quality": "HD",
                "rating": "Live",
                "type": "movie",
            })

    # Search in today's matches
    today_items = get_items_list(f"{BASE_URL}/matches-today/")
    for item in today_items:
        if q_lower in item["title"].lower() or q_lower in item.get("original_title", "").lower():
            results.append(item)

    write_log(f"KooraHD search found {len(results)} matches for '{query}'")
    return results
