import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://tye.ahwaktv.net"
PORTAL_URL = "https://ahwaktv.net"
MIRROR_DOMAINS = ["ahwaktv.net", "yam.ahwaktv.net", "tye.ahwaktv.net"]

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
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "same-origin",
    }


def _normalize_url(url):
    if not url:
        return ""
    u = str(url).strip()
    if u.startswith("//"):
        return "https:" + u
    if not u.startswith("http://") and not u.startswith("https://"):
        return urllib.parse.urljoin(f"{BASE_URL}/", u)
    for m in ("ahwaktv.net", "yam.ahwaktv.net"):
        if f"//{m}" in u:
            u = u.replace(f"https://{m}", BASE_URL).replace(f"http://{m}", BASE_URL)
            break
    return u


def _request_get(url, referer=None, timeout=12):
    norm_url = _normalize_url(url)
    try:
        resp = session.get(norm_url, headers=get_headers(referer=referer), timeout=timeout)
        if resp.status_code == 200:
            return resp
        write_log(f"AhwakTV _request_get status {resp.status_code} for {norm_url}")
    except Exception as e:
        write_log(f"AhwakTV _request_get error on {norm_url}: {e}")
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
        t = re.sub(r"^(?:فيلم|فلم)\s+", "", t, flags=re.I).strip()
        changed = (t != before)

    patterns = [
        r"\s+اهواك\s*تي\s*في(?:\s+|$)",
        r"\s+اهواك\s*TV(?:\s+|$)",
        r"\s+AhwakTV(?:\s+|$)",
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
        r"\s+(?:1080p|720p|480p|2160p|4K|BluRay|WEB-DL|WEBRip|HDTC|CAM|HD|FHD|Full-HD|UHD|HDR|TS)(?:\s+|$)",
    ]

    changed = True
    while changed:
        before = t
        for pat in patterns:
            t = re.sub(pat, " ", t, flags=re.I).strip()
        t = re.sub(r"[\s\-_\|\:\.\,\;]+$", "", t).strip()
        changed = (t != before)

    return t or title


FALLBACK_CATEGORIES = [
    {
        "title": "الرئيسية (Home)",
        "url": f"{BASE_URL}/",
        "type": "movie",
        "logo": "cat_mix_logo.png",
    },
    {
        "title": "جديد الأفلام (New Movies)",
        "url": f"{BASE_URL}/newvideos.php",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "الأكثر مشاهدة (Top Viewed)",
        "url": f"{BASE_URL}/topvideos.php",
        "type": "movie",
        "logo": "cat_mix_logo.png",
    },
    {
        "title": "المسلسلات (All Series)",
        "url": f"{BASE_URL}/moslslat.php",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات رمضان 2026 (Ramadan Series 2026)",
        "url": f"{BASE_URL}/category.php?cat=ramdan-series-2026",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات رمضان 2025 (Ramadan Series 2025)",
        "url": f"{BASE_URL}/category.php?cat=moslslat-ramdan-2025",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات عربية 2025 (Arabic Series 2025)",
        "url": f"{BASE_URL}/category.php?cat=arabic-series-2025",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات عربية (Arabic Series)",
        "url": f"{BASE_URL}/category.php?cat=1moslslat-arbyaa",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات مصرية (Egyptian Series)",
        "url": f"{BASE_URL}/category.php?cat=moslslat-msriya",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات خليجية (Khaleeji Series)",
        "url": f"{BASE_URL}/category.php?cat=moslslat-Khalegia-2021",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات تركية مترجمة (Turkish Series Subbed)",
        "url": f"{BASE_URL}/category.php?cat=moslslat-turkiaa-motrgma",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات تركية مدبلجة (Turkish Series Dubbed)",
        "url": f"{BASE_URL}/category.php?cat=moslslat-turkiaa-modblga",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات أجنبية (Foreign Series)",
        "url": f"{BASE_URL}/category.php?cat=mosalslat-english",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات هندية (Indian Series)",
        "url": f"{BASE_URL}/category.php?cat=indian-series",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات آسيوية (Asian Series)",
        "url": f"{BASE_URL}/category.php?cat=moslslat-asia",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات كرتون وأنيميشن (Anime & Cartoon Series)",
        "url": f"{BASE_URL}/category.php?cat=moslslat-cartoon",
        "type": "series",
        "logo": "cat_anime_logo.png",
    },
    {
        "title": "أفلام عربية 2026 (Arabic Movies 2026)",
        "url": f"{BASE_URL}/category.php?cat=arabic-films-2026",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام عربية 2025 (Arabic Movies 2025)",
        "url": f"{BASE_URL}/category.php?cat=arabic-films-2025",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام عربي (Arabic Movies)",
        "url": f"{BASE_URL}/category.php?cat=aflam-arabya1",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام أجنبية 2026 (Foreign Movies 2026)",
        "url": f"{BASE_URL}/category.php?cat=english-movies-2026",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام أجنبية 2025 (Foreign Movies 2025)",
        "url": f"{BASE_URL}/category.php?cat=english-movies-2025",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام أجنبية (Foreign Movies)",
        "url": f"{BASE_URL}/category.php?cat=english-movies",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام تركية (Turkish Movies)",
        "url": f"{BASE_URL}/category.php?cat=aflam-turky",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام هندية (Indian Movies)",
        "url": f"{BASE_URL}/category.php?cat=aflam-hindi",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام آسيوية (Asian Movies)",
        "url": f"{BASE_URL}/category.php?cat=Asian-Movies",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام كرتون (Cartoon Movies)",
        "url": f"{BASE_URL}/category.php?cat=aflam-cartoon",
        "type": "movie",
        "logo": "cat_anime_logo.png",
    },
    {
        "title": "أفلام مدبلجة (Dubbed Movies)",
        "url": f"{BASE_URL}/category.php?cat=aflam-dub",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "مسرحيات (Plays)",
        "url": f"{BASE_URL}/category.php?cat=msr7yat",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "برامج تلفزيونية (TV Shows)",
        "url": f"{BASE_URL}/category.php?cat=tv-show",
        "type": "movie",
        "logo": "cat_mix_logo.png",
    },
]


def get_categories():
    """Extract categories dynamically from site navigation with curated fallback."""
    write_log("AhwakTV get_categories called")
    resp = _request_get(BASE_URL)
    if not resp:
        return FALLBACK_CATEGORIES

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        nav = soup.find("nav", class_=lambda c: c and "navmenu" in c.lower())
        if nav:
            live_cats = [
                {
                    "title": "الرئيسية (Home)",
                    "url": f"{BASE_URL}/",
                    "type": "movie",
                    "logo": "cat_mix_logo.png",
                }
            ]
            seen_urls = {f"{BASE_URL}/"}

            for a in nav.find_all("a", href=True):
                href = a["href"]
                raw_txt = a.get_text(" ", strip=True)

                if not raw_txt or any(skip in href.lower() for skip in ["modal", "login", "register", "javascript", "#"]):
                    continue
                if not any(k in href for k in ["category.php", "moslslat.php", "newvideos.php", "topvideos.php"]):
                    continue

                full_url = _normalize_url(href)
                if full_url in seen_urls:
                    continue
                seen_urls.add(full_url)

                c_type = "series" if any(w in raw_txt for w in ["مسلسل", "انمي", "أنمي", "دراما"]) and "فيلم" not in raw_txt else "movie"
                c_logo = "cat_series_logo.png" if c_type == "series" else "cat_movies_logo.png"

                live_cats.append({
                    "title": raw_txt,
                    "url": full_url,
                    "type": c_type,
                    "logo": c_logo,
                })

            if len(live_cats) > 5:
                return live_cats

    except Exception as e:
        write_log(f"AhwakTV get_categories error: {e}")

    return FALLBACK_CATEGORIES


def get_items_list(url):
    write_log(f"AhwakTV fetching items: {url}")
    items = []
    resp = _request_get(url)
    if not resp:
        return items

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        cards = soup.select(".pm-ul-browse-videos li, .thumbnail, .pm-video-thumb")
        seen_urls = set()

        for card in cards:
            a_tag = card.find("a", href=lambda h: h and ("watch.php" in h or "view-serie.php" in h))
            if not a_tag:
                continue

            item_url = _normalize_url(a_tag["href"])
            if not item_url or item_url in seen_urls or item_url == f"{BASE_URL}/":
                continue
            seen_urls.add(item_url)

            # Title
            caption = card.find(class_="caption")
            raw_title = ""
            if caption:
                raw_title = caption.get_text(" ", strip=True)
            if not raw_title:
                raw_title = a_tag.get("title") or a_tag.get_text(strip=True)
            if not raw_title:
                continue

            # Poster
            img = card.find("img")
            poster = ""
            if img:
                poster = (
                    img.get("data-echo")
                    or img.get("data-src")
                    or img.get("data-original")
                    or img.get("src")
                    or ""
                )
            poster = _normalize_url(poster)

            # Year
            year = ""
            m_year = re.search(r"(?:19|20)\d{2}", raw_title)
            if m_year:
                year = m_year.group(0)

            # Duration
            duration = ""
            dur_el = card.find(class_="pm-label-duration")
            if dur_el:
                duration = dur_el.get_text(strip=True)

            is_series = "view-serie.php" in item_url or "مسلسل" in raw_title

            items.append({
                "title": clean_title(raw_title),
                "original_title": raw_title,
                "url": item_url,
                "poster": poster,
                "backdrop": poster,
                "year": year,
                "quality": "HD",
                "duration": duration,
                "type": "series" if is_series else "movie",
            })

        # Pagination
        pag = soup.find("ul", class_=lambda c: c and "pagination" in c.lower())
        if pag:
            next_link = None
            for a in pag.find_all("a", href=True):
                txt = a.get_text(strip=True)
                href = a["href"]
                if any(k in txt for k in ["»", "التالي", "Next"]) and href != "#":
                    next_link = href
                    break

            if not next_link:
                curr_li = pag.find("li", class_="active")
                curr_page = 1
                if curr_li:
                    m_cp = re.search(r"(\d+)", curr_li.get_text())
                    if m_cp:
                        curr_page = int(m_cp.group(1))

                target_page = str(curr_page + 1)
                for a in pag.find_all("a", href=True):
                    if a.get_text(strip=True) == target_page and a["href"] != "#":
                        next_link = a["href"]
                        break

            if next_link:
                next_url = _normalize_url(next_link)
                if next_url != url:
                    items.append({
                        "title": "الصفحة التالية >> (Next Page)",
                        "url": next_url,
                        "poster": "",
                        "type": "pagination",
                        "action": "load_more",
                    })

    except Exception as e:
        write_log(f"AhwakTV get_items_list error: {e}")

    write_log(f"AhwakTV loaded {len(items)} items from {url}")
    return items


def get_series_episodes(series_url):
    """Extract episodes from a series page or watch page."""
    write_log(f"AhwakTV fetching episodes: {series_url}")
    episodes = []

    target_url = _normalize_url(series_url)

    # If it's a watch page, check if it links to view-serie.php
    if "watch.php" in target_url:
        resp_w = _request_get(target_url)
        if resp_w:
            soup_w = BeautifulSoup(resp_w.text, "html.parser")
            a_ser = soup_w.find("a", href=lambda h: h and "view-serie.php" in h)
            if a_ser and a_ser.get("href"):
                target_url = _normalize_url(a_ser["href"])

    resp = _request_get(target_url)
    if not resp:
        return episodes

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        cont = soup.find(class_=lambda c: c and any(k in c.lower() for k in ["seasonsepisodes", "seasonsbox", "seasons-on-serie"]))
        if not cont:
            cont = soup

        ep_links = cont.find_all("a", href=lambda h: h and "watch.php" in h)
        seen_urls = set()

        for a in ep_links:
            ep_url = _normalize_url(a["href"])
            if not ep_url or ep_url in seen_urls:
                continue
            seen_urls.add(ep_url)

            raw_title = a.get("title") or a.get_text(" ", strip=True)
            if not raw_title:
                continue

            ep_num = ""
            m_num = re.search(r"الحلقة\s*(\d+)", raw_title)
            if m_num:
                ep_num = m_num.group(1)

            display_title = f"الحلقة {ep_num}" if ep_num else clean_title(raw_title)

            img = a.find("img")
            poster = ""
            if img:
                poster = img.get("data-echo") or img.get("data-src") or img.get("src") or ""
            poster = _normalize_url(poster)

            episodes.append({
                "title": display_title,
                "url": ep_url,
                "poster": poster,
                "episode": int(ep_num) if ep_num.isdigit() else 1,
                "type": "episode",
            })

        episodes.sort(key=lambda x: x.get("episode", 0))

    except Exception as e:
        write_log(f"AhwakTV get_series_episodes error: {e}")

    write_log(f"AhwakTV loaded {len(episodes)} episodes for {series_url}")
    return episodes


def _extract_host_name(url):
    try:
        domain = urllib.parse.urlparse(url).netloc.replace("www.", "").lower()
        parts = domain.split(".")
        if len(parts) >= 2:
            name = parts[-2].capitalize()
        else:
            name = domain.capitalize()

        mapping = {
            "1vid": "1Vid",
            "Vk": "VK",
            "Vkvideo": "VKVideo",
            "Vidmoly": "Vidmoly",
            "Vidspeed": "VidSpeed",
            "Bysesukior": "Byse",
            "Bysetayico": "Byse",
            "Voe": "VOE",
            "Hgcloud": "HGCloud",
            "Playmogo": "Playmogo",
            "Uqload": "Uqload",
            "Mp4upload": "Mp4upload",
            "Mixdrop": "MixDrop",
            "Mixdropp": "MixDrop",
            "Ok": "OK",
            "Cdnplus": "CDNPlus",
            "Mp4plus": "MP4Plus",
            "Anafast": "AnaFast",
        }
        return mapping.get(name, name)
    except Exception:
        return "Server"


def get_movie_details(url):
    write_log(f"AhwakTV fetching details: {url}")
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
        "quality": "HD",
        "options": [],
        "type": "movie",
    }

    resp = _request_get(url)
    if not resp:
        return details

    try:
        html = resp.text
        soup = BeautifulSoup(html, "html.parser")

        # If it's a series overview page (view-serie.php)
        if "view-serie.php" in url:
            details["type"] = "series"
            h1 = soup.find("h1") or soup.find("h2")
            raw_title = h1.get_text(strip=True) if h1 else soup.title.get_text(strip=True).split("-")[0].strip()
            details["original_title"] = raw_title
            details["title"] = clean_title(raw_title)

            # Poster
            meta_img = soup.find("meta", property="og:image")
            poster = meta_img["content"] if meta_img and meta_img.get("content") else ""
            if not poster:
                p_img = soup.select_one(".pm-series-thumb img, .thumbnail img")
                if p_img:
                    poster = p_img.get("data-echo") or p_img.get("src") or ""
            details["poster"] = _normalize_url(poster)
            details["backdrop"] = details["poster"]

            # Plot
            desc = soup.find(id="pm-description") or soup.find(class_="pm-series-description")
            if desc:
                details["plot"] = desc.get_text(" ", strip=True)

            return details

        # For normal video / episode / movie (watch.php?vid=...)
        h1 = soup.find("h1")
        raw_title = h1.get_text(strip=True) if h1 else ""
        if not raw_title and soup.title:
            raw_title = soup.title.get_text(strip=True).split("-")[0].strip()

        details["original_title"] = raw_title
        details["title"] = clean_title(raw_title)

        # Poster & Backdrop
        poster = ""
        meta_img = soup.find("meta", property="og:image")
        if meta_img and meta_img.get("content"):
            poster = meta_img["content"]
        if not poster:
            p_img = soup.select_one(".video-bibplayer-poster, .pm-video-thumb img")
            if p_img and p_img.get("style"):
                m_bg = re.search(r'url\s*\(\s*[\'"]?([^\'"\)]+)[\'"]?\s*\)', p_img["style"])
                if m_bg:
                    poster = m_bg.group(1)
            elif p_img:
                poster = p_img.get("data-echo") or p_img.get("src") or ""
        details["poster"] = _normalize_url(poster)
        details["backdrop"] = details["poster"]

        # Plot
        desc = soup.find(id="pm-description") or soup.find(class_="pm-video-description")
        if desc:
            details["plot"] = desc.get_text(" ", strip=True)
        else:
            meta_desc = soup.find("meta", property="og:description")
            if meta_desc and meta_desc.get("content"):
                details["plot"] = meta_desc["content"].strip()

        # Year
        m_year = re.search(r"(?:19|20)\d{2}", raw_title + " " + details["plot"])
        if m_year:
            details["year"] = m_year.group(0)

        # Rating
        rate_el = soup.find(class_="vid-rating")
        if rate_el:
            details["rating"] = rate_el.get_text(strip=True)

        # Quality
        q_m = re.search(r"(1080p|720p|480p|4K|2160p|BluRay|WEB-DL|WEBRip|HDCAM|HDTC|CAM|Full-HD|FHD|HD)", raw_title + " " + html, re.I)
        if q_m:
            details["quality"] = q_m.group(1).upper()

        # Detect series
        if "مسلسل" in raw_title or soup.find("a", href=lambda h: h and "view-serie.php" in h):
            details["type"] = "series"

        # Servers: extract vid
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
            see_url = f"{BASE_URL}/see.php?vid={vid}"
            resp_see = _request_get(see_url, referer=url)
            if resp_see:
                soup_see = BeautifulSoup(resp_see.text, "html.parser")
                server_lis = soup_see.select(".WatchList li[data-embed-url]")

                for li in server_lis:
                    embed_url = _normalize_url(li.get("data-embed-url", ""))
                    if not embed_url or not embed_url.startswith("http") or embed_url in seen_urls:
                        continue
                    seen_urls.add(embed_url)

                    s_name = li.get_text(" ", strip=True) or "Server"
                    host_name = _extract_host_name(embed_url)
                    display_title = f"[مشاهدة] - {host_name}"
                    if s_name and s_name.lower() != host_name.lower():
                        display_title = f"[مشاهدة] - {host_name} ({s_name})"

                    options.append({
                        "title": display_title,
                        "action": "watch",
                        "watch_url": embed_url,
                        "server": host_name,
                        "host": host_name,
                        "server_name": s_name,
                        "quality": details.get("quality") or "HD",
                        "size": details.get("quality") or "HD",
                    })

                # Fallback if no WatchList li, check iframes
                if not options:
                    for ifr in soup_see.select(".brooks_player iframe, .embedded-video iframe, iframe"):
                        src = ifr.get("src")
                        if src:
                            ifr_url = _normalize_url(src)
                            if ifr_url and ifr_url.startswith("http") and ifr_url not in seen_urls:
                                seen_urls.add(ifr_url)
                                h_name = _extract_host_name(ifr_url)
                                options.append({
                                    "title": f"[مشاهدة] - {h_name}",
                                    "action": "watch",
                                    "watch_url": ifr_url,
                                    "server": h_name,
                                    "host": h_name,
                                    "server_name": h_name,
                                    "quality": details.get("quality") or "HD",
                                    "size": details.get("quality") or "HD",
                                })

        details["options"] = options

    except Exception as e:
        write_log(f"AhwakTV get_movie_details error: {e}")

    write_log(f"AhwakTV loaded {len(details['options'])} options for: {details['title']}")
    return details


def get_video_stream_url(watch_url):
    write_log(f"AhwakTV resolving video stream: {watch_url}")
    parser = LiteUrlParser(session=session)
    return parser.resolve(watch_url)


def get_direct_file_url(download_url):
    write_log(f"AhwakTV resolving direct file: {download_url}")
    parser = LiteUrlParser(session=session)
    return parser.resolve(download_url)


def search(query):
    write_log(f"AhwakTV searching: {query}")
    encoded_q = urllib.parse.quote(query)
    search_url = f"{BASE_URL}/search.php?keywords={encoded_q}"
    return get_items_list(search_url)

