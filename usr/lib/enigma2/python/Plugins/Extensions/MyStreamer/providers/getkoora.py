import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://getkoora.quest"
CHANNELS_BASE = "https://xi.yallato.cfd"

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
        resp = session.get(norm_url, headers=get_headers(referer=referer), timeout=timeout)
        if resp.status_code == 200:
            return resp
        write_log(f"GetKoora _request_get status {resp.status_code} for {norm_url}")
    except Exception as e:
        write_log(f"GetKoora _request_get error on {norm_url}: {e}")
    return None


def clean_title(title):
    if not title:
        return ""
    t = str(title).strip()
    t = re.sub(r"[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def get_categories():
    write_log("GetKoora fetching categories")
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
            "title": "جميع قنوات البث المباشر (All Live Channels)",
            "url": f"{CHANNELS_BASE}/channels/all",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "قنوات بي إن سبورتس (beIN Sports)",
            "url": f"{CHANNELS_BASE}/channels/bein",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "قنوات الكأس (Al Kass Sports)",
            "url": f"{CHANNELS_BASE}/channels/alkass",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "قنوات أون تايم سبورتس (On Time Sports)",
            "url": f"{CHANNELS_BASE}/channels/onsport",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "قنوات أبوظبي وستارزبلاي (AD Sports / Starzplay)",
            "url": f"{CHANNELS_BASE}/channels/adsport",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "قنوات ثمانية وشاهد (Thmanyah & Shahid / SSC)",
            "url": f"{CHANNELS_BASE}/channels/shahid",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "قنوات الرياضية المغربية (Arryadia)",
            "url": f"{CHANNELS_BASE}/channels/arryadia",
            "icon": "cat_tvshow.png",
        },
    ]
    return categories


# Known static list of channels from xi.yallato.cfd
KNOWN_CHANNELS = [
    {"slug": "sport-1", "title": "beIN Sports 1 HD (بي إن سبورتس 1)", "group": "bein"},
    {"slug": "sport-2", "title": "beIN Sports 2 HD (بي إن سبورتس 2)", "group": "bein"},
    {"slug": "sport-3", "title": "beIN Sports 3 HD (بي إن سبورتس 3)", "group": "bein"},
    {"slug": "sport-4", "title": "beIN Sports 4 HD (بي إن سبورتس 4)", "group": "bein"},
    {"slug": "sport-5", "title": "beIN Sports 5 HD (بي إن سبورتس 5)", "group": "bein"},
    {"slug": "sport-6", "title": "beIN Sports 6 HD (بي إن سبورتس 6)", "group": "bein"},
    {"slug": "sport-7", "title": "beIN Sports 7 HD (بي إن سبورتس 7)", "group": "bein"},
    {"slug": "sport-8", "title": "beIN Sports 8 HD (بي إن سبورتس 8)", "group": "bein"},
    {"slug": "sport-9", "title": "beIN Sports 9 HD (بي إن سبورتس 9)", "group": "bein"},
    {"slug": "sport-10", "title": "beIN Sports 10 HD (بي إن سبورتس 10)", "group": "bein"},
    {"slug": "xtra-1", "title": "beIN Sports Xtra 1 (بي إن إكسترا 1)", "group": "bein"},
    {"slug": "xtra-2", "title": "beIN Sports Xtra 2 (بي إن إكسترا 2)", "group": "bein"},
    {"slug": "xtra-3", "title": "beIN Sports Xtra 3 (بي إن إكسترا 3)", "group": "bein"},
    {"slug": "xtra-4", "title": "beIN Sports Xtra 4 (بي إن إكسترا 4)", "group": "bein"},
    {"slug": "xtra-5", "title": "beIN Sports Xtra 5 (بي إن إكسترا 5)", "group": "bein"},
    {"slug": "max-1", "title": "beIN Sports Max 1 (بي إن ماكس 1)", "group": "bein"},
    {"slug": "max-2", "title": "beIN Sports Max 2 (بي إن ماكس 2)", "group": "bein"},
    {"slug": "al-kas-1", "title": "Al Kass 1 HD (قناة الكأس 1)", "group": "alkass"},
    {"slug": "al-kas-2", "title": "Al Kass 2 HD (قناة الكأس 2)", "group": "alkass"},
    {"slug": "al-kas-5", "title": "Al Kass 5 HD (قناة الكأس 5)", "group": "alkass"},
    {"slug": "al-kas-6", "title": "Al Kass 6 HD (قناة الكأس 6)", "group": "alkass"},
    {"slug": "on-sport", "title": "On Sport HD (أون سبورت)", "group": "onsport"},
    {"slug": "on-sport-1", "title": "On Time Sports 1 (أون تايم سبورت 1)", "group": "onsport"},
    {"slug": "on-sport-2", "title": "On Time Sports 2 (أون تايم سبورت 2)", "group": "onsport"},
    {"slug": "ad-sport", "title": "AD Sports 1 (أبوظبي الرياضية 1)", "group": "adsport"},
    {"slug": "starzplay", "title": "Starzplay Sports 1 (ستارزبلاي 1)", "group": "adsport"},
    {"slug": "starzplay-2", "title": "Starzplay Sports 2 (ستارزبلاي 2)", "group": "adsport"},
    {"slug": "starzplay-3", "title": "Starzplay Sports 3 (ستارزبلاي 3)", "group": "adsport"},
    {"slug": "shahid-1", "title": "Shahid 1 / SSC 1 (شاهد / إس إس سي 1)", "group": "shahid"},
    {"slug": "shahid-2", "title": "Shahid 2 / SSC 2 (شاهد / إس إس سي 2)", "group": "shahid"},
    {"slug": "shahid-3", "title": "Shahid 3 / SSC 3 (شاهد / إس إس سي 3)", "group": "shahid"},
    {"slug": "shahid-4", "title": "Shahid 4 / SSC 4 (شاهد / إس إس سي 4)", "group": "shahid"},
    {"slug": "thmanya-1", "title": "Thmanyah 1 (ثمانية 1)", "group": "shahid"},
    {"slug": "thmanya-2", "title": "Thmanyah 2 (ثمانية 2)", "group": "shahid"},
    {"slug": "thmanya-3", "title": "Thmanyah 3 (ثمانية 3)", "group": "shahid"},
    {"slug": "mbc-action", "title": "MBC Action (إم بي سي أكشن)", "group": "shahid"},
    {"slug": "arryadia", "title": "Arryadia HD (الرياضية المغربية)", "group": "arryadia"},
    {"slug": "arryadia-1", "title": "Al Aoula HD (الأولى المغربية)", "group": "arryadia"},
    {"slug": "arryadia-4", "title": "Arryadia 4 (الرياضية 4)", "group": "arryadia"},
    {"slug": "arryadia-5", "title": "Arryadia 5 (الرياضية 5)", "group": "arryadia"},
    {"slug": "arryadia-6", "title": "Arryadia 6 (الرياضية 6)", "group": "arryadia"},
    {"slug": "arryadia-tamazight-8", "title": "Tamazight 8 (تمازيغت 8)", "group": "arryadia"},
    {"slug": "arryadia-ayoune", "title": "Laayoune TV (العيون)", "group": "arryadia"},
]


def _parse_match_card(card):
    a = card.find("a", href=True)
    if not a:
        return None
    match_url = _normalize_url(a["href"], BASE_URL)

    tm1_el = card.select_one(".MT_Team.TM1 .TM_Name")
    tm2_el = card.select_one(".MT_Team.TM2 .TM_Name")
    tm1 = tm1_el.get_text(strip=True) if tm1_el else ""
    tm2 = tm2_el.get_text(strip=True) if tm2_el else ""

    img1 = card.select_one(".MT_Team.TM1 img")
    img2 = card.select_one(".MT_Team.TM2 img")
    logo1 = _normalize_url(img1.get("data-src") or img1.get("src") or "", BASE_URL) if img1 else ""
    logo2 = _normalize_url(img2.get("data-src") or img2.get("src") or "", BASE_URL) if img2 else ""
    if "data:image" in logo1:
        logo1 = _normalize_url(img1.get("data-src") or "", BASE_URL) if img1 else ""
    if "data:image" in logo2:
        logo2 = _normalize_url(img2.get("data-src") or "", BASE_URL) if img2 else ""

    time_el = card.find(class_="MT_Time")
    match_time = time_el.get_text(strip=True) if time_el else ""

    res_el = card.find(class_="MT_Result")
    result_txt = res_el.get_text(" ", strip=True) if res_el else ""

    stat_el = card.find(class_="MT_Stat")
    status = stat_el.get_text(strip=True) if stat_el else ""
    is_live = "live" in card.get("class", []) or "مباشر" in status

    # Channel & Info
    info_lis = card.select(".MT_Info ul li")
    ch_name = info_lis[0].get_text(strip=True) if len(info_lis) > 0 else ""
    comm = info_lis[1].get_text(strip=True) if len(info_lis) > 1 else ""
    league = info_lis[2].get_text(strip=True) if len(info_lis) > 2 else ""

    match_name = f"{tm1} ضد {tm2}" if (tm1 and tm2) else clean_title(a.get("title") or "مباراة")
    if is_live:
        formatted_title = f"🔴 [مباشر] {match_name} ({result_txt or '0-0'}) - {match_time}"
    elif "انتهت" in status or "finished" in card.get("class", []):
        formatted_title = f"[انتهت {result_txt}] {match_name}"
    else:
        formatted_title = f"[{match_time or 'قريباً'}] {match_name}"

    if ch_name:
        formatted_title += f" | {ch_name}"

    poster = logo1 or logo2
    backdrop = logo2 or logo1

    is_fin = "انتهت" in status or "finished" in card.get("class", [])
    status_txt = "مباشر" if is_live else ("انتهت" if is_fin else (status or "لم تبدأ"))
    return {
        "title": formatted_title,
        "original_title": match_name,
        "url": match_url,
        "poster": poster,
        "backdrop": backdrop,
        "year": match_time,
        "duration": status or match_time,
        "quality": "HD",
        "rating": result_txt or "LIVE",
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
        "is_finished": is_fin,
        "channel": ch_name,
        "commentator": comm,
        "league": league,
    }


def get_items_list(url):
    write_log(f"GetKoora fetching items: {url}")
    items = []

    # If it's a channels category URL
    if "channels/" in url:
        group = url.split("channels/")[-1].strip().lower()
        for ch in KNOWN_CHANNELS:
            if group == "all" or ch["group"] == group:
                ch_url = f"{CHANNELS_BASE}/{ch['slug']}/"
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
        write_log(f"GetKoora loaded {len(items)} channels for group '{group}'")
        return items

    # Otherwise it's a matches page
    resp = _request_get(url)
    if not resp:
        return items

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        match_cards = soup.select(".AY_Match, .match-item, .card")
        seen_urls = set()

        for card in match_cards:
            parsed = _parse_match_card(card)
            if not parsed or parsed["url"] in seen_urls:
                continue
            seen_urls.add(parsed["url"])
            items.append(parsed)

    except Exception as e:
        write_log(f"GetKoora get_items_list error: {e}")

    write_log(f"GetKoora loaded {len(items)} matches from {url}")
    return items


def get_series_episodes(series_url):
    return []


def _extract_host_name(url):
    if not url:
        return "Server"
    try:
        domain = urllib.parse.urlparse(url).netloc.replace("www.", "").lower()
        if "brightcove" in domain or "fastly" in domain:
            return "Brightcove"
        if "syria-player" in domain:
            return "SyriaPlayer"
        if "shootsimo" in domain:
            return "Shootsimo"
        if "matchlivehd" in domain:
            return "MatchLiveHD"
        if "yalla--shoots" in domain:
            return "YallaShoot"
        if "youtube" in domain or "youtu.be" in domain:
            return "YouTube"
        if "sirtv" in domain or "powernetwork" in domain or "foot-foot" in domain:
            return "SirTV"

        parts = domain.split(".")
        if len(parts) >= 2:
            return parts[-2].capitalize()
        return domain.capitalize()
    except Exception:
        return "Server"


def get_movie_details(url):
    write_log(f"GetKoora fetching details: {url}")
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

    # 1. Channel page on xi.yallato.cfd
    if CHANNELS_BASE in url:
        slug = url.rstrip("/").split("/")[-1]
        albaplayer_url = f"{CHANNELS_BASE}/albaplayer/{slug}/"
        ch_info = next((c for c in KNOWN_CHANNELS if c["slug"] == slug), None)
        title_str = ch_info["title"] if ch_info else slug.replace("-", " ").capitalize()
        details["title"] = title_str
        details["original_title"] = title_str
        details["plot"] = f"بث مباشر للقناة الرياضية: {title_str}\nجودة البث: HD بجودات متعددة تعمل على مدار الساعة."

        # Fetch servers from albaplayer
        options = []
        r_aplr = _request_get(albaplayer_url, referer=url)
        if r_aplr:
            soup = BeautifulSoup(r_aplr.text, "html.parser")
            menu = soup.find("ul", class_="aplr-menu")
            server_links = []
            if menu:
                for a in menu.find_all("a", href=True):
                    server_links.append((a.get_text(" ", strip=True), _normalize_url(a["href"], CHANNELS_BASE)))
            if not server_links:
                server_links.append(("البث الرئيسي", albaplayer_url))

            for s_name, s_url in server_links:
                options.append({
                    "title": f"[بث مباشر] - {s_name}",
                    "action": "watch",
                    "watch_url": s_url,
                    "server": s_name,
                    "host": s_name,
                    "server_name": s_name,
                    "quality": "HD",
                    "size": "LIVE",
                })

        details["options"] = options
        write_log(f"GetKoora loaded {len(details['options'])} options for channel: {details['title']}")
        return details

    # 2. Match page on getkoora.quest
    resp = _request_get(url)
    if not resp:
        return details

    try:
        html = resp.text
        soup = BeautifulSoup(html, "html.parser")

        h1 = soup.find("h1")
        raw_title = h1.get_text(strip=True) if h1 else ""
        if not raw_title and soup.title:
            raw_title = soup.title.get_text(strip=True)
        details["title"] = clean_title(raw_title)
        details["original_title"] = raw_title

        # Plot information table
        plot_lines = []
        tbl = soup.find("table")
        if tbl:
            for tr in tbl.find_all("tr"):
                cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
                if len(cells) >= 2:
                    plot_lines.append(f"{cells[0]}: {cells[1]}")
        details["plot"] = "\n".join(plot_lines) if plot_lines else details["title"]

        # Poster
        img = soup.select_one(".match-stream-box img, .team-logo img, img")
        if img:
            p_src = img.get("data-src") or img.get("src") or ""
            if "data:image" not in p_src:
                details["poster"] = _normalize_url(p_src, BASE_URL)
                details["backdrop"] = details["poster"]

        # Iframe stream
        ifr = soup.find("iframe", id=lambda i: i and "iframe" in i.lower()) or soup.find("iframe")
        options = []

        if ifr and ifr.get("src"):
            iframe_src = _normalize_url(ifr["src"], BASE_URL)
            write_log(f"GetKoora match embedded player: {iframe_src}")

            # If it points to albaplayer
            if "albaplayer" in iframe_src:
                r_aplr = _request_get(iframe_src, referer=url)
                if r_aplr:
                    ssoup = BeautifulSoup(r_aplr.text, "html.parser")
                    menu = ssoup.find("ul", class_="aplr-menu")
                    server_links = []
                    if menu:
                        for a in menu.find_all("a", href=True):
                            server_links.append((a.get_text(" ", strip=True), _normalize_url(a["href"], CHANNELS_BASE)))
                    if not server_links:
                        server_links.append(("البث الرئيسي", iframe_src))

                    for s_name, s_url in server_links:
                        host_label = s_name
                        options.append({
                            "title": f"[بث مباشر] - {host_label}",
                            "action": "watch",
                            "watch_url": s_url,
                            "server": host_label,
                            "host": host_label,
                            "server_name": s_name,
                            "quality": "HD",
                            "size": "LIVE",
                        })
            else:
                host_name = _extract_host_name(iframe_src)
                options.append({
                    "title": f"[بث مباشر] - {host_name}",
                    "action": "watch",
                    "watch_url": iframe_src,
                    "server": host_name,
                    "host": host_name,
                    "server_name": host_name,
                    "quality": "HD",
                    "size": "LIVE",
                })

        details["options"] = options

    except Exception as e:
        write_log(f"GetKoora get_movie_details error: {e}")

    write_log(f"GetKoora loaded {len(details['options'])} options for: {details['title']}")
    return details


def get_video_stream_url(watch_url):
    write_log(f"GetKoora resolving video stream: {watch_url}")
    if not watch_url:
        return None

    try:
        # If it's an albaplayer server page
        if "albaplayer" in watch_url:
            r = session.get(watch_url, headers=get_headers(referer=f"{BASE_URL}/"), timeout=8)
            text = r.text

            # 1. Direct Brightcove / Shootsimo / proxy m3u8
            m3u8s = re.findall(r'''https?://[^\s"'<>]+\.m3u8[^\s"'<>]*''', text)
            for m in m3u8s:
                if any(k in m for k in ["brightcove", "shootsimo", "proxy.php", "hls"]):
                    return {
                        "type": "hls",
                        "stream_url": m,
                        "referer": watch_url,
                        "user_agent": get_current_user_agent(),
                    }

            # 2. Check inner iframes
            soup = BeautifulSoup(text, "html.parser")
            for ifr in soup.find_all("iframe"):
                src = ifr.get("src")
                if not src:
                    continue

                # Brightcove player
                if "players.brightcove.net" in src:
                    br = session.get(src, headers=get_headers(referer=watch_url), timeout=6)
                    bm = re.findall(r'''https?://[^\s"'<>]+\.m3u8[^\s"'<>]*''', br.text)
                    if bm:
                        return {
                            "type": "hls",
                            "stream_url": bm[0],
                            "referer": src,
                            "user_agent": get_current_user_agent(),
                        }

                # Syria-player hex encoded document.write
                if "syria-player.info" in src:
                    syr = session.get(src, headers=get_headers(referer=watch_url), timeout=6)
                    hex_m = re.search(r'document\.write\("([^"]+)"\)', syr.text)
                    if hex_m:
                        decoded = bytes.fromhex(hex_m.group(1).replace("\\x", "")).decode("utf-8", errors="ignore")
                        s_m = re.findall(r'''https?://[^\s"'<>]+\.m3u8[^\s"'<>]*''', decoded)
                        if s_m:
                            return {
                                "type": "hls",
                                "stream_url": s_m[0],
                                "referer": src,
                                "user_agent": get_current_user_agent(),
                            }

                # Shootsimo
                if "shootsimo.net" in src:
                    sh = session.get(src, headers=get_headers(referer=watch_url), timeout=6)
                    sh_m = re.findall(r'''https?://[^\s"'<>]+\.m3u8[^\s"'<>]*''', sh.text)
                    if sh_m:
                        return {
                            "type": "hls",
                            "stream_url": sh_m[0],
                            "referer": src,
                            "user_agent": get_current_user_agent(),
                        }

                # External player resolvers
                parser = LiteUrlParser()
                res = parser.resolve(src)
                if res:
                    return res

        # Fallback to LiteUrlParser
        parser = LiteUrlParser()
        res = parser.resolve(watch_url)
        if res:
            return res

    except Exception as e:
        write_log(f"GetKoora get_video_stream_url error for {watch_url}: {e}")

    # Fallback return
    return {
        "type": "hls" if ".m3u8" in watch_url else "mp4",
        "stream_url": watch_url,
        "referer": BASE_URL,
        "user_agent": get_current_user_agent(),
    }


def get_direct_file_url(download_url):
    return get_video_stream_url(download_url)


def search(query):
    write_log(f"GetKoora searching for: {query}")
    if not query:
        return []

    q = query.strip().lower()
    results = []

    # 1. Search channels
    for ch in KNOWN_CHANNELS:
        if q in ch["title"].lower() or q in ch["slug"].lower():
            ch_url = f"{CHANNELS_BASE}/{ch['slug']}/"
            results.append({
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

    # 2. Search today's matches
    today_matches = get_items_list(f"{BASE_URL}/matches-today/")
    for m in today_matches:
        if q in m["title"].lower() or q in m.get("original_title", "").lower():
            results.append(m)

    return results

