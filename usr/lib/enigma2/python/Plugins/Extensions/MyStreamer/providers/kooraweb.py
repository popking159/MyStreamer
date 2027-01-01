import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://kooraweb.com"
STREAM_NET_BASE = "https://kooralive-plus.info"
ROMABAR_BASE = "https://www.romabar.info"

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
        write_log(f"KooraWeb _request_get status {resp.status_code} for {norm_url}")
    except Exception as e:
        write_log(f"KooraWeb _request_get error on {norm_url}: {e}")
    return None


def clean_title(title):
    if not title:
        return ""
    t = str(title).strip()
    t = re.sub(r"[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def get_categories():
    write_log("KooraWeb fetching categories")
    categories = [
        {
            "title": "مباريات اليوم (Today's Matches)",
            "url": f"{BASE_URL}/today-matches/",
            "icon": "cat_mix.png",
        },
        {
            "title": "مباريات الأمس (Yesterday's Matches)",
            "url": f"{BASE_URL}/yesterday-matches/",
            "icon": "cat_mix.png",
        },
        {
            "title": "مباريات الغد (Tomorrow's Matches)",
            "url": f"{BASE_URL}/tomorrow-matches/",
            "icon": "cat_mix.png",
        },
        {
            "title": "قنوات بي إن سبورتس (beIN Sports 1-10)",
            "url": f"{BASE_URL}/channels/bein",
            "icon": "cat_tvshow.png",
        },
    ]
    return categories


KNOWN_CHANNELS = [
    {"slug": "bein-1", "title": "beIN Sports 1 HD (بي إن سبورتس 1)", "stream_slug": "bein-1", "num": 1},
    {"slug": "bein-2", "title": "beIN Sports 2 HD (بي إن سبورتس 2)", "stream_slug": "bein-2", "num": 2},
    {"slug": "bein-3", "title": "beIN Sports 3 HD (بي إن سبورتس 3)", "stream_slug": "bein-3", "num": 3},
    {"slug": "bein-4", "title": "beIN Sports 4 HD (بي إن سبورتس 4)", "stream_slug": "bein-4", "num": 4},
    {"slug": "bein-5", "title": "beIN Sports 5 HD (بي إن سبورتس 5)", "stream_slug": "bein-5", "num": 5},
    {"slug": "bein-6", "title": "beIN Sports 6 HD (بي إن سبورتس 6)", "stream_slug": "bein-6", "num": 6},
    {"slug": "bein-7", "title": "beIN Sports 7 HD (بي إن سبورتس 7)", "stream_slug": "bein-7", "num": 7},
    {"slug": "bein-8", "title": "beIN Sports 8 HD (بي إن سبورتس 8)", "stream_slug": "bein-8", "num": 8},
    {"slug": "bein-9", "title": "beIN Sports 9 HD (بي إن سبورتس 9)", "stream_slug": "bein-9", "num": 9},
    {"slug": "bein-10", "title": "beIN Sports 10 HD (بي إن سبورتس 10)", "stream_slug": "bein-10", "num": 10},
]


def _parse_match_card(card):
    a = card.find("a", href=True)
    if not a:
        return None

    raw_href = a["href"].strip()
    match_url = _normalize_url(raw_href, BASE_URL)

    home = a.get("data-home", "").strip()
    away = a.get("data-away", "").strip()
    league = a.get("data-league", "").strip()
    status_code = a.get("data-status-code", "").strip()
    official_status = a.get("data-official-status", "").strip()
    game_time = a.get("data-game-time", "").strip()
    score_h = a.get("data-score-home", "").strip()
    score_a = a.get("data-score-away", "").strip()
    start = a.get("data-start", "").strip()

    is_live = status_code == "LIVE" or "مباشر" in official_status or "شوط" in official_status
    is_finished = status_code == "FT" or "انتهت" in official_status

    if is_live:
        icon = "🔴 [مباشر]"
    elif is_finished:
        icon = "🏁 [انتهت]"
    else:
        icon = "⏳ [لم تبدأ]"

    match_name = f"{home} ضد {away}" if (home and away) else clean_title(a.get("title") or "مباراة")

    score_str = ""
    if score_h != "" and score_a != "":
        score_str = f" ({score_h} - {score_a})"

    time_str = ""
    if game_time:
        time_str = f" ({game_time})"
    elif start and "T" in start:
        time_str = f" - {start.split('T')[1][:5]}"

    formatted_title = f"{icon} {match_name}{score_str}{time_str}"
    if league:
        formatted_title += f" | {league}"

    # Indicator if directly linked to a live streaming channel
    has_stream_link = any(k in match_url for k in ["kooralive-plus", "romabar", "bein"])
    if has_stream_link:
        formatted_title += " 📡"

    # Logos
    right_img = card.find("div", class_="STING-web-Right-Team")
    left_img = card.find("div", class_="STING-web-Left-Team")
    logo1 = ""
    logo2 = ""
    if right_img:
        img_tag = right_img.find("img")
        if img_tag:
            logo1 = _normalize_url(img_tag.get("src") or img_tag.get("data-img") or "", BASE_URL)
    if left_img:
        img_tag = left_img.find("img")
        if img_tag:
            logo2 = _normalize_url(img_tag.get("src") or img_tag.get("data-img") or "", BASE_URL)

    poster = logo1 or logo2
    backdrop = logo2 or logo1

    status_txt = "مباشر" if is_live else ("انتهت" if is_finished else (official_status or "لم تبدأ"))
    score_display = f"{score_h} - {score_a}" if (score_h != "" and score_a != "") else score_str.strip(" ()")
    return {
        "title": formatted_title,
        "original_title": match_name,
        "url": match_url,
        "poster": poster,
        "backdrop": backdrop,
        "year": time_str.strip(" -()"),
        "duration": official_status or "90'",
        "quality": "HD",
        "rating": score_str.strip(" ()") or ("LIVE" if is_live else "HD"),
        "type": "movie",
        "is_match": True,
        "team1": home,
        "team2": away,
        "logo1": logo1,
        "logo2": logo2,
        "score": score_display,
        "match_time": game_time or time_str.strip(" -()"),
        "status": status_txt,
        "is_live": is_live,
        "is_finished": is_finished,
        "channel": "",
        "commentator": "",
        "league": league,
    }


def get_items_list(url):
    write_log(f"KooraWeb fetching items: {url}")
    items = []

    # 1. Live TV Channels category
    if "channels/bein" in url or "channels/" in url:
        for ch in KNOWN_CHANNELS:
            ch_url = f"{ROMABAR_BASE}/albaplayer/{ch['stream_slug']}/"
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
        write_log(f"KooraWeb loaded {len(items)} beIN channels")
        return items

    # 2. Matches schedule page
    resp = _request_get(url)
    if not resp:
        return items

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        match_cards = soup.find_all("div", class_="STING-web-Match")
        seen_urls = set()

        for card in match_cards:
            parsed = _parse_match_card(card)
            if not parsed or parsed["url"] in seen_urls:
                continue
            seen_urls.add(parsed["url"])
            items.append(parsed)

    except Exception as e:
        write_log(f"KooraWeb get_items_list error: {e}")

    write_log(f"KooraWeb loaded {len(items)} matches from {url}")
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
        if "brightcove" in domain or "fastly" in domain:
            return "Brightcove"
        if "shootsimo" in domain:
            return "Shootsimo"
        if "matchlivehd" in domain:
            return "MatchLiveHD"
        if "youtube" in domain or "youtu.be" in domain:
            return "YouTube"
        parts = domain.split(".")
        if len(parts) >= 2:
            return parts[-2].capitalize()
        return domain.capitalize()
    except Exception:
        return "Server"


def get_movie_details(url):
    write_log(f"KooraWeb fetching details: {url}")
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

    # Case A: Live Channel or direct AlbaPlayer / KooraLive URL
    if any(k in url for k in ["romabar.info/albaplayer", "kooralive-plus.info", "albaplayer"]):
        # Extract channel slug
        slug = url.rstrip("/").split("/")[-1]
        # Map bein1 -> bein-1
        m_bein = re.match(r"^bein(\d+)$", slug)
        if m_bein:
            slug = f"bein-{m_bein.group(1)}"

        albaplayer_url = f"{ROMABAR_BASE}/albaplayer/{slug}/"
        ch_info = next((c for c in KNOWN_CHANNELS if c["stream_slug"] == slug), None)
        title_str = ch_info["title"] if ch_info else f"قناة {slug}"
        details["title"] = title_str
        details["original_title"] = title_str
        details["plot"] = f"بث مباشر للقناة الرياضية: {title_str}\nجودة البث: HD بجودات متعددة وسيرفرات مباشرة تعمل على مدار الساعة."

        # Fetch servers from albaplayer
        options = []
        r_aplr = _request_get(albaplayer_url, referer=url)
        if r_aplr:
            soup = BeautifulSoup(r_aplr.text, "html.parser")
            menu = soup.find("ul", class_="aplr-menu")
            server_links = []
            if menu:
                for a in menu.find_all("a", href=True):
                    s_text = a.get_text(" ", strip=True)
                    if "تحديث" in s_text or "reload" in s_text:
                        continue
                    server_links.append((s_text, _normalize_url(a["href"], ROMABAR_BASE)))

            if not server_links:
                # Add standard server tabs
                for s_num in [1, 2, 3, 4]:
                    server_links.append((f"سيرفر {s_num}", f"{albaplayer_url}?serv={s_num}"))

            for s_name, s_url in server_links:
                s_label = s_name.capitalize()
                options.append({
                    "title": f"[بث مباشر] - {s_label}",
                    "action": "watch",
                    "watch_url": s_url,
                    "server": s_label,
                    "host": s_label,
                    "server_name": s_name,
                    "quality": "HD",
                    "size": "LIVE",
                })

        details["options"] = options
        write_log(f"KooraWeb loaded {len(details['options'])} options for channel: {details['title']}")
        return details

    # Case B: Match page on kooraweb.com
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

        # Plot details from match headers & article
        plot_lines = []
        teams_box = soup.find(class_="STING-web-MatchCover")
        if teams_box:
            for item in teams_box.find_all(["div", "span"], class_=re.compile(r"team|name|league|time|date", re.I)):
                txt = item.get_text(" ", strip=True)
                if txt and txt not in plot_lines:
                    plot_lines.append(txt)
        details["plot"] = " | ".join(plot_lines) if plot_lines else details["title"]

        # Poster
        img = soup.select_one(".STING-web-Team-Logo img, .STING-web-MatchCover img, img")
        if img:
            p_src = img.get("data-img") or img.get("src") or ""
            if "data:image" not in p_src:
                details["poster"] = _normalize_url(p_src, BASE_URL)
                details["backdrop"] = details["poster"]

        # Check if an iframe exists
        ifr = soup.find("iframe")
        options = []

        if ifr and ifr.get("src"):
            iframe_src = _normalize_url(ifr["src"], BASE_URL)
            write_log(f"KooraWeb match embedded player: {iframe_src}")

            if "albaplayer" in iframe_src:
                r_aplr = _request_get(iframe_src, referer=url)
                if r_aplr:
                    ssoup = BeautifulSoup(r_aplr.text, "html.parser")
                    menu = ssoup.find("ul", class_="aplr-menu")
                    server_links = []
                    if menu:
                        for a in menu.find_all("a", href=True):
                            s_text = a.get_text(" ", strip=True)
                            if "تحديث" in s_text or "reload" in s_text:
                                continue
                            server_links.append((s_text, _normalize_url(a["href"], ROMABAR_BASE)))
                    if not server_links:
                        for s_num in [1, 2, 3, 4]:
                            server_links.append((f"سيرفر {s_num}", f"{iframe_src}?serv={s_num}"))

                    for s_name, s_url in server_links:
                        s_label = s_name.capitalize()
                        options.append({
                            "title": f"[بث مباشر] - {s_label}",
                            "action": "watch",
                            "watch_url": s_url,
                            "server": s_label,
                            "host": s_label,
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

        # If no iframe found in match post, provide the live beIN sports channels
        if not options:
            for ch in KNOWN_CHANNELS[:7]:
                ch_url = f"{ROMABAR_BASE}/albaplayer/{ch['stream_slug']}/?serv=1"
                options.append({
                    "title": f"[بث مباشر] - {ch['title']} (سيرفر 1)",
                    "action": "watch",
                    "watch_url": ch_url,
                    "server": ch["title"],
                    "host": "beIN Sports",
                    "server_name": ch["title"],
                    "quality": "HD",
                    "size": "LIVE",
                })

        details["options"] = options

    except Exception as e:
        write_log(f"KooraWeb get_movie_details error: {e}")

    write_log(f"KooraWeb loaded {len(details['options'])} options for: {details['title']}")
    return details


def get_video_stream_url(watch_url):
    write_log(f"KooraWeb resolving video stream: {watch_url}")
    if not watch_url:
        return None

    try:
        # If it's an albaplayer server page
        if "albaplayer" in watch_url:
            r = session.get(watch_url, headers=get_headers(referer=f"{STREAM_NET_BASE}/"), timeout=8)
            text = r.text

            # 1. Direct proxy.php / brightcove / shootsimo m3u8
            m3u8s = re.findall(r'''https?://[^\s"'<>]+\.m3u8[^\s"'<>]*''', text)
            for m in m3u8s:
                if any(k in m for k in ["proxy.php", "brightcove", "shootsimo", "hls"]):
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

                # Syria-player hex encoded document.write
                if "syria-player.info" in src or "play.php" in src:
                    syr = session.get(src, headers=get_headers(referer=watch_url), timeout=6)
                    hex_m = re.search(r'document\.write\("([^"]+)"\)', syr.text)
                    decoded = ""
                    if hex_m:
                        raw_str = hex_m.group(1)
                        if "\\x" in raw_str:
                            try:
                                decoded = bytes.fromhex(raw_str.replace("\\x", "")).decode("utf-8", errors="ignore")
                            except Exception:
                                decoded = bytes(raw_str, "utf-8").decode("unicode_escape", errors="ignore")
                        else:
                            decoded = raw_str
                    else:
                        decoded = syr.text

                    s_m = re.findall(r'''https?://[^\s"'<>]+\.m3u8[^\s"'<>]*''', decoded)
                    if s_m:
                        return {
                            "type": "hls",
                            "stream_url": s_m[0],
                            "referer": src,
                            "user_agent": get_current_user_agent(),
                        }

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
        write_log(f"KooraWeb get_video_stream_url error for {watch_url}: {e}")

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
    write_log(f"KooraWeb searching for: {query}")
    if not query:
        return []

    q = query.strip().lower()
    results = []

    # 1. Search channels
    for ch in KNOWN_CHANNELS:
        if q in ch["title"].lower() or q in ch["slug"].lower():
            ch_url = f"{ROMABAR_BASE}/albaplayer/{ch['stream_slug']}/"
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
    today_matches = get_items_list(f"{BASE_URL}/today-matches/")
    for m in today_matches:
        if q in m["title"].lower() or q in m.get("original_title", "").lower():
            results.append(m)

    return results

