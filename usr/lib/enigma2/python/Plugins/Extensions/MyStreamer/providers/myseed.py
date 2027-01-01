import re
import urllib.parse
import base64
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://myseed.sbs"
ALT_BASE_URL = "https://myseed.sbs/"

session = requests.Session()
adapter = requests.adapters.HTTPAdapter(
    pool_connections=10, pool_maxsize=10, max_retries=3)
session.mount("http://", adapter)
session.mount("https://", adapter)


def get_headers():
    return {
        "User-Agent": get_current_user_agent(),
        "Referer": f"{BASE_URL}/",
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


def _decode_b64_url(encoded_val):
    """Safely decode base64 string from /vid/?id=... or /l/..."""
    if not encoded_val:
        return ""
    try:
        val = encoded_val.strip()
        # Add padding if needed
        val += "=" * (-len(val) % 4)
        decoded = base64.b64decode(val).decode("utf-8", "ignore")
        if decoded.startswith("http://") or decoded.startswith("https://"):
            return decoded
        # Try urlsafe base64
        decoded = base64.urlsafe_b64decode(val).decode("utf-8", "ignore")
        if decoded.startswith("http://") or decoded.startswith("https://"):
            return decoded
    except Exception as e:
        write_log(f"MySeed _decode_b64_url error for '{encoded_val}': {e}")
    return ""


def clean_title(title):
    if not title:
        return ""
    t = str(title).strip()
    t = re.sub(
        r"[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]", " ", t)

    prefix_pat = r"^(?:(?:نسخ[ةه]\s+[^|]+\|\s*)|(?:مشاهدة\s+(?:و\s*تحميل\s+)?)?|(?:تحميل\s+)?)?(?:فيلم|فلم|مسلسل|انمي|أنمي|برنامج|كرتون|سلسلة|عرض)\s+"
    changed = True
    while changed:
        before = t
        t = re.sub(prefix_pat, "", t, flags=re.I).strip()
        t = re.sub(r"^(?:مشاهدة\s+(?:و\s*تحميل\s+)?|تحميل\s+)",
                   "", t, flags=re.I).strip()
        t = re.sub(r"^نسخ[ةه]\s+[^|]+\|\s*", "", t, flags=re.I).strip()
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
        t = re.sub(r"[\s\-_\|\:]+$", "", t).strip()
        changed = (t != before)

    return t or title


CATEGORIES = [
    {
        "title": "أفلام أجنبية (Foreign Movies)",
        "url": f"{BASE_URL}/category/foreign-movies/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام نتفليكس (Netflix Movies)",
        "url": f"{BASE_URL}/category/netflix/netflix-movies/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام آسيوية (Asian Movies)",
        "url": f"{BASE_URL}/category/asian-movies/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام تركية (Turkish Movies)",
        "url": f"{BASE_URL}/category/turkish-movies/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام عربية (Arabic Movies)",
        "url": f"{BASE_URL}/category/arabic-movies/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام هندية (Indian Movies)",
        "url": f"{BASE_URL}/category/indian-movies/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام أنيميشن (Animation Movies)",
        "url": f"{BASE_URL}/category/animation-movies/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام كلاسيكية (Classic Movies)",
        "url": f"{BASE_URL}/category/افلام-كلاسيكيه/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام مدبلجة (Dubbed Movies)",
        "url": f"{BASE_URL}/category/dubbed-movies/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "مسلسلات أجنبية (Foreign Series)",
        "url": f"{BASE_URL}/category/foreign-series/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات نتفليكس (Netflix Series)",
        "url": f"{BASE_URL}/category/netflix/netflix-series/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات تركية (Turkish Series)",
        "url": f"{BASE_URL}/category/turkish-series/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات عربية (Arabic Series)",
        "url": f"{BASE_URL}/category/arabic-series/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات مصرية (Egyptian Series)",
        "url": f"{BASE_URL}/category/مسلسلات-مصريه/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات كورية (Korean Series)",
        "url": f"{BASE_URL}/category/مسلسلات-كوريه/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات هندية (Indian Series)",
        "url": f"{BASE_URL}/category/مسلسلات-هندية/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات مدبلجة (Dubbed Series)",
        "url": f"{BASE_URL}/category/dubbed-series/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات كرتون (Cartoon Series)",
        "url": f"{BASE_URL}/category/cartoon-series/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات رمضان 2026 (Ramadan 2026)",
        "url": f"{BASE_URL}/category/مسلسلات-رمضان/ramadan-series-2026/",
        "type": "series",
        "logo": "cat_tvshow_logo.png",
    },
    {
        "title": "مسلسلات رمضان 2025 (Ramadan 2025)",
        "url": f"{BASE_URL}/category/مسلسلات-رمضان/ramadan-series-2025/",
        "type": "series",
        "logo": "cat_tvshow_logo.png",
    },
    {
        "title": "المضاف حديثًا (Recently Added)",
        "url": f"{BASE_URL}/recently/",
        "type": "mixed",
        "logo": "cat_mix_logo.png",
    },
    {
        "title": "الأكثر مشاهدة (Trend)",
        "url": f"{BASE_URL}/trend/",
        "type": "mixed",
        "logo": "cat_mix_logo.png",
    },
    {
        "title": "عروض مصارعة (WWE Shows)",
        "url": f"{BASE_URL}/category/wwe-shows/",
        "type": "mixed",
        "logo": "cat_tvshow_logo.png",
    },
]


def get_categories():
    return CATEGORIES


def get_items_list(url):
    write_log(f"MySeed fetching items: {url}")
    items = []
    try:
        response = session.get(url, headers=get_headers(), timeout=12)
        if response.status_code != 200:
            write_log(f"MySeed fetch failed: HTTP {response.status_code}")
            return items

        soup = BeautifulSoup(response.text, "html.parser")
        blocks = soup.find_all("a", class_="movie__block")
        if not blocks:
            blocks = soup.find_all(class_="movie__block")

        for b in blocks:
            item_url = b.get("href")
            if not item_url and b.name != "a":
                a_tag = b.find("a", href=True)
                if a_tag:
                    item_url = a_tag["href"]
            if not item_url:
                continue

            raw_title = b.get("title") or ""
            if not raw_title:
                h3 = b.find("h3")
                if h3:
                    raw_title = h3.get_text(strip=True)
            if not raw_title:
                raw_title = b.get_text(" ", strip=True)

            cleaned = clean_title(raw_title)

            # Poster
            poster = ""
            img = b.find("img")
            if img:
                poster = img.get(
                    "data-src") or img.get("data-lazy-src") or img.get("src") or ""
            poster = _absolute_url(poster)

            # Rating
            rating = ""
            r_el = b.find(class_="post__ratings")
            if r_el:
                r_txt = r_el.get_text(strip=True)
                m_r = re.search(r"(\d+(?:\.\d+)?)", r_txt)
                if m_r:
                    rating = m_r.group(1)

            # Quality
            quality = ""
            q_el = b.find(class_="__quality")
            if q_el:
                quality = q_el.get_text(strip=True)

            # Genre
            genre = ""
            g_el = b.find(class_="__genre")
            if g_el:
                genre = g_el.get_text(strip=True)

            # Story / Plot preview
            plot = ""
            p_el = b.find(class_="post__info")
            if p_el:
                p_tag = p_el.find("p")
                if p_tag:
                    plot = p_tag.get_text(strip=True)

            # Detect item type (movie vs series)
            item_type = "movie"
            check_str = f"{raw_title} {item_url}".lower()
            if any(k in check_str for k in ("مسلسل", "/series/", "series-", "season-", "-s1-", "-s2-", "-s3-", "-s4-", "eps")):
                item_type = "series"

            items.append({
                "title": cleaned,
                "original_title": raw_title,
                "url": item_url,
                "poster": poster,
                "rating": rating or "N/A",
                "quality": quality,
                "year": "",
                "genre": genre,
                "plot": plot,
                "type": item_type,
            })

        # Pagination
        current_page = 1
        m_page = re.search(r"/page/(\d+)/?", url)
        if m_page:
            current_page = int(m_page.group(1))

        next_page_url = None
        # Check standard WP page links
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if f"/page/{current_page + 1}/" in href:
                next_page_url = href
                break

        if not next_page_url:
            # Check next link element
            next_a = soup.select_one(
                ".page-numbers.next, .pagination .next, a.next")
            if next_a and next_a.get("href"):
                next_page_url = next_a["href"]

        if next_page_url:
            items.append({
                "title": f"Next Page >> ({current_page + 1})",
                "original_title": "Next Page",
                "url": next_page_url,
                "poster": "",
                "rating": "",
                "quality": "",
                "type": "pagination",
            })

    except Exception as e:
        write_log(f"MySeed get_items_list error: {e}")

    write_log(f"MySeed loaded {len(items)} items for {url}")
    return items


def get_series_episodes(series_url):
    write_log(f"MySeed fetching series episodes: {series_url}")
    episodes = []
    try:
        response = session.get(series_url, headers=get_headers(), timeout=12)
        if response.status_code != 200:
            return episodes

        soup = BeautifulSoup(response.text, "html.parser")

        # Episode container in MySeed
        ep_container = soup.find(class_=lambda c: c and "episodes__" in str(c))
        ep_links = []
        if ep_container:
            ep_links = ep_container.find_all("a", href=True)
        else:
            ep_links = [
                a for a in soup.find_all("a", href=True)
                if any(w in a.get_text() for w in ("الحلقة", "حلقة")) or re.search(r"-eps?\d+", a["href"])
            ]

        # Extract series title from h1 or breadcrumb
        series_title = ""
        h1 = soup.find("h1")
        if h1:
            series_title = clean_title(h1.get_text(strip=True))

        # Poster
        poster = ""
        poster_el = soup.select_one(".poster__single img, .post__image img")
        if poster_el:
            poster = poster_el.get("data-src") or poster_el.get("src") or ""
        poster = _absolute_url(poster)

        seen_urls = set()
        raw_episodes = []

        for a in ep_links:
            href = a["href"]
            if href in seen_urls:
                continue
            seen_urls.add(href)

            ep_text = a.get_text(" ", strip=True)
            # Find episode number
            m_num = re.search(r"(?:الحلقة|حلقة|eps?)\s*(\d+)",
                              f"{ep_text} {href}", re.I)
            ep_num = int(m_num.group(1)) if m_num else 0

            title = f"Episode {ep_num}" if ep_num else ep_text
            raw_episodes.append({
                "title": title,
                "original_title": ep_text,
                "url": href,
                "poster": poster,
                "series_title": series_title,
                "series_poster": poster,
                "ep_num": ep_num,
                "type": "episode",
            })

        # Sort ascending by episode number
        raw_episodes.sort(
            key=lambda x: x["ep_num"] if x["ep_num"] > 0 else 9999)
        episodes = raw_episodes

    except Exception as e:
        write_log(f"MySeed get_series_episodes error: {e}")

    write_log(f"MySeed loaded {len(episodes)} episodes for {series_url}")
    return episodes


def get_movie_details(url):
    write_log(f"MySeed fetching details: {url}")
    details = {
        "title": "",
        "original_title": "",
        "url": url,
        "poster": "",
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
        details["original_title"] = raw_title
        details["title"] = clean_title(raw_title)

        # Poster
        poster_el = soup.select_one(".poster__single img, .post__image img")
        if poster_el:
            details["poster"] = _absolute_url(
                poster_el.get("data-src") or poster_el.get("src") or ""
            )

        # Plot / Story
        story_el = soup.select_one(
            ".post__story, .single__contents .post__story p")
        if story_el:
            details["plot"] = story_el.get_text(strip=True)

        # Metadata from .info__area
        meta_items = []
        info_area = soup.find(class_="info__area")
        if info_area:
            for li in info_area.find_all("li"):
                txt = li.get_text(" ", strip=True)
                if "سنة العرض" in txt or "السنة" in txt:
                    m_y = re.search(r"(\d{4})", txt)
                    if m_y:
                        details["year"] = m_y.group(1)
                elif "جودة العرض" in txt or "الجودة" in txt:
                    q = txt.replace("جودة العرض :", "").replace(
                        "الجودة", "").strip()
                    if q:
                        details["quality"] = q
                elif "نوع العرض" in txt:
                    g = txt.replace("نوع العرض :", "").strip()
                    if g:
                        details["genre"] = g
                if txt and not any(k in txt for k in ("المشاهدة العائلية", "تاريخ الاضافة")):
                    meta_items.append(txt)

        if meta_items:
            details["meta"] = " | ".join(meta_items)

        # Rating
        r_el = soup.find(class_="post__ratings") or soup.find(
            class_="rating-average")
        if r_el:
            m_r = re.search(r"(\d+(?:\.\d+)?)", r_el.get_text(strip=True))
            if m_r:
                details["rating"] = m_r.group(1)

        # Options: Watch servers & Download servers
        options = []
        seen_keys = set()

        # 1. Watch servers
        watch_btn = soup.find("a", class_="watch__btn")
        watch_page_url = watch_btn["href"] if watch_btn else url.rstrip(
            "/") + "/watch/"

        try:
            r_w = session.get(watch_page_url, headers=dict(
                get_headers(), Referer=url), timeout=10)
            if r_w.status_code == 200:
                soup_w = BeautifulSoup(r_w.text, "html.parser")
                server_tags = soup_w.find_all(attrs={"data-link": True})
                for s in server_tags:
                    raw_link = s.get("data-link", "")
                    qu = s.get("data-qu", "")
                    s_name = s.get("data-server-name",
                                   "") or s.get_text(strip=True)

                    embed_url = raw_link
                    if "vid/?id=" in raw_link:
                        qs = urllib.parse.parse_qs(
                            urllib.parse.urlparse(raw_link).query)
                        if "id" in qs:
                            dec = _decode_b64_url(qs["id"][0])
                            if dec:
                                embed_url = dec

                    if not embed_url or not embed_url.startswith("http"):
                        continue

                    # Server host name
                    host_domain = urllib.parse.urlparse(
                        embed_url).netloc.replace("www.", "")
                    host_label = host_domain.split(".")[0].capitalize()

                    qu_label = f"[{qu}p]" if qu else ""
                    opt_title = f"[مشاهدة] {qu_label} - {s_name} ({host_label})".strip(
                    )

                    key = f"watch_{embed_url}"
                    if key not in seen_keys:
                        seen_keys.add(key)
                        options.append({
                            "title": opt_title,
                            "action": "watch",
                            "watch_url": embed_url,
                            "server": host_label,
                            "host": host_label,
                            "quality": qu_label or s_name,
                            "server_name": s_name,
                            "size": f"{qu}p" if qu else "HD",
                        })
        except Exception as e_w:
            write_log(f"MySeed watch fetch error: {e_w}")

        # 2. Download servers
        dl_btn = soup.find("a", class_="download__btn")
        dl_page_url = dl_btn["href"] if dl_btn else url.rstrip(
            "/") + "/download/"

        try:
            r_dl = session.get(dl_page_url, headers=dict(
                get_headers(), Referer=url), timeout=10)
            if r_dl.status_code == 200:
                soup_dl = BeautifulSoup(r_dl.text, "html.parser")
                dl_items = soup_dl.find_all("a", href=True)
                for a in dl_items:
                    href = a["href"]
                    if "/l/" not in href and "download" not in href:
                        continue
                    if href.endswith("/download/"):
                        continue

                    dl_url = href
                    if "/l/" in href:
                        b64_part = href.split(
                            "/l/", 1)[1].split("?")[0].split("/")[0]
                        dec = _decode_b64_url(b64_part)
                        if dec:
                            dl_url = dec

                    if not dl_url or not dl_url.startswith("http") or dl_url == dl_page_url:
                        continue

                    host_domain = urllib.parse.urlparse(
                        dl_url).netloc.replace("www.", "")
                    host_label = host_domain.split(".")[0].capitalize()

                    raw_txt = a.get_text(" ", strip=True)
                    m_qu = re.search(
                        r"(1080p|720p|480p|2160p|4k)", raw_txt, re.I)
                    qu_str = m_qu.group(1).lower() if m_qu else ""

                    qu_label = f"[{qu_str}]" if qu_str else ""
                    opt_title = f"[تحميل] {qu_label} - {host_label}".strip()

                    key = f"dl_{dl_url}"
                    if key not in seen_keys:
                        seen_keys.add(key)
                        options.append({
                            "title": opt_title,
                            "action": "download",
                            "download_url": dl_url,
                            "server": host_label,
                            "host": host_label,
                            "quality": qu_str or host_label,
                            "size": f"{qu_str}p" if qu_str else "HD",
                        })
        except Exception as e_dl:
            write_log(f"MySeed dl fetch error: {e_dl}")

        details["options"] = options

    except Exception as e:
        write_log(f"MySeed get_movie_details error: {e}")

    write_log(
        f"MySeed loaded {len(details.get('options', []))} options for {url}")
    return details


def get_video_stream_url(watch_url):
    write_log(f"MySeed resolving video stream: {watch_url}")
    parser = LiteUrlParser()
    return parser.resolve(watch_url)


def get_direct_file_url(download_url):
    write_log(f"MySeed resolving direct file: {download_url}")
    parser = LiteUrlParser()
    res = parser.resolve(download_url)
    if isinstance(res, dict):
        return res.get("stream_url")
    return res or download_url


def get_search_url(query):
    if not query:
        return ""
    return f"{BASE_URL}/find/?word={urllib.parse.quote(str(query).strip())}"


def search(query):
    url = get_search_url(query)
    return get_items_list(url) if url else []
