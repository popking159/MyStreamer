import json
import re
import urllib.parse
from bs4 import BeautifulSoup
import requests
import urllib3

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

BASE_URL = "https://qfilm.tv"
MIRROR_DOMAINS = ["qfilm.tv", "a.qfilm.tv", "b.qfilm.tv", "qfilm.cam", "a.qfilm.cam"]

session = requests.Session()
session.verify = False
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
    """Normalize relative and mirror URLs to canonical BASE_URL."""
    if not url:
        return ""
    u = str(url).strip()
    if u.startswith("//"):
        u = "https:" + u
    elif not u.startswith(("http://", "https://")):
        u = urllib.parse.urljoin(f"{BASE_URL}/", u)

    parsed = urllib.parse.urlparse(u)
    host = parsed.netloc.lower()
    if host in MIRROR_DOMAINS and host != "qfilm.tv":
        u = urllib.parse.urlunparse(parsed._replace(scheme="https", netloc="qfilm.tv"))

    return u


def _absolute_url(url):
    return _normalize_url(url)


def _request_get(url, referer=None, timeout=12):
    norm_url = _normalize_url(url)
    try:
        resp = session.get(norm_url, headers=get_headers(referer=referer), timeout=timeout)
        if resp.status_code == 200:
            return resp
        write_log(f"QFilm _request_get status {resp.status_code} for {norm_url}")
    except Exception as e:
        write_log(f"QFilm _request_get error on {norm_url}: {e}")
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
        changed = (t != before)

    patterns = [
        r"\s+كيو\s*فيلم(?:\s+|$)",
        r"\s+Qfilm(?:\s+|$)",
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
        r"\s+(?:1080p|720p|480p|2160p|4K|BluRay|WEB-DL|WEBRip|HDTC|HDCAM|CAM|HD|FHD|UHD|HDR|TS)(?:\s+|$)",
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
    {"title": "الرئيسية (Home)", "url": f"{BASE_URL}/main", "type": "movie", "logo": "cat_mix_logo.png"},
    {"title": "كل الأفلام (All Movies)", "url": f"{BASE_URL}/movies", "type": "movie", "logo": "cat_movies_logo.png"},
    {"title": "سلاسل الأفلام (Movie Series)", "url": f"{BASE_URL}/movieseries", "type": "series", "logo": "cat_series_logo.png"},
    {"title": "أفلام 2026 (Movies 2026)", "url": f"{BASE_URL}/movies?year=2026", "type": "movie", "logo": "cat_movies_logo.png"},
    {"title": "أفلام 2025 (Movies 2025)", "url": f"{BASE_URL}/movies?year=2025", "type": "movie", "logo": "cat_movies_logo.png"},
    {"title": "أفلام 2024 (Movies 2024)", "url": f"{BASE_URL}/movies?year=2024", "type": "movie", "logo": "cat_movies_logo.png"},
    {"title": "أفلام عربي (Arabic Movies)", "url": f"{BASE_URL}/movies?section=arabic-movies", "type": "movie", "logo": "cat_movies_logo.png"},
    {"title": "أفلام مصرية (Egyptian Movies)", "url": f"{BASE_URL}/movies?section=egyptian-movies", "type": "movie", "logo": "cat_movies_logo.png"},
    {"title": "أفلام أجنبي (Foreign Movies)", "url": f"{BASE_URL}/movies?section=english-movies", "type": "movie", "logo": "cat_movies_logo.png"},
    {"title": "أفلام هندي (Indian Movies)", "url": f"{BASE_URL}/movies?section=indian-movies", "type": "movie", "logo": "cat_movies_logo.png"},
    {"title": "أفلام آسيوية (Asian Movies)", "url": f"{BASE_URL}/movies?section=asian-movies", "type": "movie", "logo": "cat_movies_logo.png"},
    {"title": "أفلام تركية (Turkish Movies)", "url": f"{BASE_URL}/movies?section=turkish-movies", "type": "movie", "logo": "cat_movies_logo.png"},
    {"title": "أفلام أنيميشن (Animation Movies)", "url": f"{BASE_URL}/movies?section=anime-movies", "type": "movie", "logo": "cat_anime_logo.png"},
    {"title": "أفلام مدبلجة (Dubbed Movies)", "url": f"{BASE_URL}/movies?section=dubbed-movies", "type": "movie", "logo": "cat_movies_logo.png"},
    {"title": "أكشن (Action)", "url": f"{BASE_URL}/movies?genre=action-movies", "type": "movie", "logo": "cat_movies_logo.png"},
    {"title": "كوميدي (Comedy)", "url": f"{BASE_URL}/movies?genre=comedy-movies", "type": "movie", "logo": "cat_movies_logo.png"},
    {"title": "دراما (Drama)", "url": f"{BASE_URL}/movies?genre=drama-movies", "type": "movie", "logo": "cat_movies_logo.png"},
    {"title": "رعب (Horror)", "url": f"{BASE_URL}/movies?genre=horror-movies", "type": "movie", "logo": "cat_movies_logo.png"},
    {"title": "تشويق وإثارة (Thriller)", "url": f"{BASE_URL}/movies?genre=thriller-movies", "type": "movie", "logo": "cat_movies_logo.png"},
    {"title": "رومانسي (Romance)", "url": f"{BASE_URL}/movies?genre=romance-movies", "type": "movie", "logo": "cat_movies_logo.png"},
    {"title": "خيال علمي (Sci-Fi)", "url": f"{BASE_URL}/movies?genre=sci-fi-movies", "type": "movie", "logo": "cat_movies_logo.png"},
    {"title": "جريمة (Crime)", "url": f"{BASE_URL}/movies?genre=crime-movies", "type": "movie", "logo": "cat_movies_logo.png"},
    {"title": "مغامرات (Adventure)", "url": f"{BASE_URL}/movies?genre=adventure-movies", "type": "movie", "logo": "cat_movies_logo.png"},
]


def get_categories():
    return CATEGORIES


def _extract_card_title(card):
    for sel in ("h2", "h3", "h4", ".q-film-title", ".title", ".card-title", ".collection-title", ".series-title"):
        el = card.select_one(sel)
        if el:
            txt = el.get_text(" ", strip=True)
            if txt and txt not in ("تفاصيل الفيلم", "ابدأ بأول فيلم"):
                return txt
    t = card.get("title") or card.get("aria-label") or ""
    if t and t.strip() not in ("تفاصيل الفيلم", "ابدأ بأول فيلم"):
        return t.strip()
    img = card.find("img")
    if img and img.get("alt", "").strip():
        return img["alt"].strip()
    txt = card.get_text(" ", strip=True)
    if txt in ("تفاصيل الفيلم", "ابدأ بأول فيلم"):
        return ""
    return txt


def _extract_card_poster(card):
    img = card.find("img")
    if not img:
        return ""
    poster = (
        img.get("data-src")
        or img.get("data-original")
        or img.get("data-echo")
        or img.get("src")
        or ""
    )
    if "echo-lzld.png" in poster:
        poster = img.get("data-echo") or img.get("data-src") or ""
    return _absolute_url(poster)


def _parse_cards(soup, is_collection_listing=False):
    items = []
    seen_urls = set()

    if is_collection_listing:
        anchors = soup.select("a[href*='/movieseries/']")
    else:
        anchors = soup.select("a.q-film-card[href*='/movie/'], .q-film-item a[href*='/movie/'], .poster-grid-item a[href*='/movie/']")
        if not anchors:
            anchors = soup.select("a[href*='/movie/']")

    for a_tag in anchors:
        href = a_tag.get("href")
        if not href:
            continue
        item_url = _absolute_url(href)
        if not item_url or item_url in seen_urls:
            continue
        if is_collection_listing:
            if not re.search(r"/movieseries/[a-zA-Z0-9_-]+", item_url):
                continue
        else:
            if not re.search(r"/movie/[a-zA-Z0-9_-]+", item_url):
                continue

        raw_title = _extract_card_title(a_tag)
        if not raw_title:
            continue

        # Strip leading year/quality/duration badges concatenated by get_text
        cleaned = re.sub(r"^(?:(?:19|20)\d{2}\s*)?(?:(?:1080p|720p|480p|4K|2160p|Blu-?ray|WEB-?DL|HDCAM|HDTC|CAM|HD)\s*)*(?:\d{1,2}:\d{2}(?::\d{2})?\s*)?", "", raw_title, flags=re.I).strip()
        if cleaned:
            raw_title = cleaned

        seen_urls.add(item_url)
        poster = _extract_card_poster(a_tag)

        year_el = a_tag.select_one(".q-film-year, .year")
        year = year_el.get_text(strip=True) if year_el else ""
        if not year:
            m_year = re.search(r"(?:19|20)\d{2}", a_tag.get_text(" ", strip=True))
            if m_year:
                year = m_year.group(0)

        q_el = a_tag.select_one(".q-film-quality, .quality, .hot, .ribon")
        quality = q_el.get_text(strip=True) if q_el else ""

        dur_el = a_tag.select_one(".q-film-duration, .duration, .pm-label-duration")
        duration = dur_el.get_text(strip=True) if dur_el else ""

        entry = {
            "title": clean_title(raw_title),
            "original_title": raw_title,
            "url": item_url,
            "poster": poster,
            "backdrop": poster,
            "year": year,
            "quality": quality or "HD",
            "duration": duration,
            "type": "series" if is_collection_listing else "movie",
        }
        if is_collection_listing:
            entry["is_series"] = True
        items.append(entry)

    return items


def get_items_list(url):
    write_log(f"QFilm fetching items: {url}")
    items = []
    resp = _request_get(url)
    if not resp:
        return items

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        parsed_path = urllib.parse.urlparse(resp.url or url).path.rstrip("/")
        is_collection_listing = (parsed_path == "/movieseries")
        items = _parse_cards(soup, is_collection_listing=is_collection_listing)

        # Pagination
        next_link = None
        for a in soup.select(".pagination a[href], a[rel='next'][href], a[href*='page=']"):
            txt = a.get_text(strip=True)
            href = a.get("href", "")
            if not href or href == "#":
                continue
            if a.get("rel") and "next" in a.get("rel"):
                next_link = href
                break
            if any(k in txt for k in ("»", "التالي", "Next", "›")):
                next_link = href
                break

        if next_link:
            next_url = _absolute_url(next_link)
            if next_url and next_url != _normalize_url(url):
                items.append({
                    "title": "الصفحة التالية >> (Next Page)",
                    "url": next_url,
                    "poster": "",
                    "type": "pagination",
                    "action": "load_more",
                })

    except Exception as e:
        write_log(f"QFilm get_items_list error: {e}")

    write_log(f"QFilm loaded {len(items)} items from {url}")
    return items


def get_series_episodes(series_url):
    if not series_url or "/movieseries/" not in series_url:
        return []
    write_log(f"QFilm fetching collection items: {series_url}")
    resp = _request_get(series_url)
    if not resp:
        return []
    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        movies = _parse_cards(soup, is_collection_listing=False)
        for idx, m in enumerate(movies, start=1):
            m["episode"] = idx
            m["season"] = 1
        return movies
    except Exception as e:
        write_log(f"QFilm get_series_episodes error: {e}")
    return []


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
    write_log(f"QFilm fetching details: {url}")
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
        html_text = resp.text
        soup = BeautifulSoup(html_text, "html.parser")

        # Title
        raw_title = ""
        h1 = soup.find("h1")
        if h1:
            raw_title = h1.get_text(" ", strip=True)
        if not raw_title and soup.title:
            raw_title = soup.title.get_text(strip=True).split("-")[0].strip()

        details["original_title"] = raw_title
        details["title"] = clean_title(raw_title)

        # Poster
        poster = ""
        meta_img = soup.find("meta", property="og:image")
        if meta_img and meta_img.get("content"):
            poster = meta_img["content"]
        if not poster:
            img = soup.select_one(".q-detail-poster img, .poster img, .q-film-visual img")
            if img:
                poster = img.get("data-src") or img.get("src") or ""
        details["poster"] = _absolute_url(poster)
        details["backdrop"] = details["poster"]

        # Plot
        story = soup.select_one(".q-detail-plot, .q-detail-story, .StoryBoxText, .description, p.story")
        if story:
            details["plot"] = story.get_text(" ", strip=True)
        else:
            meta_desc = soup.find("meta", property="og:description") or soup.find("meta", attrs={"name": "description"})
            if meta_desc and meta_desc.get("content"):
                details["plot"] = meta_desc["content"].strip()

        # Year & Quality
        m_year = re.search(r"(?:19|20)\d{2}", raw_title + " " + details["plot"])
        if m_year:
            details["year"] = m_year.group(0)
        q_m = re.search(r"(1080p|720p|480p|4K|2160p|BluRay|WEB-DL|WEBRip|HDCAM|HDTC|CAM|HD|FHD)", raw_title + " " + html_text[:20000], re.I)
        if q_m:
            details["quality"] = q_m.group(1).upper()

        # Find watch page URL
        watch_url = ""
        if "/watch/movie/" in url:
            watch_url = url
        else:
            a_watch = soup.select_one("a[href*='/watch/movie/']")
            if a_watch and a_watch.get("href"):
                watch_url = _absolute_url(a_watch["href"])
            elif "/movie/" in url:
                watch_url = _normalize_url(url).replace("/movie/", "/watch/movie/", 1)

        options = []
        seen_urls = set()
        if watch_url:
            resp_watch = resp if watch_url == url else _request_get(watch_url, referer=url)
            if resp_watch:
                w_html = resp_watch.text
                w_soup = BeautifulSoup(w_html, "html.parser")
                raw_embeds = []

                for ifr in w_soup.find_all("iframe"):
                    src = (ifr.get("src") or ifr.get("data-src") or "").strip()
                    if src:
                        raw_embeds.append(src)

                for m_emb in re.findall(r'''["']embedUrl["']\s*:\s*["']([^"']+)["']''', w_html):
                    raw_embeds.append(m_emb.replace("\\/", "/"))

                for m_src in re.findall(r'''data-(?:embed|src|url)=["'](https?://[^"']+)["']''', w_html):
                    raw_embeds.append(m_src)

                for idx, embed_url in enumerate(raw_embeds):
                    if not embed_url or embed_url.startswith(("about:", "javascript:", "data:")):
                        continue
                    if embed_url.startswith("//"):
                        embed_url = "https:" + embed_url
                    if not embed_url.startswith("http"):
                        continue
                    low = embed_url.lower()
                    if any(skip in low for skip in ("googletagmanager", "googlesyndication", "doubleclick", "facebook.com", "twitter.com", "youtube.com/embed/")):
                        continue
                    if embed_url in seen_urls:
                        continue
                    seen_urls.add(embed_url)

                    host_name = _extract_host_name(embed_url)
                    options.append({
                        "title": f"[مشاهدة] - {host_name} (سيرفر {len(options) + 1})",
                        "action": "watch",
                        "watch_url": embed_url,
                        "server": host_name,
                        "host": host_name,
                        "server_name": f"سيرفر {len(options) + 1}",
                        "quality": details.get("quality") or "HD",
                        "size": details.get("quality") or "HD",
                    })

        details["options"] = options

    except Exception as e:
        write_log(f"QFilm get_movie_details error: {e}")

    write_log(f"QFilm loaded {len(details['options'])} options for: {details['title']}")
    return details


def get_video_stream_url(watch_url):
    write_log(f"QFilm resolving video stream: {watch_url}")
    parser = LiteUrlParser(session=session)
    return parser.resolve(watch_url, referer=f"{BASE_URL}/")


def get_direct_file_url(download_url):
    write_log(f"QFilm resolving direct file: {download_url}")
    parser = LiteUrlParser(session=session)
    return parser.resolve(download_url, referer=f"{BASE_URL}/")


def search(query):
    write_log(f"QFilm searching: {query}")
    encoded_q = urllib.parse.quote(str(query).strip())
    search_url = f"{BASE_URL}/movies?q={encoded_q}"
    return get_items_list(search_url)
