import json
import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://aflamfree.one"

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


def _normalize_url(url):
    if not url:
        return ""
    u = str(url).strip()
    if u.startswith("//"):
        return "https:" + u
    if not u.startswith("http://") and not u.startswith("https://"):
        return urllib.parse.urljoin(f"{BASE_URL}/", u)
    return u


def _request_get(url, referer=None, timeout=12):
    norm_url = _normalize_url(url)
    try:
        resp = session.get(norm_url, headers=get_headers(referer=referer), timeout=timeout)
        if resp.status_code == 200:
            return resp
        write_log(f"AflamFree _request_get status {resp.status_code} for {norm_url}")
    except Exception as e:
        write_log(f"AflamFree _request_get error on {norm_url}: {e}")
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
        r"\s+AflamFree(?:\s+|$)",
        r"\s+افلام\s*فري(?:\s+|$)",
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


FALLBACK_CATEGORIES = [
    {
        "title": "الرئيسية (Home)",
        "url": f"{BASE_URL}/",
        "type": "movie",
        "logo": "cat_mix_logo.png",
    },
    {
        "title": "المضاف حديثاً (Recently Added)",
        "url": f"{BASE_URL}/last",
        "type": "movie",
        "logo": "cat_mix_logo.png",
    },
    {
        "title": "أفلام أجنبية (Foreign Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%ac%d9%86%d8%a8%d9%8a%d8%a9",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام الأكشن (Action)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%ac%d9%86%d8%a8%d9%8a%d8%a9/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d9%84%d8%a3%d9%83%d8%b4%d9%86",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام الرعب (Horror)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%ac%d9%86%d8%a8%d9%8a%d8%a9/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d9%84%d8%b1%d8%b9%d8%a8",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام الرومانسية (Romance)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%ac%d9%86%d8%a8%d9%8a%d8%a9/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d9%84%d8%b1%d9%88%d9%85%d8%a7%d9%86%d8%b3%d9%8a%d8%a9",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام الكوميديا (Comedy)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%ac%d9%86%d8%a8%d9%8a%d8%a9/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d9%84%d9%83%d9%88%d9%85%d9%8a%d8%af%d9%8a%d8%a7",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام الجريمة (Crime)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%ac%d9%86%d8%a8%d9%8a%d8%a9/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d9%84%d8%ac%d8%b1%d9%8a%d9%85%d8%a9",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام الإثارة (Thriller)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%ac%d9%86%d8%a8%d9%8a%d8%a9/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d9%84%d8%a5%d8%ab%d8%a7%d8%b1%d8%a9",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام المغامرات (Adventure)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%ac%d9%86%d8%a8%d9%8a%d8%a9/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d9%84%d9%85%d8%ba%d8%a7%d9%85%d8%b1%d8%a7%d8%aa",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام الدراما (Drama)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%ac%d9%86%d8%a8%d9%8a%d8%a9/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d9%84%d8%af%d8%b1%d8%a7%d9%85%d8%a7",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام هندية (Indian Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d9%87%d9%86%d8%af%d9%8a%d9%87",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام آسيوية (Asian Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%b3%d9%8a%d9%88%d9%8a%d8%a9",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام تركية (Turkish Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%aa%d8%b1%d9%83%d9%8a%d8%a9",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "كارتون وأنيميشن (Animation)",
        "url": f"{BASE_URL}/category/%d9%83%d8%a7%d8%b1%d8%aa%d9%88%d9%86-%d9%88%d8%a7%d9%86%d9%85%d9%8a",
        "type": "movie",
        "logo": "cat_anime_logo.png",
    },
    {
        "title": "مسلسلات (Series)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات تركية (Turkish Series)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%aa%d8%b1%d9%83%d9%8a%d8%a9-%d9%85%d8%aa%d8%b1%d8%ac%d9%85%d8%a9",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "أفلام للكبار فقط (R-Rated)",
        "url": f"{BASE_URL}/tag/r-rated-movies",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
]


def get_categories():
    """Extract categories dynamically from <div class="headerMenu"> with fallback."""
    write_log("AflamFree get_categories called")
    resp = _request_get(BASE_URL)
    if not resp:
        return FALLBACK_CATEGORIES

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        menu = soup.find("div", class_="headerMenu")
        if not menu:
            menu = soup.select_one(".headerMenu")

        if menu:
            live_cats = [
                {
                    "title": "الرئيسية (Home)",
                    "url": f"{BASE_URL}/",
                    "type": "movie",
                    "logo": "cat_mix_logo.png",
                }
            ]
            seen_urls = {f"{BASE_URL}/"}

            for li in menu.find_all("li", class_="menu-item"):
                a = li.find("a", href=True)
                if not a:
                    continue
                href = a["href"]
                raw_txt = a.get_text(" ", strip=True)

                if any(skip in href.lower() for skip in ["t.me", "telegram", "facebook", "twitter", "instagram"]):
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

            # Also check if footer has series/turkish categories not in headerMenu
            for extra in FALLBACK_CATEGORIES:
                if extra["url"] not in seen_urls:
                    live_cats.append(extra)
                    seen_urls.add(extra["url"])

            if len(live_cats) > 3:
                return live_cats

    except Exception as e:
        write_log(f"AflamFree get_categories error: {e}")

    return FALLBACK_CATEGORIES


def get_items_list(url):
    write_log(f"AflamFree fetching items: {url}")
    items = []
    resp = _request_get(url)
    if not resp:
        return items

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        boxes = soup.select(".Small--Box")
        seen_urls = set()

        for box in boxes:
            a_tag = box.find("a", href=True)
            if not a_tag:
                continue

            item_url = _normalize_url(a_tag["href"])
            if not item_url or item_url in seen_urls or item_url == f"{BASE_URL}/":
                continue
            seen_urls.add(item_url)

            # Title
            h3 = box.find("h3", class_="title") or box.find("h3") or box.find("h2")
            raw_title = h3.get_text(" ", strip=True) if h3 else a_tag.get("title") or a_tag.get_text(strip=True)
            if not raw_title:
                continue

            # Poster
            img = box.find("img")
            poster = ""
            if img:
                poster = (
                    img.get("data-src")
                    or img.get("data-echo")
                    or img.get("data-original")
                    or img.get("src")
                    or ""
                )
                if "load.jpg" in poster or "load.png" in poster:
                    poster = img.get("data-src") or img.get("data-echo") or ""
            poster = _normalize_url(poster)

            # Year
            year = ""
            m_year = re.search(r"(?:19|20)\d{2}", raw_title)
            if m_year:
                year = m_year.group(0)

            # Quality and Rating
            quality = "HD"
            rating = "N/A"
            li_list = box.select(".liList li")
            for li in li_list:
                txt = li.get_text(strip=True)
                if li.find(class_=lambda c: c and "star" in c.lower()):
                    rating = re.sub(r"[^\d\.]", "", txt) or "N/A"
                elif any(q in txt.lower() for q in ["1080p", "720p", "480p", "4k", "cam", "hd", "bluray", "web"]):
                    quality = txt

            is_series = "مسلسل" in raw_title or "/series/" in item_url

            items.append({
                "title": clean_title(raw_title),
                "original_title": raw_title,
                "url": item_url,
                "poster": poster,
                "backdrop": poster,
                "year": year,
                "quality": quality,
                "rating": rating,
                "type": "series" if is_series else "movie",
            })

        # Pagination
        pag = soup.find(class_="pagination") or soup.find("ul", class_="page-numbers")
        if pag:
            next_link = None
            next_a = pag.find("a", class_=lambda c: c and "next" in c.lower())
            if next_a and next_a.get("href"):
                next_link = next_a["href"]

            if not next_link:
                # Find current page and look for page + 1
                curr_span = pag.find(class_=lambda c: c and "current" in c.lower())
                curr_page = 1
                if curr_span:
                    m_cp = re.search(r"(\d+)", curr_span.get_text())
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
        write_log(f"AflamFree get_items_list error: {e}")

    write_log(f"AflamFree loaded {len(items)} items from {url}")
    return items


def get_series_episodes(series_url):
    """Extract episodes from series/episode page."""
    write_log(f"AflamFree fetching episodes: {series_url}")
    episodes = []
    resp = _request_get(series_url)
    if not resp:
        return episodes

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        cont = soup.find(class_="allepcont")
        if not cont:
            return episodes

        # Real episodes have epnum or ep-info
        ep_links = [
            a for a in cont.find_all("a", href=True)
            if a.find(class_="epnum") or a.find(class_="ep-info")
        ]

        seen_urls = set()
        for a in ep_links:
            ep_url = _normalize_url(a["href"])
            if not ep_url or ep_url in seen_urls:
                continue
            seen_urls.add(ep_url)

            ep_num = ""
            epnum_el = a.find(class_="epnum")
            if epnum_el:
                m_num = re.search(r"(\d+)", epnum_el.get_text())
                if m_num:
                    ep_num = m_num.group(1)

            h2 = a.find("h2") or a.find("h3")
            raw_title = h2.get_text(" ", strip=True) if h2 else a.get("title") or a.get_text(strip=True)
            if not ep_num:
                m_tnum = re.search(r"الحلقة\s*(\d+)", raw_title)
                if m_tnum:
                    ep_num = m_tnum.group(1)

            display_title = f"الحلقة {ep_num}" if ep_num else clean_title(raw_title)

            img = a.find("img")
            poster = ""
            if img:
                poster = img.get("data-src") or img.get("src") or ""
            poster = _normalize_url(poster)

            episodes.append({
                "title": display_title,
                "url": ep_url,
                "poster": poster,
                "episode": int(ep_num) if ep_num.isdigit() else 1,
                "type": "episode",
            })

        # Sort episodes ascending (1, 2, 3...)
        episodes.sort(key=lambda x: x.get("episode", 0))

    except Exception as e:
        write_log(f"AflamFree get_series_episodes error: {e}")

    write_log(f"AflamFree loaded {len(episodes)} episodes for {series_url}")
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
            "Doodstream": "DoodStream",
            "Bysesukior": "Byse",
            "Bysetayico": "Byse",
            "Byseraguci": "Byse",
            "Mixdrop": "MixDrop",
            "Cdnplus": "CDNPlus",
            "Mp4plus": "MP4Plus",
            "Anafast": "AnaFast",
            "Vidspeed": "VidSpeed",
            "Vidoba": "Vidoba",
            "Usersdrive": "UsersDrive",
            "Frdl": "FRDL",
            "Liiivideo": "Liiivideo",
            "Vidmoly": "Vidmoly",
        }
        return mapping.get(name, name)
    except Exception:
        return "Server"


def get_movie_details(url):
    write_log(f"AflamFree fetching details: {url}")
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

        # Title
        raw_title = ""
        h1 = soup.find("h1")
        if h1:
            raw_title = h1.get_text(strip=True)
        if not raw_title and soup.title:
            raw_title = soup.title.get_text(strip=True).split("|")[0].strip()

        details["original_title"] = raw_title
        details["title"] = clean_title(raw_title)

        # Poster & Backdrop
        poster = ""
        meta_img = soup.find("meta", property="og:image")
        if meta_img and meta_img.get("content"):
            poster = meta_img["content"]
        if not poster:
            p_img = soup.select_one(".Poster img, .InnerPoster img")
            if p_img:
                poster = p_img.get("data-src") or p_img.get("src") or ""
        details["poster"] = _normalize_url(poster)

        # Backdrop
        cover = soup.select_one(".singleCover .BG, .homepage__bg")
        backdrop = ""
        if cover and cover.get("style"):
            m_bg = re.search(r'url\s*\(\s*[\'"]?([^\'"\)]+)[\'"]?\s*\)', cover["style"])
            if m_bg:
                backdrop = m_bg.group(1)
        details["backdrop"] = _normalize_url(backdrop) or details["poster"]

        # Plot
        story = soup.select_one(".StoryArea p, .StoryArea")
        if story:
            details["plot"] = story.get_text(" ", strip=True)
        else:
            meta_desc = soup.find("meta", property="og:description") or soup.find("meta", attrs={"name": "description"})
            if meta_desc and meta_desc.get("content"):
                details["plot"] = meta_desc["content"].strip()

        # Year
        m_year = re.search(r"(?:19|20)\d{2}", raw_title + " " + details["plot"])
        if m_year:
            details["year"] = m_year.group(0)

        # Quality
        q_m = re.search(r"(1080p|720p|480p|4K|2160p|BluRay|WEB-DL|WEBRip|HDCAM|HDTC|CAM|HD|FHD)", raw_title + " " + html, re.I)
        if q_m:
            details["quality"] = q_m.group(1).upper()

        # Type: check if series
        if "مسلسل" in raw_title or "/series/" in url or soup.find(class_="allepcont"):
            details["type"] = "series"

        options = []
        seen_urls = set()

        # 1. WATCH SERVERS (/watch)
        clean_base = url.split("?")[0].rstrip("/")
        watch_page_url = clean_base + "/watch"
        resp_w = _request_get(watch_page_url, referer=url)
        if resp_w:
            soup_w = BeautifulSoup(resp_w.text, "html.parser")
            watch_items = soup_w.select("#watch li[data-watch], .ServersList li[data-watch]")

            # Fallback if no li[data-watch], check iframes
            if not watch_items:
                for ifr in soup_w.select(".WatchIframe iframe, noscript iframe"):
                    src = ifr.get("src")
                    if src:
                        watch_items.append({"data-watch": src, "label": "سيرفر 1"})

            for li in watch_items:
                if isinstance(li, dict):
                    raw_wurl = li.get("data-watch", "")
                    s_label = li.get("label", "سيرفر")
                else:
                    raw_wurl = li.get("data-watch", "")
                    # Clean label text
                    li_copy = BeautifulSoup(str(li), "html.parser")
                    for tag in li_copy.find_all(["span", "noscript", "i", "svg"]):
                        tag.decompose()
                    s_label = li_copy.get_text(" ", strip=True) or "سيرفر"

                w_url = _normalize_url(raw_wurl)
                if not w_url or not w_url.startswith("http"):
                    continue

                # If watch_url is multi-server albaplayer (shadwo.pro / anaplayer.online)
                if "albaplayer" in w_url or any(d in w_url for d in ["shadwo.pro", "anaplayer.online"]):
                    # Unpack multi-server albaplayer mirrors
                    try:
                        r_alba = session.get(w_url, headers=get_headers(referer=watch_page_url), timeout=8)
                        if r_alba.status_code == 200:
                            soup_alba = BeautifulSoup(r_alba.text, "html.parser")
                            serv_links = soup_alba.find_all("a", href=True)
                            for s_a in serv_links:
                                s_href = s_a["href"]
                                if "serv=" in s_href:
                                    s_name = s_a.get_text(strip=True) or "Server"
                                    full_s_url = _normalize_url(s_href)
                                    if full_s_url in seen_urls:
                                        continue
                                    seen_urls.add(full_s_url)
                                    s_host = s_name.capitalize()
                                    options.append({
                                        "title": f"[مشاهدة] - {s_host}",
                                        "action": "watch",
                                        "watch_url": full_s_url,
                                        "server": s_host,
                                        "host": s_host,
                                        "server_name": s_name,
                                        "quality": details.get("quality") or "HD",
                                        "size": details.get("quality") or "HD",
                                    })
                            # If individual mirrors added, continue to next watch item
                            if options:
                                continue
                    except Exception as e_alba:
                        write_log(f"AflamFree error unpacking albaplayer: {e_alba}")

                if w_url in seen_urls:
                    continue
                seen_urls.add(w_url)

                host_name = _extract_host_name(w_url)
                display_title = f"[مشاهدة] - {host_name}"
                if s_label and s_label.lower() != host_name.lower():
                    display_title = f"[مشاهدة] - {host_name} ({s_label})"

                options.append({
                    "title": display_title,
                    "action": "watch",
                    "watch_url": w_url,
                    "server": host_name,
                    "host": host_name,
                    "server_name": s_label,
                    "quality": details.get("quality") or "HD",
                    "size": details.get("quality") or "HD",
                })

        # 2. DOWNLOAD SERVERS (/download)
        dl_page_url = clean_base + "/download"
        resp_dl = _request_get(dl_page_url, referer=url)
        if resp_dl:
            soup_dl = BeautifulSoup(resp_dl.text, "html.parser")
            dl_items = soup_dl.select(".ServersList.Download ul li a[href], .Download ul li a[href]")

            for a in dl_items:
                raw_dlurl = a.get("href", "")
                dl_url = _normalize_url(raw_dlurl)
                if not dl_url or not dl_url.startswith("http") or dl_url in seen_urls:
                    continue
                seen_urls.add(dl_url)

                # Clean label text
                a_copy = BeautifulSoup(str(a), "html.parser")
                for tag in a_copy.find_all(["span", "noscript", "i", "svg"]):
                    tag.decompose()
                s_label = a_copy.get_text(" ", strip=True) or "تحميل"

                host_name = _extract_host_name(dl_url)
                display_title = f"[تحميل] - {host_name}"
                if s_label and s_label.lower() != host_name.lower() and s_label != "تحميل":
                    display_title = f"[تحميل] - {host_name} ({s_label})"

                options.append({
                    "title": display_title,
                    "action": "download",
                    "download_url": dl_url,
                    "server": host_name,
                    "host": host_name,
                    "server_name": s_label,
                    "quality": details.get("quality") or "HD",
                    "size": details.get("quality") or "HD",
                })

        details["options"] = options

    except Exception as e:
        write_log(f"AflamFree get_movie_details error: {e}")

    write_log(f"AflamFree loaded {len(details['options'])} options for: {details['title']}")
    return details


def get_video_stream_url(watch_url):
    write_log(f"AflamFree resolving video stream: {watch_url}")
    parser = LiteUrlParser(session=session)
    return parser.resolve(watch_url)


def get_direct_file_url(download_url):
    write_log(f"AflamFree resolving direct file: {download_url}")
    parser = LiteUrlParser(session=session)
    return parser.resolve(download_url)


def search(query):
    write_log(f"AflamFree searching: {query}")
    encoded_q = urllib.parse.quote(query)
    search_url = f"{BASE_URL}/?s={encoded_q}"
    return get_items_list(search_url)

