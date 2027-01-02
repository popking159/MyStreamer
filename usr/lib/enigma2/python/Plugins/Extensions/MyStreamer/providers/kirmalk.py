import re
import urllib.parse
from bs4 import BeautifulSoup
import requests
import urllib3

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

BASE_URL = "https://maz.kirmalk.com/kr21"

session = requests.Session()
session.verify = False
adapter = requests.adapters.HTTPAdapter(
    pool_connections=10, pool_maxsize=10, max_retries=3)
session.mount("http://", adapter)
session.mount("https://", adapter)


def _get_origin(url):
    if url and url.startswith(("http://", "https://")):
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme and parsed.netloc:
            return f"{parsed.scheme}://{parsed.netloc}"
    return BASE_URL


def get_headers(referer=None):
    ref = referer or f"{BASE_URL}/"
    try:
        ref = urllib.parse.quote(urllib.parse.unquote(ref), safe=":/?&=#%")
    except Exception:
        ref = f"{BASE_URL}/"
    return {
        "User-Agent": get_current_user_agent(),
        "Referer": ref,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "ar,en-US;q=0.7,en;q=0.3",
    }


def _normalize_url(url, base=None):
    if not url:
        return ""
    u = str(url).strip()
    target_base = base or BASE_URL
    if u.startswith("//"):
        u = "https:" + u
    elif not u.startswith(("http://", "https://")):
        u = urllib.parse.urljoin(f"{target_base.rstrip('/')}/", u)
    try:
        return urllib.parse.quote(urllib.parse.unquote(u), safe=":/?&=#%")
    except Exception:
        return u


def _clean_poster_url(url, base=None):
    full_url = _normalize_url(url, base)
    if "catalog-thumb.php?" in full_url:
        try:
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(full_url).query)
            inner = qs.get("src", [""])[0]
            if inner:
                return _normalize_url(inner, base)
        except Exception:
            pass
    return full_url


def _request_get(url, referer=None, timeout=12):
    global BASE_URL
    norm_url = _normalize_url(url)
    try:
        resp = session.get(norm_url, headers=get_headers(referer=referer), timeout=timeout)
        if resp.status_code == 200:
            if resp.url and resp.url.startswith(("http://", "https://")):
                live_origin = _get_origin(resp.url)
                if live_origin and "kirmalk" in live_origin.lower() and live_origin != BASE_URL:
                    BASE_URL = live_origin
            return resp
        write_log(f"Kirmalk _request_get status {resp.status_code} for {norm_url}")
    except Exception as e:
        write_log(f"Kirmalk _request_get error on {norm_url}: {e}")
    return None


def clean_title(title):
    if not title:
        return ""
    t = str(title).strip()
    t = re.sub(r"[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def get_categories():
    """Return categorized navigation for Kirmalk."""
    write_log("Kirmalk fetching categories")
    return [
        {
            "title": "أحدث الإضافات (Latest Additions)",
            "url": f"{BASE_URL}/newvideos.php",
            "icon": "cat_latest.png",
        },
        {
            "title": "أحدث الحلقات (Latest Episodes)",
            "url": f"{BASE_URL}/episodes.php",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "أحدث الأفلام (Latest Movies)",
            "url": f"{BASE_URL}/movies02",
            "icon": "cat_movies.png",
        },
        {
            "title": "جميع المسلسلات (All Series)",
            "url": f"{BASE_URL}/series02",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "مسلسلات مصرية (Egyptian Series)",
            "url": f"{BASE_URL}/series02?type=egyptian",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "مسلسلات خليجية (Gulf Series)",
            "url": f"{BASE_URL}/series02?type=gulf",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "مسلسلات شامية (Shami Series)",
            "url": f"{BASE_URL}/series02?type=shami",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "مسلسلات مغربية (Moroccan Series)",
            "url": f"{BASE_URL}/series02?type=moroccan",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "مسلسلات تركية (Turkish Series)",
            "url": f"{BASE_URL}/series02?type=turkish",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "مسلسلات هندية (Indian Series)",
            "url": f"{BASE_URL}/series02?type=indian",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "مسلسلات أجنبية (Foreign Series)",
            "url": f"{BASE_URL}/category.php?cat=seriesen5",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "مسلسلات آسيوية (Asian Series)",
            "url": f"{BASE_URL}/category.php?cat=asiatv3",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "مسلسلات أنمي (Anime Series)",
            "url": f"{BASE_URL}/category.php?cat=seriesin",
            "icon": "cat_anime.png",
        },
        {
            "title": "برامج تلفزيونية (TV Programs)",
            "url": f"{BASE_URL}/series02?type=tv",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "أفلام أون لاين (All Movies Cat)",
            "url": f"{BASE_URL}/category.php?cat=movie14",
            "icon": "cat_movies.png",
        },
        {
            "title": "أطفال (Kids)",
            "url": f"{BASE_URL}/category.php?cat=kids1",
            "icon": "cat_anime.png",
        },
    ]


def _extract_year_and_quality(title):
    year = ""
    quality = "HD"
    if not title:
        return year, quality
    m_year = re.search(r"\b(19\d{2}|20\d{2})\b", title)
    if m_year:
        year = m_year.group(1)
    m_qual = re.search(
        r"\b(1080p|720p|480p|4k|2160p|bluray|web-dl|webrip|hdrip|fhd|hd)\b",
        title,
        re.I,
    )
    if m_qual:
        quality = m_qual.group(1).upper()
    return year, quality


def get_items_list(category_url):
    """Parse list of movies/series/episodes from Kirmalk."""
    write_log(f"Kirmalk fetching items: {category_url}")
    items = []

    resp = _request_get(category_url)
    if not resp:
        return items

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        page_base = resp.url or category_url
        page_origin = _get_origin(page_base)
        seen_urls = set()

        # Kirmalk uses different card classes depending on the section
        cards = soup.select(
            "article.kr-series-tile, article.kr-vcard, article.kr-latest-card, div.video-card"
        )
        for card in cards:
            a_tag = card.find("a", href=True)
            if not a_tag:
                continue
            href = a_tag["href"]
            if not href or href == "#" or "javascript:" in href:
                continue
            full_url = _normalize_url(href, page_origin)
            if full_url in seen_urls:
                continue
            seen_urls.add(full_url)

            title_el = card.select_one("h3, h4, .video-title, .kr-series-copy h3")
            img = card.find("img")
            title = clean_title(
                a_tag.get("title")
                or (title_el.get_text(" ", strip=True) if title_el else "")
                or (img.get("alt") if img else "")
                or a_tag.get_text(" ", strip=True)
            )
            if not title:
                continue

            poster = ""
            if img:
                poster = _clean_poster_url(
                    img.get("data-src") or img.get("data-lazy-src") or img.get("src") or "",
                    page_origin,
                )

            is_series = (
                "series-profile.php" in full_url
                or "kr-series-tile" in (card.get("class") or [])
                or any(kw in title for kw in ["مسلسل", "حلقة", "الحلقة", "موسم"])
            )
            year, quality = _extract_year_and_quality(title)

            items.append({
                "title": title,
                "original_title": title,
                "url": full_url,
                "poster": poster,
                "backdrop": poster,
                "year": year,
                "quality": quality,
                "rating": "HD",
                "type": "series" if is_series else "movie",
            })

        # Pagination (.pagination or .kr-pagination)
        pag = soup.select_one("nav.kr-pagination, ul.pagination, .pagination")
        if pag:
            next_url = None
            for p_a in pag.find_all("a", href=True):
                p_txt = p_a.get_text(" ", strip=True)
                p_href = p_a["href"]
                if p_href == "#" or "javascript:" in p_href:
                    continue
                if p_txt in (">>", "»", "التالي", "التالي »", "❮", "next") or 'rel="next"' in str(p_a):
                    next_url = urllib.parse.urljoin(page_base, p_href)
                    break

            # Fallback for Bootstrap pagination with no '»' link: pick the page after active
            if not next_url:
                active_li = pag.find("li", class_="active")
                if active_li:
                    next_li = active_li.find_next_sibling("li")
                    if next_li and "disabled" not in (next_li.get("class") or []):
                        cand_a = next_li.find("a", href=True)
                        if cand_a and cand_a["href"] != "#":
                            next_url = urllib.parse.urljoin(page_base, cand_a["href"])

            if next_url and next_url not in seen_urls:
                items.append({
                    "title": "الصفحة التالية",
                    "url": next_url,
                    "type": "pagination",
                    "direction": "next",
                })

    except Exception as e:
        write_log(f"Kirmalk get_items_list error: {e}")

    write_log(f"Kirmalk loaded {len(items)} items from {category_url}")
    return items


def _extract_ep_num(title, fallback=1):
    if not title:
        return fallback
    m = re.search(r"الحلقة\s*(\d+)", title)
    if m:
        return int(m.group(1))
    m2 = re.search(r"\b(\d+)\b", title)
    return int(m2.group(1)) if m2 else fallback


def get_series_episodes(series_url):
    """Extract episodes for a Kirmalk series profile or episode watch URL."""
    write_log(f"Kirmalk fetching series episodes: {series_url}")
    episodes = []

    resp = _request_get(series_url)
    if not resp:
        return episodes

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        page_origin = _get_origin(resp.url or series_url)

        # If passed an episode watch.php URL, follow its breadcrumb link to series-profile.php
        if "watch.php" in series_url:
            bc_ser = soup.select_one("a.breadcrumb-item[href*='series-profile.php']")
            if bc_ser and bc_ser.get("href"):
                ser_url = _normalize_url(bc_ser["href"], page_origin)
                write_log(f"Kirmalk following parent series link: {ser_url}")
                return get_series_episodes(ser_url)

        og_img = soup.find("meta", property="og:image")
        series_poster = _clean_poster_url(og_img["content"], page_origin) if og_img and og_img.get("content") else ""

        og_desc = soup.find("meta", property="og:description")
        series_plot = clean_title(og_desc["content"]) if og_desc and og_desc.get("content") else ""

        seen_urls = set()
        raw_eps = []
        ep_cards = soup.select("div.kr-episodes article.kr-episode, article.kr-episode")
        for card in ep_cards:
            a = card.find("a", href=True)
            if not a or "watch.php" not in a["href"]:
                continue
            full_url = _normalize_url(a["href"], page_origin)
            if full_url in seen_urls:
                continue
            seen_urls.add(full_url)

            h4 = card.find("h4")
            img = card.find("img")
            title = clean_title(
                (h4.get_text(" ", strip=True) if h4 else "")
                or (img.get("alt") if img else "")
                or a.get("title")
                or a.get_text(" ", strip=True)
            )
            if not title:
                continue

            ep_poster = ""
            if img:
                ep_poster = _clean_poster_url(
                    img.get("data-src") or img.get("src") or "", page_origin
                )
            if not ep_poster:
                ep_poster = series_poster

            raw_eps.append({
                "title": title,
                "url": full_url,
                "poster": ep_poster,
                "backdrop": ep_poster,
                "plot": series_plot,
                "ep_num": _extract_ep_num(title, len(raw_eps) + 1),
            })

        raw_eps.sort(key=lambda e: e["ep_num"])
        for ep in raw_eps:
            episodes.append({
                "title": ep["title"],
                "original_title": ep["title"],
                "url": ep["url"],
                "poster": ep["poster"],
                "backdrop": ep["backdrop"],
                "plot": ep["plot"],
                "season": 1,
                "episode": ep["ep_num"],
                "type": "episode",
            })

    except Exception as e:
        write_log(f"Kirmalk get_series_episodes error: {e}")

    write_log(f"Kirmalk loaded {len(episodes)} episodes from {series_url}")
    return episodes


def _extract_host_name(url):
    if not url:
        return "Server"
    try:
        domain = urllib.parse.urlparse(url).netloc.replace("www.", "").lower()
        if "hdup" in domain:
            return "HDUp"
        if "hd-vk" in domain:
            return "HDVK"
        if "ok.ru" in domain or "odnoklassniki" in domain:
            return "Ok.ru"
        if "film77" in domain:
            return "Film77"
        if "vidoba" in domain:
            return "Vidoba"
        if "vidspeed" in domain:
            return "VidSpeed"
        if "mp4plus" in domain:
            return "MP4Plus"
        if "vidmoly" in domain:
            return "VidMoly"
        if "dood" in domain:
            return "DoodStream"
        parts = domain.split(".")
        return parts[-2].capitalize() if len(parts) >= 2 else domain.capitalize()
    except Exception:
        return "Server"


def get_movie_details(movie_url):
    """Fetch movie or episode details and #WatchServers options."""
    details = {
        "title": "",
        "original_title": "",
        "url": movie_url,
        "poster": "",
        "backdrop": "",
        "plot": "",
        "rating": "HD",
        "year": "",
        "quality": "HD",
        "options": [],
        "type": "movie",
    }

    try:
        write_log(f"Kirmalk fetching movie details: {movie_url}")
        resp = _request_get(movie_url)
        if not resp:
            return details

        soup = BeautifulSoup(resp.text, "html.parser")
        page_origin = _get_origin(resp.url or movie_url)

        h1 = soup.select_one("h1.modern-video-title, h1")
        title = clean_title(h1.get_text(" ", strip=True)) if h1 else ""
        if not title and soup.title:
            title = clean_title(soup.title.get_text(strip=True).split("-")[0])
        details["title"] = title
        details["original_title"] = title

        og_img = soup.find("meta", property="og:image")
        if og_img and og_img.get("content"):
            details["poster"] = _clean_poster_url(og_img["content"], page_origin)
            details["backdrop"] = details["poster"]

        og_desc = soup.find("meta", property="og:description")
        if og_desc and og_desc.get("content"):
            details["plot"] = clean_title(og_desc["content"])

        year, quality = _extract_year_and_quality(title)
        details["year"] = year
        details["quality"] = quality

        options = []
        seen_urls = set()

        for btn in soup.select("#WatchServers button[data-embed]"):
            raw_emb = (btn.get("data-embed") or "").strip()
            if not raw_emb:
                continue
            if raw_emb.startswith("<"):
                m_src = re.search(r'src=["\']([^"\']+)["\']', raw_emb, re.I)
                raw_emb = m_src.group(1) if m_src else ""
            embed_url = _normalize_url(raw_emb, page_origin)
            if not embed_url or embed_url in seen_urls:
                continue
            seen_urls.add(embed_url)

            s_label = clean_title(btn.get_text(" ", strip=True)) or "سيرفر"
            host_name = _extract_host_name(embed_url)
            options.append({
                "title": f"[مشاهدة] - {host_name} ({s_label})",
                "action": "watch",
                "watch_url": embed_url,
                "server": host_name,
                "host": host_name,
                "server_name": s_label,
                "quality": details["quality"] or "HD",
                "size": "",
            })

        details["options"] = options

    except Exception as e:
        write_log(f"Kirmalk get_movie_details error: {e}")

    write_log(f"Kirmalk loaded {len(details['options'])} options for: {details['title']}")
    return details


def get_video_stream_url(watch_url):
    """Resolve streaming URL via LiteUrlParser."""
    write_log(f"Kirmalk resolving stream URL: {watch_url}")
    if not watch_url:
        return None

    try:
        parser = LiteUrlParser(session=session)
        res = parser.resolve(watch_url, referer=f"{BASE_URL}/")
        if res:
            return res
    except Exception as e:
        write_log(f"Kirmalk get_video_stream_url error: {e}")

    return None


def get_direct_file_url(download_url):
    return get_video_stream_url(download_url)


def get_search_url(query):
    if not query:
        return ""
    return f"{BASE_URL}/search.php?keywords={urllib.parse.quote(str(query).strip())}"


def search(query):
    """Search Kirmalk for movies and series."""
    write_log(f"Kirmalk searching for: {query}")
    if not query:
        return []
    return get_items_list(get_search_url(query))
