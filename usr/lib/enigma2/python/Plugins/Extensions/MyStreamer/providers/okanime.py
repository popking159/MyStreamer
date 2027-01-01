import base64
import json
import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://ww3.okanime.xyz"
PORTAL_URL = "https://okanime.xyz"
MIRROR_DOMAINS = ["okanime.xyz", "ww3.okanime.xyz", "ww2.okanime.xyz", "ww1.okanime.xyz"]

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
    """Normalize relative URLs and ensure portal domain points to ww3 content server."""
    if not url:
        return ""
    u = str(url).strip()
    if u.startswith("//"):
        u = "https:" + u
    elif u.startswith("/"):
        u = urllib.parse.urljoin(f"{BASE_URL}/", u)

    if u.startswith(PORTAL_URL) and not u.startswith(BASE_URL):
        u = u.replace(PORTAL_URL, BASE_URL)

    return u


def _absolute_url(url):
    return _normalize_url(url)


def _request_get(url, referer=None, timeout=12):
    norm_url = _normalize_url(url)
    try:
        resp = session.get(norm_url, headers=get_headers(referer=referer), timeout=timeout)
        if resp.status_code == 200:
            return resp
        write_log(f"OkAnime _request_get status {resp.status_code} for {norm_url}")
    except Exception as e:
        write_log(f"OkAnime _request_get error on {norm_url}: {e}")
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
        t = re.sub(r"^(?:انمي|أنمي)\s+", "", t, flags=re.I).strip()
        t = re.sub(r"^فيلم\s+", "", t, flags=re.I).strip()
        t = re.sub(r"^مسلسل\s+", "", t, flags=re.I).strip()
        changed = (t != before)

    patterns = [
        r"\s+اوك\s*انمي(?:\s+|$)",
        r"\s+Okanime(?:\s+|$)",
        r"\s+مترجم\s+اون\s*لاين(?:\s+|$)",
        r"\s+مترجم\s+اونلاين(?:\s+|$)",
        r"\s+مترجم\s+أون\s*لاين(?:\s+|$)",
        r"\s+مترجم\s+أونلاين(?:\s+|$)",
        r"\s+مدبلج\s+اون\s*لاين(?:\s+|$)",
        r"\s+مدبلج\s+اونلاين(?:\s+|$)",
        r"\s+مترجم\s+للعربية(?:\s+|$)",
        r"\s+مدبلج\s+للعربية(?:\s+|$)",
        r"\s+مترجم\s+عربي(?:\s+|$)",
        r"\s+مدبلج\s+عربي(?:\s+|$)",
        r"\s+مترجم\s+كامل(?:\s+|$)",
        r"\s+مترجم[ةه]?(?:\s+|$)",
        r"\s+مدبلج[ةه]?(?:\s+|$)",
        r"\s+اون\s*لاين(?:\s+|$)",
        r"\s+اونلاين(?:\s+|$)",
        r"\s+كامل[ةه]?(?:\s+|$)",
        r"\s+جميع\s+الحلقات(?:\s+|$)",
        r"\s+بجود[ةه]\s+عالي[ةه](?:\s+|$)",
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
        "url": f"{BASE_URL}",
        "type": "mixed",
        "logo": "cat_mix_logo.png",
    },
    {
        "title": "قائمة الأنمي (Anime List)",
        "url": f"{BASE_URL}/anime-list",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "أفلام الأنمي (Anime Movies)",
        "url": f"{BASE_URL}/anime-movies",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "يعرض الآن (Currently Airing)",
        "url": f"{BASE_URL}/state/currently-airing",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "أنمي الموسم (Current Season)",
        "url": f"{BASE_URL}/current-season",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "الأعلى تقييماً (Top Anime)",
        "url": f"{BASE_URL}/top-anime",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "جدول البث (Schedule)",
        "url": f"{BASE_URL}/schedule",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "أكشن (Action)",
        "url": f"{BASE_URL}/genre/action",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مغامرات (Adventure)",
        "url": f"{BASE_URL}/genre/adventure",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "كوميدي (Comedy)",
        "url": f"{BASE_URL}/genre/comedy",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "دراما (Drama)",
        "url": f"{BASE_URL}/genre/drama",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "خيال (Fantasy)",
        "url": f"{BASE_URL}/genre/fantasy",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "غموض (Mystery)",
        "url": f"{BASE_URL}/genre/mystery",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "رومانسي (Romance)",
        "url": f"{BASE_URL}/genre/romance",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
]


def get_categories():
    return CATEGORIES


def get_items_list(url):
    write_log(f"OkAnime fetching items: {url}")
    items = []
    resp = _request_get(url)
    if not resp:
        return items

    try:
        soup = BeautifulSoup(resp.text, "html.parser")

        # 1. Parse standard cards (.anime-card or columns)
        cards = soup.select(".anime-card, .col-6.col-md-3, .col-4.col-md-2, .anime-item")
        if not cards:
            cards = soup.find_all(lambda t: t.name in ["div", "article", "li"] and t.find("a", href=lambda h: h and ("/anime/" in h or "/episode/" in h)))

        seen_urls = set()

        for card in cards:
            # Find item link
            a_tag = card.find("a", href=lambda h: h and "/anime/" in h)
            if not a_tag:
                a_tag = card.find("a", href=lambda h: h and "/episode/" in h)
            if not a_tag:
                a_tag = card.find("a", href=True)

            if not a_tag:
                continue

            item_url = _absolute_url(a_tag["href"])
            if not item_url or item_url in seen_urls:
                continue
            if not any(k in item_url for k in ["/anime/", "/episode/"]):
                continue

            seen_urls.add(item_url)

            # Title
            raw_title = ""
            title_el = card.find(class_="anime-title")
            if title_el:
                h4 = title_el.find("h4")
                if h4:
                    raw_title = h4.get_text(" ", strip=True)
            if not raw_title:
                h3 = card.find("h3") or card.find("h4")
                if h3:
                    raw_title = h3.get_text(" ", strip=True)
            if not raw_title:
                img = card.find("img")
                if img and img.get("alt"):
                    raw_title = img["alt"].split("|")[0].strip()
            if not raw_title:
                raw_title = a_tag.get("title") or a_tag.get_text(strip=True)

            if not raw_title or len(raw_title) < 2:
                continue

            # Poster
            img = card.find("img")
            poster = ""
            if img:
                poster = img.get("data-src") or img.get("src") or ""
            poster = _absolute_url(poster)

            # Determine type (movie vs series)
            is_movie = False
            card_text = card.get_text(" ", strip=True)
            if "anime-movies" in url or "فيلم" in raw_title or "فيلم" in card_text:
                is_movie = True
            elif "/episode/" in item_url and not any(k in raw_title for k in ["مسلسل", "انمي"]):
                is_movie = False

            item_type = "movie" if is_movie else "series"

            items.append({
                "title": clean_title(raw_title),
                "original_title": raw_title,
                "url": item_url,
                "poster": poster,
                "backdrop": poster,
                "year": "",
                "quality": "HD",
                "type": item_type,
            })

        # Pagination
        pag = soup.find("ul", class_="pagination") or soup.find(class_=lambda c: c and "pagination" in str(c))
        if pag:
            next_link = None
            for a in pag.find_all("a", href=True):
                txt = a.get_text(strip=True)
                href = a["href"]
                if any(k in txt for k in ["التالي", "Next", "›", "»"]) and href != "#":
                    next_link = href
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
        write_log(f"OkAnime get_items_list error: {e}")

    write_log(f"OkAnime loaded {len(items)} items from {url}")
    return items


def get_series_episodes(series_url):
    write_log(f"OkAnime fetching series episodes: {series_url}")
    episodes = []
    resp = _request_get(series_url)
    if not resp:
        return episodes

    try:
        soup = BeautifulSoup(resp.text, "html.parser")

        # Series title
        series_title = ""
        h1 = soup.find("h1")
        if h1:
            series_title = clean_title(h1.get_text(strip=True))

        # Poster
        poster = ""
        meta_img = soup.find("meta", property="og:image")
        if meta_img:
            poster = meta_img.get("content", "")
        if not poster:
            p_img = soup.find("img", class_="animepage-poster")
            if p_img:
                poster = p_img.get("src") or p_img.get("data-src") or ""
        poster = _absolute_url(poster)

        # Parse episodes from .ep-compact-grid
        seen_urls = set()
        raw_episodes = []

        ep_container = soup.find(class_="ep-compact-grid") or soup.find(id="episodes")
        if ep_container:
            for a in ep_container.find_all("a", href=True):
                href = _absolute_url(a["href"])
                if not href or href in seen_urls or "/episode/" not in href:
                    continue
                seen_urls.add(href)

                raw_t = a.get("title") or a.get_text(strip=True)
                m_num = re.search(r"(\d+)", raw_t)
                ep_num = int(m_num.group(1)) if m_num else 0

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

        # Fallback: check any links with /episode/ on page
        if not raw_episodes:
            for a in soup.find_all("a", href=lambda h: h and "/episode/" in h):
                href = _absolute_url(a["href"])
                if not href or href in seen_urls:
                    continue
                seen_urls.add(href)

                raw_t = a.get("title") or a.get_text(strip=True)
                m_num = re.search(r"(?:الحلقة|episode-)\s*(\d+)", href + " " + raw_t, re.I)
                ep_num = int(m_num.group(1)) if m_num else 0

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

        raw_episodes.sort(key=lambda x: x["ep_num"] if x["ep_num"] > 0 else 9999)
        episodes = raw_episodes

    except Exception as e:
        write_log(f"OkAnime get_series_episodes error: {e}")

    write_log(f"OkAnime loaded {len(episodes)} episodes for {series_url}")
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
    write_log(f"OkAnime fetching details: {url}")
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

    target_url = url

    # If an anime page is passed, look for its single episode (movie) or first episode
    if "/anime/" in url:
        resp_anime = _request_get(url)
        if resp_anime:
            soup_a = BeautifulSoup(resp_anime.text, "html.parser")
            h1 = soup_a.find("h1")
            if h1:
                details["title"] = clean_title(h1.get_text(strip=True))
                details["original_title"] = h1.get_text(strip=True)

            meta_p = soup_a.find("meta", property="og:image")
            if meta_p and meta_p.get("content"):
                details["poster"] = _absolute_url(meta_p["content"])
                details["backdrop"] = details["poster"]

            meta_d = soup_a.find("meta", property="og:description")
            if meta_d and meta_d.get("content"):
                details["plot"] = meta_d["content"].strip()

            ep_btn = soup_a.select(".ep-compact-grid a.ep-compact-btn")
            if ep_btn:
                target_url = _absolute_url(ep_btn[0]["href"])

    resp = _request_get(target_url, referer=url)
    if not resp:
        return details

    try:
        soup = BeautifulSoup(resp.text, "html.parser")

        # Title
        raw_title = ""
        h1 = soup.find("h1")
        if h1:
            raw_title = h1.get_text(strip=True)
        if not raw_title and soup.title:
            raw_title = soup.title.get_text(strip=True).split("|")[0].strip()

        if not details["title"]:
            details["original_title"] = raw_title
            details["title"] = clean_title(raw_title)

        # Poster
        if not details["poster"]:
            meta_img = soup.find("meta", property="og:image")
            if meta_img:
                details["poster"] = _absolute_url(meta_img.get("content", ""))
                details["backdrop"] = details["poster"]

        # Plot
        if not details["plot"]:
            meta_desc = soup.find("meta", property="og:description")
            if meta_desc and meta_desc.get("content"):
                details["plot"] = meta_desc["content"].strip()

        options = []
        seen_urls = set()

        # 1. Watch servers inside #watch
        watch_pane = soup.find("div", id="watch")
        if watch_pane:
            for a in watch_pane.find_all("a", class_="ep-link"):
                m_click = re.search(r"setServer\(['\"]([^'\"]+)['\"]\)", str(a))
                embed_url = m_click.group(1) if m_click else a.get("data-url", "")
                embed_url = _normalize_url(embed_url)
                if not embed_url or not embed_url.startswith("http") or embed_url in seen_urls:
                    continue
                seen_urls.add(embed_url)

                s_name = a.get("data-server") or "سيرفر"
                quality = a.get("data-umami-event-quality") or ""
                raw_text = a.get_text(" ", strip=True)
                if not quality:
                    for q in ["FHD", "1080p", "HD", "720p", "SD", "480p"]:
                        if q in raw_text:
                            quality = q
                            break

                host_name = _extract_host_name(embed_url)
                display_host = host_name if host_name and host_name.lower() != "server" else s_name.capitalize()
                lbl_q = quality or "HD"

                options.append({
                    "title": f"[مشاهدة] - {display_host} ({lbl_q})",
                    "action": "watch",
                    "watch_url": embed_url,
                    "server": display_host,
                    "host": display_host,
                    "server_name": s_name,
                    "quality": lbl_q,
                    "size": lbl_q,
                })

        # 2. Download servers inside #download
        dl_pane = soup.find("div", id="download")
        if dl_pane:
            for a in dl_pane.find_all("a", class_="ep-link"):
                dl_url = a.get("href", "").strip()
                dl_url = _normalize_url(dl_url)
                if not dl_url or dl_url.startswith("javascript:") or not dl_url.startswith("http") or dl_url in seen_urls:
                    continue
                seen_urls.add(dl_url)

                raw_text = a.get_text(" ", strip=True)
                quality = ""
                for q in ["FHD", "1080p", "HD", "720p", "SD", "480p"]:
                    if q in raw_text:
                        quality = q
                        break

                host_name = _extract_host_name(dl_url)
                lbl_q = quality or "HD"

                options.append({
                    "title": f"[تحميل] - {host_name} ({lbl_q})",
                    "action": "download",
                    "download_url": dl_url,
                    "server": host_name,
                    "host": host_name,
                    "server_name": host_name,
                    "quality": lbl_q,
                    "size": lbl_q,
                })

        details["options"] = options

    except Exception as e:
        write_log(f"OkAnime get_movie_details error: {e}")

    write_log(f"OkAnime loaded {len(details['options'])} options for: {details['title']}")
    return details


def get_video_stream_url(watch_url):
    write_log(f"OkAnime resolving video stream: {watch_url}")
    parser = LiteUrlParser(session=session)
    return parser.resolve(watch_url)


def get_direct_file_url(download_url):
    write_log(f"OkAnime resolving direct file: {download_url}")
    parser = LiteUrlParser(session=session)
    return parser.resolve(download_url)


def search(query):
    write_log(f"OkAnime searching: {query}")
    items = []
    search_api = f"{BASE_URL}/api/search?q={urllib.parse.quote(query)}"
    try:
        resp = session.get(search_api, headers=get_headers(), timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            for entry in data:
                slug = entry.get("slug")
                if not slug:
                    continue
                name = entry.get("name") or slug
                item_url = f"{BASE_URL}/anime/{slug}"
                poster = _absolute_url(entry.get("poster") or "")
                is_movie = entry.get("type") == "فيلم"

                items.append({
                    "title": clean_title(name),
                    "original_title": name,
                    "url": item_url,
                    "poster": poster,
                    "backdrop": poster,
                    "type": "movie" if is_movie else "series",
                })
    except Exception as e:
        write_log(f"OkAnime search error: {e}")

    write_log(f"OkAnime search returned {len(items)} items for {query}")
    return items

