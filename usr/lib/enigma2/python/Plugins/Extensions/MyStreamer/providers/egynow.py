import base64
import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://www.egynow.buzz"
QUEST_URL = "https://egynow.quest"
ROMABAR_BASE = "https://www.romabar.info"
MATCHLIVE_BASE = "https://pl.matchlivehd.com"
GOALKOOORA_BASE = "https://goalkooora.info"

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
        write_log(f"EgyNow _request_get status {resp.status_code} for {norm_url}")
    except Exception as e:
        write_log(f"EgyNow _request_get error on {norm_url}: {e}")
    return None


def clean_title(title):
    if not title:
        return ""
    t = str(title).strip()
    t = re.sub(
        r"[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


KNOWN_CHANNELS = [
    # beIN Sports
    {"slug": "bein-1", "goalkooora_slug": "bein1",
     "title": "beIN Sports 1 HD (بي إن سبورتس 1)", "group": "bein", "num": 1},
    {"slug": "bein-2", "goalkooora_slug": "bein2",
     "title": "beIN Sports 2 HD (بي إن سبورتس 2)", "group": "bein", "num": 2},
    {"slug": "bein-3", "goalkooora_slug": "bein3",
     "title": "beIN Sports 3 HD (بي إن سبورتس 3)", "group": "bein", "num": 3},
    {"slug": "bein-4", "goalkooora_slug": "bein4",
     "title": "beIN Sports 4 HD (بي إن سبورتس 4)", "group": "bein", "num": 4},
    {"slug": "bein-5", "goalkooora_slug": "bein5",
     "title": "beIN Sports 5 HD (بي إن سبورتس 5)", "group": "bein", "num": 5},
    {"slug": "bein-6", "goalkooora_slug": "bein6",
     "title": "beIN Sports 6 HD (بي إن سبورتس 6)", "group": "bein", "num": 6},
    {"slug": "bein-7", "goalkooora_slug": "bein7",
     "title": "beIN Sports 7 HD (بي إن سبورتس 7)", "group": "bein", "num": 7},
    {"slug": "bein-8", "goalkooora_slug": "bein8",
     "title": "beIN Sports 8 HD (بي إن سبورتس 8)", "group": "bein", "num": 8},
    {"slug": "bein-9", "goalkooora_slug": "bein9",
     "title": "beIN Sports 9 HD (بي إن سبورتس 9)", "group": "bein", "num": 9},
    {"slug": "bein-10", "goalkooora_slug": "bein10",
     "title": "beIN Sports 10 HD (بي إن سبورتس 10)", "group": "bein", "num": 10},
    # Arab & Regional Sports
    {"slug": "alkass-1", "goalkooora_slug": "alkass1",
     "title": "Al Kass 1 HD (قناة الكأس 1)", "group": "arab", "num": 11},
    {"slug": "alkass-2", "goalkooora_slug": "alkass2",
     "title": "Al Kass 2 HD (قناة الكأس 2)", "group": "arab", "num": 12},
    {"slug": "thmanya1", "goalkooora_slug": "ssc1",
     "title": "Thmanyah 1 / SSC 1 HD (ثمانية 1)", "group": "arab", "num": 13},
    {"slug": "thmanya-2", "goalkooora_slug": "ssc2",
     "title": "Thmanyah 2 / SSC 2 HD (ثمانية 2)", "group": "arab", "num": 14},
    {"slug": "ssc1", "goalkooora_slug": "ssc1",
     "title": "SSC Sport 1 HD (إس إس سي 1)", "group": "arab", "num": 15},
    {"slug": "ssc2", "goalkooora_slug": "ssc2",
     "title": "SSC Sport 2 HD (إس إس سي 2)", "group": "arab", "num": 16},
    {"slug": "on-time-1", "goalkooora_slug": "ontime1",
     "title": "On Time Sports 1 (أون تايم 1)", "group": "arab", "num": 17},
    {"slug": "on-time-2", "goalkooora_slug": "ontime2",
     "title": "On Time Sports 2 (أون تايم 2)", "group": "arab", "num": 18},
    {"slug": "ad-sport-1", "goalkooora_slug": "adsport1",
     "title": "Abu Dhabi Sports 1 (أبوظبي الرياضية 1)", "group": "arab", "num": 19},
]


def _match_channel_from_text(channel_text):
    if not channel_text:
        return None
    txt = channel_text.lower()

    # 1. beIN Sports
    if any(k in txt for k in ["bein", "بي ان", "بي إن", "بين"]):
        m = re.search(r"(\d+)", txt)
        num = int(m.group(1)) if m else 1
        for ch in KNOWN_CHANNELS:
            if ch.get("group") == "bein" and ch.get("num") == num:
                return ch
        return next((c for c in KNOWN_CHANNELS if c["slug"] == "bein-1"), None)

    # 2. Al Kass
    if any(k in txt for k in ["كأس", "الكاس", "alkass", "kass"]):
        num = 2 if "2" in txt else 1
        slug = f"alkass-{num}"
        return next((c for c in KNOWN_CHANNELS if c["slug"] == slug), None)

    # 3. SSC / Thmanyah
    if any(k in txt for k in ["ssc", "ثمانية", "thmanyah", "thmanya"]):
        num = 2 if "2" in txt else 1
        slug = f"ssc{num}"
        return next((c for c in KNOWN_CHANNELS if c["slug"] == slug), None)

    # 4. On Time Sports
    if any(k in txt for k in ["أون", "اون", "ontime", "on time"]):
        num = 2 if "2" in txt else 1
        slug = f"on-time-{num}"
        return next((c for c in KNOWN_CHANNELS if c["slug"] == slug), None)

    # 5. Abu Dhabi Sports
    if any(k in txt for k in ["أبوظبي", "ابوظبي", "ad sport", "ad-sport"]):
        return next((c for c in KNOWN_CHANNELS if c["slug"] == "ad-sport-1"), None)

    # Direct match against titles or slugs
    for ch in KNOWN_CHANNELS:
        if ch["slug"].lower() in txt or ch["title"].lower() in txt:
            return ch

    return None


def get_categories():
    """Return categories for live matches and sports TV channels."""
    write_log("EgyNow fetching categories")
    return [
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


def _parse_buzz_match_card(card):
    wrapper = card.find(class_="match-card-wrapper")
    if not wrapper:
        return None
    tok = wrapper.get("data-token")
    if not tok:
        return None
    try:
        d1 = base64.b64decode(tok).decode("utf-8")
        d2 = base64.b64decode(d1).decode("utf-8")
    except Exception:
        return None

    parsed_d2 = urllib.parse.urlparse(d2)
    params = urllib.parse.parse_qs(parsed_d2.query)

    u_b64 = params.get("u", [""])[0]
    watch_url = ""
    if u_b64:
        try:
            watch_url = base64.b64decode(
                urllib.parse.unquote(u_b64)).decode("utf-8")
        except Exception:
            watch_url = ""

    t1_name = params.get("team1", [""])[0]
    t2_name = params.get("team2", [""])[0]
    logo1 = params.get("team1img", [""])[0]
    logo2 = params.get("team2img", [""])[0]
    league = params.get("league", [""])[0]
    date_str = params.get("date", [""])[0]

    time_el = wrapper.find(class_="match-time")
    match_time = time_el.get_text(strip=True) if time_el else ""
    if not match_time and date_str and " " in date_str:
        match_time = date_str.split(" ")[1][:5]

    st_badge = wrapper.find(class_="statumatch")
    st_classes = st_badge.get("class", []) if st_badge else []
    is_live = "playing" in st_classes
    is_finished = "finished" in st_classes

    info_el = wrapper.find(class_="match-info")
    channel = ""
    comm = ""
    if info_el:
        spans = [sp.get_text(strip=True)
                 for sp in info_el.find_all("span") if sp.get_text(strip=True)]
        if len(spans) >= 1:
            channel = spans[0]
        if len(spans) >= 2:
            comm = spans[1]

    match_url = urllib.parse.urljoin(BASE_URL, d2)
    embed_params = {
        "t1": t1_name,
        "t2": t2_name,
        "ch": channel,
        "comm": comm,
        "lg": league,
        "watch": watch_url,
    }
    sep = "&" if "?" in match_url else "?"
    match_url = f"{match_url}{sep}{urllib.parse.urlencode(embed_params)}"

    status_txt = "مباشر" if is_live else (
        "انتهت" if is_finished else "لم تبدأ")
    icon = "🔴 [مباشر]" if is_live else (
        "🏁 [انتهت]" if is_finished else "⏳ [لم تبدأ]")
    match_name = f"{t1_name} ضد {t2_name}" if (
        t1_name and t2_name) else "مباراة اليوم"
    time_str = f" ({match_time})" if match_time else ""
    formatted_title = f"{icon} {match_name}{time_str}"
    if league:
        formatted_title += f" | {league}"
    if channel and channel != "غير معروف":
        formatted_title += f" 📺 {channel}"

    return {
        "title": formatted_title,
        "original_title": match_name,
        "url": match_url,
        "poster": logo1 or logo2,
        "backdrop": logo2 or logo1,
        "year": match_time or date_str,
        "duration": channel or "90'",
        "quality": "HD",
        "rating": "LIVE" if is_live else "HD",
        "type": "movie",
        "is_match": True,
        "team1": t1_name,
        "team2": t2_name,
        "logo1": logo1,
        "logo2": logo2,
        "score": "",
        "match_time": match_time,
        "match_date": date_str,
        "status": status_txt,
        "is_live": is_live,
        "is_finished": is_finished,
        "channel": channel,
        "commentator": comm,
        "league": league,
    }


def _parse_quest_match_card(card):
    classes = card.get("class", [])
    if isinstance(classes, str):
        classes = classes.split()
    is_live = "live" in classes
    is_finished = "finished" in classes

    a = card.find("a", href=True)
    match_url = a["href"].strip() if a else ""

    t1 = card.find(class_="TM1")
    t2 = card.find(class_="TM2")
    tm1 = (
        t1.find(class_="TM_Name").get_text(strip=True)
        if t1 and t1.find(class_="TM_Name")
        else (t1.get_text(strip=True) if t1 else "")
    )
    tm2 = (
        t2.find(class_="TM_Name").get_text(strip=True)
        if t2 and t2.find(class_="TM_Name")
        else (t2.get_text(strip=True) if t2 else "")
    )

    img1_tag = t1.find("img") if t1 else None
    img2_tag = t2.find("img") if t2 else None
    logo1 = (img1_tag.get("data-src") or img1_tag.get("src")
             or "") if img1_tag else ""
    logo2 = (img2_tag.get("data-src") or img2_tag.get("src")
             or "") if img2_tag else ""

    time_el = card.find(class_="MT_Time")
    match_time = time_el.get_text(strip=True) if time_el else ""

    res_el = card.find(class_="MT_Result")
    score = res_el.get_text(strip=True) if res_el else ""

    stat_el = card.find(class_="MT_Stat")
    stat_txt = (
        stat_el.get_text(strip=True)
        if stat_el
        else ("مباشر" if is_live else ("انتهت" if is_finished else "لم تبدأ"))
    )

    info_lis = [li.get_text(strip=True) for li in card.select(".MT_Info li")]
    ch = info_lis[0] if len(info_lis) > 0 else ""
    comm = info_lis[1] if len(info_lis) > 1 else ""
    league = info_lis[2] if len(info_lis) > 2 else ""

    status_txt = stat_txt or ("مباشر" if is_live else (
        "انتهت" if is_finished else "لم تبدأ"))
    icon = "🔴 [مباشر]" if is_live else (
        "🏁 [انتهت]" if is_finished else "⏳ [لم تبدأ]")
    match_name = f"{tm1} ضد {tm2}" if (
        tm1 and tm2) else clean_title(a.get("title") or "مباراة اليوم")
    score_str = f" ({score})" if (score and score != "-") else ""
    time_str = f" ({match_time})" if match_time else ""
    formatted_title = f"{icon} {match_name}{score_str}{time_str}"
    if league:
        formatted_title += f" | {league}"
    if ch and ch != "غير معروف":
        formatted_title += f" 📺 {ch}"

    params = {}
    if tm1:
        params["t1"] = tm1
    if tm2:
        params["t2"] = tm2
    if ch:
        params["ch"] = ch
    if comm:
        params["comm"] = comm
    if league:
        params["lg"] = league

    if params and match_url:
        sep = "&" if "?" in match_url else "?"
        match_url = f"{match_url}{sep}{urllib.parse.urlencode(params)}"

    return {
        "title": formatted_title,
        "original_title": match_name,
        "url": match_url,
        "poster": logo1 or logo2,
        "backdrop": logo2 or logo1,
        "year": match_time,
        "duration": ch or "90'",
        "quality": "HD",
        "rating": score or ("LIVE" if is_live else "HD"),
        "type": "movie",
        "is_match": True,
        "team1": tm1,
        "team2": tm2,
        "logo1": logo1,
        "logo2": logo2,
        "score": score,
        "match_time": match_time,
        "match_date": "",
        "status": status_txt,
        "is_live": is_live,
        "is_finished": is_finished,
        "channel": ch,
        "commentator": comm,
        "league": league,
    }


def get_items_list(url):
    write_log(f"EgyNow fetching items: {url}")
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
        write_log(f"EgyNow loaded {len(items)} channels")
        return items

    # 2. Match schedule pages
    u_lower = url.lower()
    is_yesterday = "yesterday" in u_lower
    is_tomorrow = "tomorrow" in u_lower

    if is_yesterday:
        target_quest_url = f"{QUEST_URL}/matches-yesterday/"
    elif is_tomorrow:
        target_quest_url = f"{QUEST_URL}/matches-tomorrow/"
    else:
        target_quest_url = f"{QUEST_URL}/matches-today/"

    # Fetch matches from egynow.quest
    resp_quest = _request_get(target_quest_url)
    seen_titles = set()

    if resp_quest:
        try:
            soup = BeautifulSoup(resp_quest.text, "html.parser")
            cards = soup.find_all(class_=lambda c: c and "AY_Match" in c)
            for card in cards:
                parsed = _parse_quest_match_card(card)
                if not parsed:
                    continue
                orig = parsed.get("original_title", "")
                if orig in seen_titles:
                    continue
                seen_titles.add(orig)
                items.append(parsed)
        except Exception as e:
            write_log(f"EgyNow get_items_list quest parse error: {e}")

    # For today's matches, also check egynow.buzz for live stream links
    if not is_yesterday and not is_tomorrow:
        resp_buzz = _request_get(f"{BASE_URL}/matches-today")
        if resp_buzz:
            try:
                soup_buzz = BeautifulSoup(resp_buzz.text, "html.parser")
                cards_buzz = soup_buzz.find_all(class_="match-card")
                for c in cards_buzz:
                    b_item = _parse_buzz_match_card(c)
                    if not b_item:
                        continue
                    b_orig = b_item.get("original_title", "")

                    # Check if already in items, if so update with buzz direct watch URL
                    matched = False
                    for existing in items:
                        ex_orig = existing.get("original_title", "")
                        if (b_item["team1"] and b_item["team1"] in ex_orig) or (
                                b_item["team2"] and b_item["team2"] in ex_orig):
                            # Append buzz watch parameter
                            if "watch=" in b_item["url"]:
                                sep = "&" if "?" in existing["url"] else "?"
                                existing["url"] = f"{existing['url']}{sep}buzz_url={urllib.parse.quote(b_item['url'])}"
                            matched = True
                            break

                    if not matched and b_orig not in seen_titles:
                        seen_titles.add(b_orig)
                        items.insert(0, b_item)
            except Exception as e:
                write_log(f"EgyNow get_items_list buzz error: {e}")

    # If quest returned nothing and it is today, try buzz homepage
    if not items and not is_yesterday and not is_tomorrow:
        resp_home = _request_get(f"{BASE_URL}/")
        if resp_home:
            try:
                soup_home = BeautifulSoup(resp_home.text, "html.parser")
                cards_home = soup_home.find_all(class_="match-card")
                for c in cards_home:
                    b_item = _parse_buzz_match_card(c)
                    if b_item and b_item.get("original_title") not in seen_titles:
                        seen_titles.add(b_item["original_title"])
                        items.append(b_item)
            except Exception as e:
                write_log(f"EgyNow get_items_list homepage error: {e}")

    write_log(f"EgyNow loaded {len(items)} matches from {url}")
    return items


def get_series_episodes(series_url):
    return []


def _extract_host_name(url):
    if not url:
        return "Server"
    try:
        domain = urllib.parse.urlparse(url).netloc.replace("www.", "").lower()
        if "shootsimo" in domain:
            return "Shootsimo"
        if "goalkooora" in domain:
            return "GoalKooora"
        if "egynow" in domain:
            return "EgyNow HD"
        if "romabar" in domain:
            return "AlbaPlayer"
        if "matchlivehd" in domain:
            return "MatchLiveHD"
        parts = domain.split(".")
        if len(parts) >= 2:
            return parts[-2].capitalize()
        return domain.capitalize()
    except Exception:
        return "Server"


def get_movie_details(movie_url):
    details = {
        "title": "",
        "original_title": "",
        "url": movie_url,
        "poster": "",
        "backdrop": "",
        "plot": "",
        "rating": "LIVE",
        "year": "Live",
        "quality": "HD",
        "options": [],
        "type": "movie",
        "is_match": True,
    }

    try:
        write_log(f"EgyNow fetching details: {movie_url}")
        parsed = urllib.parse.urlparse(movie_url)
        q_params = urllib.parse.parse_qs(parsed.query)

        t1 = q_params.get("t1", [""])[0]
        t2 = q_params.get("t2", [""])[0]
        ch_param = q_params.get("ch", [""])[0]
        comm_param = q_params.get("comm", [""])[0]
        lg_param = q_params.get("lg", [""])[0]
        watch_param = q_params.get("watch", [""])[0]
        buzz_url_param = q_params.get("buzz_url", [""])[0]
        u_param = q_params.get("u", [""])[0]

        # Check if direct channel URL
        if any(k in movie_url for k in ["romabar.info/albaplayer", "matchlivehd.com", "/channels/"]):
            details["is_match"] = False
            slug = movie_url.rstrip("/").split("/")[-1]
            ch_info = next(
                (c for c in KNOWN_CHANNELS if c["slug"] == slug), None)
            title_str = ch_info["title"] if ch_info else f"EgyNow Channel ({slug})"
            details["title"] = title_str
            details["original_title"] = title_str
            details["plot"] = f"بث مباشر لقناة: {title_str}\nجودة البث: HD بجودات متعددة وسيرفرات مباشرة تعمل على مدار الساعة."

            options = [
                {
                    "title": "[بث مباشر] - سيرفر 1 (AlbaPlayer HD)",
                    "action": "watch",
                    "watch_url": f"{ROMABAR_BASE}/albaplayer/{slug}/?serv=1",
                    "server": "AlbaPlayer HD",
                    "host": "Romabar",
                    "server_name": "سيرفر 1 (HD)",
                    "quality": "HD",
                    "size": "LIVE",
                },
                {
                    "title": "[بث مباشر] - سيرفر 2 (AlbaPlayer SD)",
                    "action": "watch",
                    "watch_url": f"{ROMABAR_BASE}/albaplayer/{slug}/?serv=2",
                    "server": "AlbaPlayer SD",
                    "host": "Romabar",
                    "server_name": "سيرفر 2 (SD)",
                    "quality": "SD",
                    "size": "LIVE",
                },
            ]

            if ch_info and ch_info.get("goalkooora_slug"):
                gk_slug = ch_info["goalkooora_slug"]
                options.append({
                    "title": "[بث مباشر] - سيرفر 3 (GoalKooora Live)",
                    "action": "watch",
                    "watch_url": f"{GOALKOOORA_BASE}/live/{gk_slug}.php/",
                    "server": "GoalKooora",
                    "host": "GoalKooora",
                    "server_name": "سيرفر 3 (GoalKooora)",
                    "quality": "HD",
                    "size": "LIVE",
                })

            details["options"] = options
            return details

        # Match Page
        match_title = f"{t1} ضد {t2}" if (t1 and t2) else "مباراة اليوم بث مباشر"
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
            "بث مباشر للمباراة بجودة عالية عبر سيرفرات EgyNow وسيرفرات القنوات الناقلة المباشرة.")
        details["plot"] = "\n".join(plot_parts)

        options = []

        # 1. Direct watch URL from query parameter
        if watch_param:
            options.append({
                "title": "[بث مباشر] - سيرفر رئيسي (EgyNow Direct)",
                "action": "watch",
                "watch_url": watch_param,
                "server": "EgyNow Direct",
                "host": "EgyNow",
                "server_name": "سيرفر رئيسي",
                "quality": "HD",
                "size": "LIVE",
            })

        # 2. Check u parameter (base64 token)
        if not watch_param and u_param:
            try:
                dec_u = base64.b64decode(
                    urllib.parse.unquote(u_param)).decode("utf-8")
                if dec_u.startswith("http"):
                    options.append({
                        "title": "[بث مباشر] - سيرفر رئيسي (EgyNow Direct)",
                        "action": "watch",
                        "watch_url": dec_u,
                        "server": "EgyNow Direct",
                        "host": "EgyNow",
                        "server_name": "سيرفر رئيسي",
                        "quality": "HD",
                        "size": "LIVE",
                    })
            except Exception:
                pass

        # 3. Check buzz_url attached parameter
        if buzz_url_param:
            b_parsed = urllib.parse.urlparse(buzz_url_param)
            b_q = urllib.parse.parse_qs(b_parsed.query)
            b_watch = b_q.get("watch", [""])[0]
            if b_watch:
                options.append({
                    "title": "[بث مباشر] - سيرفر إيجي ناو (EgyNow Stream)",
                    "action": "watch",
                    "watch_url": b_watch,
                    "server": "EgyNow Stream",
                    "host": "EgyNow",
                    "server_name": "سيرفر إيجي ناو",
                    "quality": "HD",
                    "size": "LIVE",
                })

        # 4. Check the broadcast channel associated with this match
        matched_channel = _match_channel_from_text(ch_param)
        if matched_channel:
            slug = matched_channel["slug"]
            gk_slug = matched_channel.get("goalkooora_slug", slug)
            ch_name = matched_channel["title"]

            options.append({
                "title": f"[بث مباشر] - سيرفر قناة {ch_name} (سيرفر 1 HD)",
                "action": "watch",
                "watch_url": f"{ROMABAR_BASE}/albaplayer/{slug}/?serv=1",
                "server": "Romabar HD",
                "host": "AlbaPlayer",
                "server_name": f"{ch_name} (HD)",
                "quality": "HD",
                "size": "LIVE",
            })
            options.append({
                "title": f"[بث مباشر] - سيرفر قناة {ch_name} (سيرفر 2 SD)",
                "action": "watch",
                "watch_url": f"{ROMABAR_BASE}/albaplayer/{slug}/?serv=2",
                "server": "Romabar SD",
                "host": "AlbaPlayer",
                "server_name": f"{ch_name} (SD)",
                "quality": "SD",
                "size": "LIVE",
            })
            if matched_channel["group"] == "bein":
                options.append({
                    "title": f"[بث مباشر] - سيرفر قناة {ch_name} (GoalKooora Live)",
                    "action": "watch",
                    "watch_url": f"{GOALKOOORA_BASE}/live/{gk_slug}.php/",
                    "server": "GoalKooora",
                    "host": "GoalKooora",
                    "server_name": f"{ch_name} (GoalKooora)",
                    "quality": "HD",
                    "size": "LIVE",
                })
            elif matched_channel["group"] == "arab":
                options.append({
                    "title": f"[بث مباشر] - سيرفر قناة {ch_name} (MatchLiveHD)",
                    "action": "watch",
                    "watch_url": f"{MATCHLIVE_BASE}/albaplayer/{slug}/?serv=1",
                    "server": "MatchLiveHD",
                    "host": "MatchLiveHD",
                    "server_name": f"{ch_name} (MatchLiveHD)",
                    "quality": "HD",
                    "size": "LIVE",
                })

        # 5. Fallback if no options were found yet: fetch match page directly
        if not options and movie_url.startswith("http"):
            resp = _request_get(movie_url)
            if resp:
                soup = BeautifulSoup(resp.text, "html.parser")
                for ifr in soup.find_all("iframe", src=True):
                    src = ifr["src"].strip()
                    if src.startswith("//"):
                        src = "https:" + src
                    hname = _extract_host_name(src)
                    options.append({
                        "title": f"[بث مباشر] - سيرفر {hname}",
                        "action": "watch",
                        "watch_url": src,
                        "server": hname,
                        "host": hname,
                        "server_name": hname,
                        "quality": "HD",
                        "size": "LIVE",
                    })

        # 6. Fallback options to main channels if list is still empty
        if not options:
            for ch in KNOWN_CHANNELS[:4]:
                options.append({
                    "title": f"[بث مباشر] - {ch['title']} (سيرفر احتياطي)",
                    "action": "watch",
                    "watch_url": f"{ROMABAR_BASE}/albaplayer/{ch['slug']}/?serv=1",
                    "server": ch["title"],
                    "host": "AlbaPlayer",
                    "server_name": ch["title"],
                    "quality": "HD",
                    "size": "LIVE",
                })

        details["options"] = options

    except Exception as e:
        write_log(f"EgyNow get_movie_details error: {e}")

    write_log(
        f"EgyNow loaded {len(details['options'])} options for: {details['title']}")
    return details


def get_video_stream_url(watch_url):
    """Resolve stream URL into a playable HLS m3u8 stream with headers."""
    write_log(f"EgyNow resolving stream URL: {watch_url}")
    if not watch_url:
        return None

    try:
        # Case 1: egynow.my onlive watch page with _sData
        if "egynow.my" in watch_url or "onlive/watch.php" in watch_url:
            r = session.get(watch_url, headers=get_headers(
                referer=f"{BASE_URL}/"), timeout=10)
            m = re.search(r'const\s+_sData\s*=\s*\[\s*"([^"]+)"', r.text)
            if m:
                val = m.group(1)
                embed_url = base64.b64decode(val[::-1]).decode("utf-8")
                write_log(f"EgyNow decoded embed URL: {embed_url}")
                return get_video_stream_url(embed_url)

        # Case 2: goalkooora embed
        if "goalkooora.info" in watch_url:
            r = session.get(watch_url, headers=get_headers(
                referer="https://www.egynow.my/"), timeout=10)
            soup = BeautifulSoup(r.text, "html.parser")
            ifr = soup.find("iframe", src=True)
            if ifr:
                ifr_src = ifr["src"].strip()
                if ifr_src.startswith("//"):
                    ifr_src = "https:" + ifr_src
                write_log(f"EgyNow following goalkooora iframe: {ifr_src}")
                return get_video_stream_url(ifr_src)

        # Case 3: shootsimo player
        if "shootsimo.net" in watch_url:
            r = session.get(watch_url, headers=get_headers(
                referer=f"{GOALKOOORA_BASE}/"), timeout=10)
            m = re.search(r'const\s+streamUrl\s*=\s*"([^"]+)"', r.text)
            if not m:
                m = re.search(
                    r'''["'](https?://[^\s"'<>]+\.m3u8[^\s"'<>]*)["']''', r.text)
            if m:
                stream_url = m.group(1)
                return {
                    "type": "hls",
                    "stream_url": stream_url,
                    "referer": "https://2.shootsimo.net/",
                    "user_agent": get_current_user_agent(),
                }

        # Case 4: albaplayer (Romabar / MatchLiveHD)
        if "albaplayer" in watch_url:
            r = session.get(watch_url, headers=get_headers(
                referer=f"{BASE_URL}/"), timeout=8)
            text = r.text
            m3u8s = re.findall(
                r'''https?://[^\s"'<>]+\.m3u8[^\s"'<>]*''', text)
            for m in m3u8s:
                if any(k in m for k in ["brightcove", "shootsimo", "proxy.php", "hls", "stream"]):
                    return {
                        "type": "hls",
                        "stream_url": m,
                        "referer": watch_url,
                        "user_agent": get_current_user_agent(),
                    }

            soup = BeautifulSoup(text, "html.parser")
            for ifr in soup.find_all("iframe", src=True):
                src = ifr["src"].strip()
                if src.startswith("//"):
                    src = "https:" + src
                if any(k in src for k in ["shootsimo", "brightcove", "m9", "live", "stream"]):
                    res = get_video_stream_url(src)
                    if res:
                        return res

        # Case 5: LiteUrlParser generic resolver
        parser = LiteUrlParser(session=session)
        res = parser.resolve(watch_url, referer=f"{BASE_URL}/")
        if res:
            return res

        # Fallback for m3u8 link
        if ".m3u8" in watch_url.lower():
            return {
                "type": "hls",
                "stream_url": watch_url,
                "referer": f"{BASE_URL}/",
                "user_agent": get_current_user_agent(),
            }

    except Exception as e:
        write_log(f"EgyNow get_video_stream_url error for {watch_url}: {e}")

    return {
        "type": "hls" if ".m3u8" in watch_url else "mp4",
        "stream_url": watch_url,
        "referer": f"{BASE_URL}/",
        "user_agent": get_current_user_agent(),
    }


def get_direct_file_url(download_url):
    return get_video_stream_url(download_url)


def search(query):
    write_log(f"EgyNow searching for: {query}")
    if not query:
        return []

    q = query.strip().lower()
    results = []

    # 1. Match known channels
    for ch in KNOWN_CHANNELS:
        if q in ch["title"].lower() or q in ch["slug"].lower():
            ch_url = f"{ROMABAR_BASE}/albaplayer/{ch['slug']}/"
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

    # 2. Match today's matches
    try:
        today_matches = get_items_list(f"{BASE_URL}/matches-today/")
        for m in today_matches:
            title_text = m.get("original_title", "") or m.get("title", "")
            if q in title_text.lower():
                results.append(m)
    except Exception as e:
        write_log(f"EgyNow search matches error: {e}")

    return results
