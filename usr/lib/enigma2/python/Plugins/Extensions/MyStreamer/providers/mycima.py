import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://my-cima.net"
MAIN_PATH = "/1unj/"

session = requests.Session()
adapter = requests.adapters.HTTPAdapter(
    pool_connections=10, pool_maxsize=10, max_retries=3)
session.mount("http://", adapter)
session.mount("https://", adapter)


def get_headers(referer=None):
    return {
        "User-Agent": get_current_user_agent(),
        "Referer": referer or f"{BASE_URL}{MAIN_PATH}",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "ar,en-US;q=0.7,en;q=0.3",
    }


def _normalize_url(url):
    if not url:
        return ""
    u = str(url).strip()
    if u.startswith("//"):
        return "https:" + u
    if u.startswith("/"):
        return urllib.parse.urljoin(f"{BASE_URL}/", u)
    return u


def _absolute_url(url):
    return _normalize_url(url)


def _request_get(url, referer=None, timeout=12):
    norm_url = _normalize_url(url)
    try:
        resp = session.get(norm_url, headers=get_headers(referer=referer), timeout=timeout)
        if resp.status_code == 200:
            return resp
        write_log(f"MyCima _request_get status {resp.status_code} for {norm_url}")
    except Exception as e:
        write_log(f"MyCima _request_get error on {norm_url}: {e}")
    return None


def clean_title(title):
    if not title:
        return ""
    t = str(title).strip()
    t = re.sub(r"[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]", " ", t)

    prefix_pat = (
        r"^(?:(?:مشاهدة\s+(?:و\s*تحميل\s+)?)?|(?:تحميل\s+)?)?"
        r"(?:فيلم|فلم|مسلسل|انمي|أنمي|برنامج|كرتون|سلسلة|عرض)?\s*"
    )

    changed = True
    while changed:
        before = t
        t = re.sub(prefix_pat, "", t, flags=re.I).strip()
        t = re.sub(r"^(?:مشاهدة\s+(?:و\s*تحميل\s+)?|تحميل\s+)", "", t, flags=re.I).strip()
        t = re.sub(r"^فيلم\s+", "", t, flags=re.I).strip()
        t = re.sub(r"^مسلسل\s+", "", t, flags=re.I).strip()
        t = re.sub(r"^انمي\s+", "", t, flags=re.I).strip()
        changed = (t != before)

    patterns = [
        r"\s+ماي\s*سيما(?:\s+|$)",
        r"\s+مترجم\s+اون\s*لاين(?:\s+|$)",
        r"\s+مترجم\s+اونلاين(?:\s+|$)",
        r"\s+مترجم\s+أون\s*لاين(?:\s+|$)",
        r"\s+مترجم\s+أونلاين(?:\s+|$)",
        r"\s+مدبلج\s+اون\s*لاين(?:\s+|$)",
        r"\s+مدبلج\s+اونلاين(?:\s+|$)",
        r"\s+مدبلج\s+أون\s*لاين(?:\s+|$)",
        r"\s+مدبلج\s+أونلاين(?:\s+|$)",
        r"\s+مترجم\s+للعربية(?:\s+|$)",
        r"\s+مدبلج\s+للعربية(?:\s+|$)",
        r"\s+مترجم\s+عربي(?:\s+|$)",
        r"\s+مدبلج\s+عربي(?:\s+|$)",
        r"\s+مترجم\s+كامل(?:\s+|$)",
        r"\s+مدبلج\s+كامل(?:\s+|$)",
        r"\s+مترجم\s+بالكامل(?:\s+|$)",
        r"\s+مدبلج\s+بالكامل(?:\s+|$)",
        r"\s+اون\s*لاين(?:\s+|$)",
        r"\s+اونلاين(?:\s+|$)",
        r"\s+أون\s*لاين(?:\s+|$)",
        r"\s+أونلاين(?:\s+|$)",
        r"\s+مترجم[ةه]?(?:\s+|$)",
        r"\s+مدبلج[ةه]?(?:\s+|$)",
        r"\s+كامل[ةه]?(?:\s+|$)",
        r"\s+نسخ[ةه]\s+[أا]صلي[ةه](?:\s+|$)",
        r"\s+بجود[ةه]\s+عالي[ةه](?:\s+|$)",
        r"\s+عالي\s+الجود[ةه](?:\s+|$)",
        r"\s+جود[ةه]\s+عالي[ةه](?:\s+|$)",
        r"\s+(?:1080p|720p|480p|2160p|4K|BluRay|WEB-DL|WEBRip|HDTC|CAM|HD|FHD|UHD|HDR|TS)(?:\s+|$)",
    ]

    changed = True
    while changed:
        before = t
        for pat in patterns:
            t = re.sub(pat, " ", t, flags=re.I).strip()
        t = re.sub(r"[\s\-_\|\:\.\,\;]+$", "", t).strip()
        changed = (t != before)

    return t or title


CATEGORIES = [
    {
        "title": "الرئيسية (Home)",
        "url": f"{BASE_URL}{MAIN_PATH}",
        "type": "mixed",
        "logo": "cat_mix_logo.png",
    },
    {
        "title": "أحدث الأفلام (Latest Movies)",
        "url": f"{BASE_URL}/movies.php",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أحدث المسلسلات (Latest Series)",
        "url": f"{BASE_URL}/all-series.php",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "أحدث الحلقات (Latest Episodes)",
        "url": f"{BASE_URL}/episodes.php",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "افلام ماي سيما (MyCima Movies)",
        "url": f"{BASE_URL}/category.php?cat=mycima-movies-29",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام اجنبي 2026 (Foreign Movies 2026)",
        "url": f"{BASE_URL}/category.php?cat=english-movies-mycima-7",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام عربي (Arabic Movies)",
        "url": f"{BASE_URL}/category.php?cat=aflam-3rby-mycima-6",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام هندي (Indian Movies)",
        "url": f"{BASE_URL}/category.php?cat=indian-movies-mycima-1",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام تركية (Turkish Movies)",
        "url": f"{BASE_URL}/category.php?cat=turkish-movies",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام كورية (Korean Movies)",
        "url": f"{BASE_URL}/category.php?cat=korean-movies",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام انمي (Anime Movies)",
        "url": f"{BASE_URL}/category.php?cat=anime-movies-Mycima",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام اسيوية (Asian Movies)",
        "url": f"{BASE_URL}/category.php?cat=asian-movies",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "مسلسلات ماي سيما (MyCima Series)",
        "url": f"{BASE_URL}/category.php?cat=mosalsalat-Mycima-6",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات اجنبية (Foreign Series)",
        "url": f"{BASE_URL}/category.php?cat=english-series-Mycima-1",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات عربي (Arabic Series)",
        "url": f"{BASE_URL}/category.php?cat=arabic-series-Mycima-5",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات تركية (Turkish Series)",
        "url": f"{BASE_URL}/category.php?cat=turkish-series-Mycima-wecima",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات كورية (Korean Series)",
        "url": f"{BASE_URL}/category.php?cat=korean-series-Mycima",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات هندي (Indian Series)",
        "url": f"{BASE_URL}/category.php?cat=indian-series-Mycima",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات انمي (Anime Series)",
        "url": f"{BASE_URL}/category.php?cat=anime-series-Mycima",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات اسيوية (Asian Series)",
        "url": f"{BASE_URL}/category.php?cat=asian-series-mycima",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات رمضان 2026 (Ramadan 2026)",
        "url": f"{BASE_URL}/category.php?cat=mosalsalat-ramadan-2026-mycima",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
]


def get_categories():
    return CATEGORIES


def get_items_list(url):
    write_log(f"MyCima fetching items: {url}")
    items = []
    resp = _request_get(url)
    if not resp:
        return items

    try:
        soup = BeautifulSoup(resp.text, "html.parser")

        cards = soup.select(".pm-ul-browse-videos li")
        if not cards:
            cards = soup.select("li.video-thumb")
        if not cards:
            cards = soup.select(".thumbnail")

        for card in cards:
            a_tag = None
            caption = card.find(class_="caption")
            if caption:
                a_tag = caption.find("a", href=True)
            if not a_tag:
                for a in card.find_all("a", href=True):
                    href = a.get("href", "")
                    if href and not href.startswith("#") and "login" not in href and "suggest" not in href:
                        a_tag = a
                        break

            if not a_tag:
                continue

            item_url = _absolute_url(a_tag["href"])
            raw_title = a_tag.get("title") or a_tag.get_text(strip=True)
            if not raw_title:
                continue

            # Poster
            img = card.find("img")
            poster = ""
            if img:
                poster = img.get("data-src") or img.get("src") or ""
            poster = _absolute_url(poster)

            # Year & Quality
            year = ""
            m_year = re.search(r"(?:19|20)\d{2}", raw_title)
            if m_year:
                year = m_year.group(0)

            quality = ""
            q_el = card.find(class_="hot") or card.find(class_="ribon")
            if q_el:
                quality = q_el.get_text(strip=True)

            # Duration
            duration = ""
            dur_el = card.find(class_="pm-label-duration")
            if dur_el:
                duration = dur_el.get_text(strip=True)

            # Determine content type: movie or series
            is_series = False
            if any(k in raw_title for k in ["مسلسل", "انمي", "برنامج", "موسم"]):
                if not any(k in raw_title for k in ["الحلقة", "حلقة"]):
                    is_series = True

            item_type = "series" if is_series else "movie"

            items.append({
                "title": clean_title(raw_title),
                "original_title": raw_title,
                "url": item_url,
                "poster": poster,
                "backdrop": poster,
                "year": year,
                "quality": quality,
                "duration": duration,
                "type": item_type,
            })

        # Pagination
        pag = soup.find("ul", class_="pagination")
        if pag:
            next_link = None
            for a in pag.find_all("a", href=True):
                txt = a.get_text(strip=True)
                href = a["href"]
                if txt in ["»", "التالي", "Next"] and href != "#":
                    next_link = href
                    break

            if not next_link:
                cur_li = pag.find("li", class_="active")
                cur_page = 1
                if cur_li:
                    m_cp = re.search(r"(\d+)", cur_li.get_text())
                    if m_cp:
                        cur_page = int(m_cp.group(1))
                target_page = str(cur_page + 1)
                for a in pag.find_all("a", href=True):
                    if a.get_text(strip=True) == target_page and a["href"] != "#":
                        next_link = a["href"]
                        break

            if next_link:
                next_url = _absolute_url(next_link)
                if next_url != url:
                    items.append({
                        "title": "الصفحة التالية >> (Next Page)",
                        "url": next_url,
                        "poster": "",
                        "type": "pagination",
                        "action": "load_more",
                    })

    except Exception as e:
        write_log(f"MyCima get_items_list error: {e}")

    write_log(f"MyCima loaded {len(items)} items from {url}")
    return items


def get_series_episodes(series_url):
    write_log(f"MyCima fetching series episodes: {series_url}")
    episodes = []
    resp = _request_get(series_url)
    if not resp:
        return episodes

    try:
        soup = BeautifulSoup(resp.text, "html.parser")

        series_title = ""
        h1 = soup.find("h1")
        if h1:
            series_title = clean_title(h1.get_text(strip=True))

        poster = ""
        meta_img = soup.find("meta", property="og:image")
        if meta_img:
            poster = meta_img.get("content", "")
        if not poster:
            p_div = soup.find(class_="video-bibplayer-poster")
            if p_div and "url(" in p_div.get("style", ""):
                m_bg = re.search(r"url\((['\"]?)(.*?)\1\)", p_div["style"])
                if m_bg:
                    poster = m_bg.group(2)
        poster = _absolute_url(poster)

        ep_box = soup.find("div", class_="SeasonsEpisodesMain") or soup.find("div", class_="SeasonsBox")
        raw_episodes = []
        seen_urls = set()

        if ep_box:
            for a in ep_box.find_all("a", href=True):
                href = _absolute_url(a["href"])
                if not href or href in seen_urls:
                    continue
                seen_urls.add(href)

                raw_t = a.get("title") or a.get_text(strip=True)
                m_ep = re.search(r"(?:الحلقة|حلقة)\s*(\d+)", raw_t)
                ep_num = int(m_ep.group(1)) if m_ep else 0

                raw_episodes.append({
                    "title": f"الحلقة {ep_num}" if ep_num > 0 else (raw_t or "الحلقة"),
                    "original_title": raw_t,
                    "url": href,
                    "poster": poster,
                    "series_title": series_title,
                    "series_poster": poster,
                    "ep_num": ep_num,
                    "type": "episode",
                })

        if not raw_episodes:
            cards = soup.select(".pm-ul-browse-videos li")
            for card in cards:
                a_tag = card.find(class_="caption")
                a = a_tag.find("a", href=True) if a_tag else card.find("a", href=True)
                if not a:
                    continue
                href = _absolute_url(a["href"])
                if not href or href in seen_urls:
                    continue
                seen_urls.add(href)

                raw_t = a.get("title") or a.get_text(strip=True)
                m_ep = re.search(r"(?:الحلقة|حلقة)\s*(\d+)", raw_t)
                ep_num = int(m_ep.group(1)) if m_ep else 0

                img = card.find("img")
                ep_poster = _absolute_url(img.get("data-src") or img.get("src") or "") if img else poster

                raw_episodes.append({
                    "title": f"الحلقة {ep_num}" if ep_num > 0 else (raw_t or "الحلقة"),
                    "original_title": raw_t,
                    "url": href,
                    "poster": ep_poster or poster,
                    "series_title": series_title,
                    "series_poster": poster,
                    "ep_num": ep_num,
                    "type": "episode",
                })

        raw_episodes.sort(key=lambda x: x["ep_num"] if x["ep_num"] > 0 else 9999)
        episodes = raw_episodes

    except Exception as e:
        write_log(f"MyCima get_series_episodes error: {e}")

    write_log(f"MyCima loaded {len(episodes)} episodes for {series_url}")
    return episodes


def _extract_host_name(url):
    try:
        domain = urllib.parse.urlparse(url).netloc.replace("www.", "")
        parts = domain.split(".")
        if len(parts) >= 2:
            return parts[-2].capitalize()
        return domain.capitalize()
    except Exception:
        return "Server"


def get_movie_details(url):
    write_log(f"MyCima fetching details: {url}")
    details = {
        "title": "",
        "original_title": "",
        "url": url,
        "poster": "",
        "backdrop": "",
        "plot": "",
        "rating": "N/A",
        "year": "",
        "genre": "",
        "quality": "",
        "options": [],
        "type": "movie",
    }

    resp = _request_get(url)
    if not resp:
        return details

    try:
        html = resp.text
        soup = BeautifulSoup(html, "html.parser")

        raw_title = ""
        h1 = soup.find("h1")
        if h1:
            raw_title = h1.get_text(strip=True)
        if not raw_title and soup.title:
            raw_title = soup.title.get_text(strip=True).split("-")[0].strip()

        details["original_title"] = raw_title
        details["title"] = clean_title(raw_title)

        poster = ""
        meta_img = soup.find("meta", property="og:image")
        if meta_img:
            poster = meta_img.get("content", "")
        if not poster:
            p_div = soup.find(class_="video-bibplayer-poster")
            if p_div and "url(" in p_div.get("style", ""):
                m_bg = re.search(r"url\((['\"]?)(.*?)\1\)", p_div["style"])
                if m_bg:
                    poster = m_bg.group(2)
        details["poster"] = _absolute_url(poster)
        details["backdrop"] = details["poster"]

        meta_desc = soup.find("meta", property="og:description")
        if meta_desc and meta_desc.get("content"):
            details["plot"] = meta_desc["content"].strip()
        else:
            p_desc = soup.find(class_="pm-video-watch-main") or soup.find(id="pm-description")
            if p_desc:
                details["plot"] = p_desc.get_text(" ", strip=True)

        m_year = re.search(r"(?:19|20)\d{2}", raw_title + " " + details["plot"])
        if m_year:
            details["year"] = m_year.group(0)

        genres = []
        for a in soup.select(".listCat a, .breadcrumb a"):
            gtxt = a.get_text(strip=True)
            if gtxt and gtxt not in ["الرئيسية", "الموقع", "Home"]:
                genres.append(gtxt)
        if genres:
            details["genre"] = " / ".join(genres[:3])

        q_m = re.search(r"(1080p|720p|480p|4K|2160p|BluRay|WEB-DL|WEBRip|HDCAM|HDTC|CAM|HD|FHD)", raw_title + " " + html, re.I)
        if q_m:
            details["quality"] = q_m.group(1).upper()

        if any(k in raw_title for k in ["مسلسل", "انمي", "برنامج", "حلقة"]):
            details["type"] = "series"

        vid = ""
        m_vid = re.search(r"[?&]vid=([a-zA-Z0-9]+)", url)
        if m_vid:
            vid = m_vid.group(1)
        else:
            m_vid = re.search(r"[?&]vid=([a-zA-Z0-9]+)", html)
            if m_vid:
                vid = m_vid.group(1)

        options = []
        seen_urls = set()

        if vid:
            # 1. Fetch Watch Servers from play.php?vid={vid}
            play_url = f"{BASE_URL}/play.php?vid={vid}"
            resp_play = _request_get(play_url, referer=url)
            if resp_play:
                soup_play = BeautifulSoup(resp_play.text, "html.parser")
                for li in soup_play.select(".list_servers li"):
                    btn = li.find(["button", "a"]) or li
                    server_name = btn.get_text(strip=True) or "سيرفر"
                    embed_data = btn.get("data-embed") or li.get("data-embed") or ""
                    
                    embed_url = ""
                    m_src = re.search(r"src=['\"]([^'\"]+)['\"]", embed_data)
                    if m_src:
                        embed_url = m_src.group(1)
                    if not embed_url:
                        embed_url = btn.get("data-url") or li.get("data-url") or ""

                    embed_url = _normalize_url(embed_url)
                    if not embed_url or not embed_url.startswith("http") or embed_url in seen_urls:
                        continue

                    seen_urls.add(embed_url)
                    host_name = _extract_host_name(embed_url)
                    display_host = host_name if host_name and host_name.lower() != "server" else server_name

                    options.append({
                        "title": f"[مشاهدة] - {display_host} ({server_name})" if server_name != display_host else f"[مشاهدة] - {display_host}",
                        "action": "watch",
                        "watch_url": embed_url,
                        "server": display_host,
                        "host": display_host,
                        "server_name": server_name,
                        "quality": details.get("quality") or "HD",
                        "size": details.get("quality") or "HD",
                    })

            # 2. Fetch Download Servers from downloads.php?vid={vid}
            dl_page_url = f"{BASE_URL}/downloads.php?vid={vid}"
            resp_dl = _request_get(dl_page_url, referer=url)
            if resp_dl:
                soup_dl = BeautifulSoup(resp_dl.text, "html.parser")
                for a in soup_dl.select(".downloadlist a"):
                    dl_url = a.get("href", "").strip()
                    if not dl_url or dl_url == "#" or dl_url.startswith("javascript:"):
                        continue
                    dl_url = _normalize_url(dl_url)
                    if not dl_url.startswith("http") or dl_url in seen_urls:
                        continue

                    seen_urls.add(dl_url)
                    s_label = a.get_text(strip=True) or "تحميل"
                    host_name = _extract_host_name(dl_url)
                    display_host = host_name if host_name and host_name.lower() != "server" else s_label

                    options.append({
                        "title": f"[تحميل] - {display_host}",
                        "action": "download",
                        "download_url": dl_url,
                        "server": display_host,
                        "host": display_host,
                        "server_name": display_host,
                        "quality": details.get("quality") or "HD",
                        "size": details.get("quality") or "HD",
                    })

        details["options"] = options

    except Exception as e:
        write_log(f"MyCima get_movie_details error: {e}")

    write_log(f"MyCima loaded {len(details['options'])} options for: {details['title']}")
    return details


def get_video_stream_url(watch_url):
    write_log(f"MyCima resolving video stream: {watch_url}")
    parser = LiteUrlParser(session=session)
    return parser.resolve(watch_url)


def get_direct_file_url(download_url):
    write_log(f"MyCima resolving direct file: {download_url}")
    parser = LiteUrlParser(session=session)
    return parser.resolve(download_url)


def search(query):
    encoded_q = urllib.parse.quote(query)
    search_url = f"{BASE_URL}/search.php?keywords={encoded_q}"
    return get_items_list(search_url)

