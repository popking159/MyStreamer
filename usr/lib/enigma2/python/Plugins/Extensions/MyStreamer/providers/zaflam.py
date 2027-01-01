import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://zaflam.com"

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


def _absolute_url(url):
    if not url:
        return ""
    if url.startswith("//"):
        return "https:" + url
    if url.startswith("/"):
        return urllib.parse.urljoin(f"{BASE_URL}/", url)
    return url


def clean_title(title):
    if not title:
        return ""
    t = str(title).strip()
    t = re.sub(
        r"[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]", " ", t)

    prefix_pat = r"^(?:(?:مشاهدة\s+(?:و\s*تحميل\s+)?)?|(?:تحميل\s+)?)?(?:فيلم|فلم|مسلسل|انمي|أنمي|برنامج|كرتون|سلسلة|عرض)?\s*"
    changed = True
    while changed:
        before = t
        t = re.sub(prefix_pat, "", t, flags=re.I).strip()
        t = re.sub(r"^(?:مشاهدة\s+(?:و\s*تحميل\s+)?|تحميل\s+)",
                   "", t, flags=re.I).strip()
        t = re.sub(r"^فيلم\s+", "", t, flags=re.I).strip()
        t = re.sub(r"^مسلسل\s+", "", t, flags=re.I).strip()
        changed = (t != before)

    patterns = [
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
        "url": f"{BASE_URL}/",
        "type": "mixed",
        "logo": "cat_mix_logo.png",
    },
    {
        "title": "المضاف حديثاً (Recently Added)",
        "url": f"{BASE_URL}/recent",
        "type": "mixed",
        "logo": "cat_mix_logo.png",
    },
    {
        "title": "المسلسلات (Series)",
        "url": f"{BASE_URL}/series",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "الأنمي (Anime)",
        "url": f"{BASE_URL}/anime",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "الأفلام (Movies)",
        "url": f"{BASE_URL}/movies",
        "type": "movie",
        "logo": "cat_movie_logo.png",
    },
]


def get_categories():
    return CATEGORIES


def _get_host_label(url):
    try:
        netloc = urllib.parse.urlparse(url).netloc.lower().replace("www.", "")
        parts = netloc.split(".")
        if len(parts) >= 2:
            root = parts[-2]
            return root.capitalize()
        return netloc.capitalize()
    except Exception:
        return "سيرفر"


def get_items_list(url):
    write_log(f"Zaflam fetching items: {url}")
    items = []

    # Direct search API handling if url has /search/api or query
    if "/search/api" in url:
        try:
            res = session.get(url, headers=get_headers(), timeout=12)
            if res.status_code == 200:
                data = res.json()
                for item in data.get("results", []):
                    title = item.get("title") or item.get(
                        "original_title") or ""
                    year = str(item.get("year", ""))
                    if year and year not in title:
                        title = f"{title} {year}".strip()
                    cleaned = clean_title(title)
                    slug = item.get("slug", "")
                    item_url = f"{BASE_URL}/titles/{slug}"
                    poster = item.get("poster", "")
                    rating = str(item.get("rating", "N/A"))
                    is_series = (item.get("type") ==
                                 "series" or item.get("is_anime", False))
                    items.append({
                        "title": cleaned,
                        "original_title": title,
                        "url": item_url,
                        "poster": poster,
                        "rating": rating,
                        "quality": "HD",
                        "type": "series" if is_series else "movie",
                    })
            return items
        except Exception as e:
            write_log(f"Zaflam search API error: {e}")
            return items

    try:
        response = session.get(url, headers=get_headers(), timeout=12)
        if response.status_code != 200:
            write_log(f"Zaflam fetch failed: HTTP {response.status_code}")
            return items

        soup = BeautifulSoup(response.text, "html.parser")

        seen_urls = set()
        cards = soup.find_all("a", href=lambda h: h and (
            "/titles/" in h or "/watch/" in h))

        for c in cards:
            href = c["href"].strip()
            if not href or href in seen_urls:
                continue

            # Skip header/footer or download-app links
            if any(k in href for k in ["download-app", "telegram", "t.me", "google", "auth"]):
                continue

            seen_urls.add(href)

            # Year from h1 or .text-red-500 badge
            year = ""
            h1_el = c.find("h1") or c.find(
                class_=lambda cls: cls and "text-red-500" in cls)
            if h1_el:
                m_y = re.search(
                    r"\b(?:19|20)\d{2}\b", h1_el.get_text(strip=True))
                if m_y:
                    year = m_y.group(0)

            # Title is primarily in h3 or h2 (not h1 which holds the year tag in cards)
            raw_title = ""
            h3 = c.find("h3") or c.find("h2")
            if h3:
                raw_title = h3.get_text(strip=True)
            if not raw_title:
                raw_title = c.get_text(" ", strip=True)

            sub_p = c.find("p")
            if sub_p and sub_p.get_text(strip=True) and sub_p.get_text(strip=True) not in raw_title:
                raw_title = f"{raw_title} {sub_p.get_text(strip=True)}".strip()

            if year and year not in raw_title:
                raw_title = f"{raw_title} {year}".strip()

            cleaned = clean_title(raw_title)

            # Poster
            poster = ""
            img = c.find("img")
            if img:
                srcset = img.get("data-srcset") or img.get("srcset") or ""
                if "w342" in srcset:
                    m_src = re.search(
                        r"(https?://[^\s,]+/w342/[^\s,]+)", srcset)
                    if m_src:
                        poster = m_src.group(1)
                if not poster:
                    poster = img.get("data-src") or img.get("src") or ""

            poster = _absolute_url(poster)

            # Rating & Quality
            rating = "N/A"
            quality = "HD"

            star_el = c.find(class_=lambda cls: cls and "fa-star" in cls)
            if star_el and star_el.parent:
                m_r = re.search(r"(\d+(?:\.\d+)?)",
                                star_el.parent.get_text(strip=True))
                if m_r:
                    rating = m_r.group(1)

            badge_el = c.find(class_=lambda cls: cls and "bg-red-600" in cls)
            if badge_el:
                quality = badge_el.get_text(strip=True)

            is_series = bool(
                "/series" in url or
                "/anime" in url or
                "/watch/" in href or
                "موسم" in quality or
                "حلقة" in quality or
                "مسلسل" in raw_title
            )

            items.append({
                "title": cleaned,
                "original_title": raw_title,
                "url": _absolute_url(href),
                "poster": poster,
                "rating": rating,
                "quality": quality,
                "type": "series" if is_series else "movie",
            })

        # Pagination
        # Look for next link (rel="next" or arrow or ?page=X)
        next_link = soup.find("a", rel="next")
        if not next_link:
            next_link = soup.find("a", attrs={"aria-label": "التالي"})
        if not next_link:
            # Fallback check for next page query param
            cur_page = 1
            m_p = re.search(r"[?&]page=(\d+)", url)
            if m_p:
                cur_page = int(m_p.group(1))
            next_page_str = f"page={cur_page + 1}"
            next_a = soup.find("a", href=lambda h: h and next_page_str in h)
            if next_a:
                next_link = next_a

        if next_link and next_link.get("href"):
            next_page_url = _absolute_url(next_link["href"])
            items.append({
                "title": "الصفحة التالية >> (Next Page)",
                "url": next_page_url,
                "type": "next_page",
                "poster": "",
            })

    except Exception as e:
        write_log(f"Zaflam get_items_list error: {e}")

    write_log(f"Zaflam loaded {len(items)} items from {url}")
    return items


def get_series_episodes(series_url):
    write_log(f"Zaflam fetching series episodes: {series_url}")
    episodes = []
    try:
        response = session.get(series_url, headers=get_headers(), timeout=12)
        if response.status_code != 200:
            return episodes

        soup = BeautifulSoup(response.text, "html.parser")

        # Series Title
        series_title = ""
        h1 = soup.find("h1")
        if h1:
            series_title = h1.get_text(strip=True)
        if not series_title and soup.title:
            series_title = soup.title.get_text(
                strip=True).split("-")[0].strip()
        series_title = clean_title(series_title)

        # Poster
        poster = ""
        poster_img = soup.find("img", class_=lambda c: c and "is-poster" in c)
        if poster_img:
            poster = poster_img.get("src") or poster_img.get("data-src") or ""
        if not poster:
            img = soup.find("img")
            if img:
                poster = img.get("src") or img.get("data-src") or ""
        poster = _absolute_url(poster)

        # 1. If this is a title page (/titles/), check for season links (a.zs-season)
        ep_page_url = series_url
        if "/titles/" in series_url:
            season_link = soup.find("a", class_="zs-season")
            if season_link and season_link.get("href"):
                ep_page_url = _absolute_url(season_link["href"])
                r_ep = session.get(ep_page_url, headers=get_headers(
                    referer=series_url), timeout=12)
                if r_ep.status_code == 200:
                    soup = BeautifulSoup(r_ep.text, "html.parser")

        # 2. Extract episodes from .zw-ep on the watch page
        ep_elements = soup.find_all(
            class_=lambda c: c and "zw-ep" in c and "zw-ep__" not in c)
        seen_urls = set()
        raw_episodes = []

        for el in ep_elements:
            href = ""
            if el.name == "a" and el.get("href"):
                href = _absolute_url(el["href"])
            elif "active" in el.get("class", []):
                href = ep_page_url

            if not href or href in seen_urls:
                continue
            seen_urls.add(href)

            # Ep number
            num = 0
            no_el = el.find(class_="zw-ep__no")
            if no_el:
                m_num = re.search(r"(\d+)", no_el.get_text(strip=True))
                if m_num:
                    num = int(m_num.group(1))
            if not num:
                m_url = re.search(r"/episode/(\d+)", href)
                if m_url:
                    num = int(m_url.group(1))

            # Ep Title
            ep_title = ""
            t_el = el.find(class_="zw-ep__title")
            if t_el:
                ep_title = t_el.get_text(strip=True)

            # Ep Poster
            ep_thumb = poster
            im = el.find("img")
            if im:
                ep_thumb = _absolute_url(
                    im.get("src") or im.get("data-src") or poster)

            raw_episodes.append({
                "title": f"Episode {num}: {ep_title}" if ep_title else f"Episode {num}",
                "original_title": ep_title or f"الحلقة {num}",
                "url": href,
                "poster": ep_thumb,
                "series_title": series_title,
                "series_poster": poster,
                "ep_num": num,
                "type": "episode",
            })

        raw_episodes.sort(
            key=lambda x: x["ep_num"] if x["ep_num"] > 0 else 9999)
        episodes = raw_episodes

    except Exception as e:
        write_log(f"Zaflam get_series_episodes error: {e}")

    write_log(f"Zaflam loaded {len(episodes)} episodes for {series_url}")
    return episodes


def get_movie_details(url):
    write_log(f"Zaflam fetching details: {url}")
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
    try:
        response = session.get(url, headers=get_headers(), timeout=12)
        if response.status_code != 200:
            return details

        soup = BeautifulSoup(response.text, "html.parser")

        # Title
        raw_title = ""
        h1 = soup.find("h1")
        if h1:
            raw_title = h1.get_text(strip=True)
        if not raw_title and soup.title:
            raw_title = soup.title.get_text(strip=True).split("-")[0].strip()

        # Year
        m_y = re.search(r"\b(?:19|20)\d{2}\b", response.text[:2000])
        if m_y:
            details["year"] = m_y.group(0)

        if details["year"] and details["year"] not in raw_title:
            raw_title = f"{raw_title} {details['year']}".strip()

        details["original_title"] = raw_title
        details["title"] = clean_title(raw_title)

        # Poster & Backdrop
        poster_img = soup.find("img", class_=lambda c: c and "is-poster" in c)
        if poster_img:
            details["poster"] = _absolute_url(poster_img.get(
                "src") or poster_img.get("data-src") or "")

        backdrop_img = soup.find(
            "img", class_=lambda c: c and "is-backdrop" in c)
        if backdrop_img:
            details["backdrop"] = _absolute_url(backdrop_img.get(
                "src") or backdrop_img.get("data-src") or "")

        if not details["poster"]:
            img = soup.find("img")
            if img:
                details["poster"] = _absolute_url(
                    img.get("src") or img.get("data-src") or "")
        if not details["backdrop"]:
            details["backdrop"] = details["poster"]

        # Plot
        desc_el = soup.find(class_="zs-desc")
        if desc_el:
            details["plot"] = desc_el.get_text(" ", strip=True)

        # Meta & Genres
        meta_el = soup.find(class_="zs-meta")
        if meta_el:
            txt = meta_el.get_text(" ", strip=True)
            details["genre"] = re.sub(r"^\d+(?:\.\d+)?\s*", "", txt).strip()

        # Rating
        star = soup.find(class_=lambda c: c and "fa-star" in c)
        if star and star.parent:
            m_r = re.search(r"(\d+(?:\.\d+)?)",
                            star.parent.get_text(strip=True))
            if m_r:
                details["rating"] = m_r.group(1)

        # Type
        if "/series" in url or "/anime" in url or "/watch/" in url or "الموسم" in raw_title or "حلقة" in raw_title:
            details["type"] = "series"

        # Servers: Watch & Download
        options = []
        seen_keys = set()

        # 1. Watch server buttons with data-url
        server_btns = soup.find_all(lambda tag: tag.name in [
                                    "button", "a"] and tag.get("data-url"))
        for b in server_btns:
            raw_url = _absolute_url(b["data-url"].strip())
            if not raw_url or not raw_url.startswith("http"):
                continue

            s_name = b.get_text(strip=True) or "سيرفر"
            host_label = _get_host_label(raw_url)

            key = f"watch_{raw_url}"
            if key not in seen_keys:
                seen_keys.add(key)
                options.append({
                    "title": f"[مشاهدة] - {host_label} ({s_name})",
                    "action": "watch",
                    "watch_url": raw_url,
                    "server": host_label,
                    "host": host_label,
                    "server_name": s_name,
                    "quality": s_name,
                    "size": details.get("quality") or "HD",
                })

        # 2. Movie Player Iframe
        ifr = soup.find("iframe", id=lambda i: i in [
                        "moviePlayer", "playerFrame"]) or soup.find("iframe", src=True)
        if ifr and ifr.get("src"):
            ifr_src = _absolute_url(ifr["src"].strip())
            if ifr_src.startswith("http"):
                host_label = _get_host_label(ifr_src)
                key = f"watch_{ifr_src}"
                if key not in seen_keys:
                    seen_keys.add(key)
                    options.append({
                        "title": f"[مشاهدة] - {host_label} (مشغل مدمج)",
                        "action": "watch",
                        "watch_url": ifr_src,
                        "server": host_label,
                        "host": host_label,
                        "server_name": "مشغل مدمج",
                        "quality": "مشغل مدمج",
                        "size": details.get("quality") or "HD",
                    })

        # 3. Download links (a.dl-btn or a[href*="dl=1"])
        dl_links = soup.find_all("a", class_=lambda c: c and "dl-btn" in c)
        if not dl_links:
            dl_links = soup.find_all("a", href=lambda h: h and (
                "dl=1" in h or "/download" in h))

        for a in dl_links:
            href = _absolute_url(a.get("href", "").strip())
            if not href or not href.startswith("http") or href == url:
                continue

            s_name = a.get_text(strip=True) or "تحميل"
            host_label = _get_host_label(href)

            key = f"download_{href}"
            if key not in seen_keys:
                seen_keys.add(key)
                options.append({
                    "title": f"[تحميل] - {host_label} ({s_name})",
                    "action": "download",
                    "download_url": href,
                    "server": host_label,
                    "host": host_label,
                    "server_name": s_name,
                    "quality": host_label,
                    "size": details.get("quality") or "HD",
                })

        details["options"] = options

    except Exception as e:
        write_log(f"Zaflam get_movie_details error: {e}")

    write_log(
        f"Zaflam loaded {len(details['options'])} options for: {details['title']}")
    return details


def get_video_stream_url(watch_url):
    write_log(f"Zaflam resolving video stream: {watch_url}")
    parser = LiteUrlParser(session=session)
    return parser.resolve(watch_url)


def get_direct_file_url(download_url):
    write_log(f"Zaflam resolving direct file: {download_url}")
    parser = LiteUrlParser(session=session)
    return parser.resolve(download_url)


def get_search_url(query):
    if not query:
        return ""
    return f"{BASE_URL}/search/api?q={urllib.parse.quote(str(query).strip())}"


def search(query):
    url = get_search_url(query)
    return get_items_list(url) if url else []
