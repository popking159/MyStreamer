import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://1xb.txcima.com"

session = requests.Session()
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
    return {
        "User-Agent": get_current_user_agent(),
        "Referer": referer or f"{BASE_URL}/",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "ar,en-US;q=0.7,en;q=0.3",
    }


def _absolute_url(url, base=None):
    if not url:
        return ""
    target_base = base or BASE_URL
    if url.startswith("//"):
        return "https:" + url
    if url.startswith("/"):
        return urllib.parse.urljoin(f"{target_base.rstrip('/')}/", url)
    return url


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
        "title": "الرئيسية (Home)",
        "url": f"{BASE_URL}/",
        "type": "mixed",
        "logo": "cat_mix_logo.png",
    },
    {
        "title": "افلام اجنبي (Foreign Movies)",
        "url": f"{BASE_URL}/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%ac%d9%86%d8%a8%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام عربي (Arabic Movies)",
        "url": f"{BASE_URL}/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%b9%d8%b1%d8%a8%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام اسيوي (Asian Movies)",
        "url": f"{BASE_URL}/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%b3%d9%8a%d9%88%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام تركي (Turkish Movies)",
        "url": f"{BASE_URL}/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%aa%d8%b1%d9%83%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام هندي (Indian Movies)",
        "url": f"{BASE_URL}/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d9%87%d9%86%d8%af%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام انمي (Anime Movies)",
        "url": f"{BASE_URL}/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d9%86%d9%85%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام مدبلجة (Dubbed Movies)",
        "url": f"{BASE_URL}/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d9%85%d8%af%d8%a8%d9%84%d8%ac%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "مسلسلات اجنبي (Foreign Series)",
        "url": f"{BASE_URL}/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a7%d8%ac%d9%86%d8%a8%d9%8a/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "احدث المسلسلات المضافة (Latest Series)",
        "url": f"{BASE_URL}/series/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "احدث الحلقات المضافة (Latest Episodes)",
        "url": f"{BASE_URL}/episodes/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات تركي (Turkish Series)",
        "url": f"{BASE_URL}/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%aa%d8%b1%d9%83%d9%8a/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات اسيوي (Asian Series)",
        "url": f"{BASE_URL}/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a7%d8%b3%d9%8a%d9%88%d9%8a/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات انمي (Anime Series)",
        "url": f"{BASE_URL}/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a7%d9%86%d9%85%d9%8a/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "برامج تلفزيونية (TV Shows)",
        "url": f"{BASE_URL}/%d8%a8%d8%b1%d8%a7%d9%85%d8%ac-%d8%aa%d9%84%d9%81%d8%b2%d9%8a%d9%88%d9%86%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_tvshow_logo.png",
    },
    {
        "title": "احدث الانميات المضافة (Latest Anime)",
        "url": f"{BASE_URL}/anime/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
]


_CACHED_GENRE_CATS = None


def _fetch_homepage_genres():
    global BASE_URL, _CACHED_GENRE_CATS
    if _CACHED_GENRE_CATS is not None:
        return list(_CACHED_GENRE_CATS)

    genres = []
    try:
        resp = session.get(f"{BASE_URL}/", headers=get_headers(), timeout=10)
        if resp.status_code == 200:
            if resp.url and resp.url.startswith(("http://", "https://")):
                live_origin = _get_origin(resp.url)
                if live_origin and "txcima" in live_origin.lower():
                    BASE_URL = live_origin
            soup = BeautifulSoup(resp.text, "html.parser")
            seen = set()
            genre_dd = soup.select_one('.HomeFilter .DropDownButton[data-tax="genre"]')
            if genre_dd:
                for a in genre_dd.select("ul.DropDownList li a[href]"):
                    href = _absolute_url(a["href"].strip(), BASE_URL)
                    name = re.sub(r"\s+", " ", a.get_text(" ", strip=True)).strip()
                    if not href or href == "#" or "/genre/" not in href or not name:
                        continue
                    if href in seen:
                        continue
                    seen.add(href)
                    genres.append({
                        "title": f"تصنيف: {name}",
                        "url": href,
                        "type": "mixed",
                        "logo": "cat_mix_logo.png",
                    })
    except Exception as e:
        write_log(f"TxCima _fetch_homepage_genres error: {e}")

    if genres:
        _CACHED_GENRE_CATS = genres
    return list(genres)


def get_categories():
    cats = list(CATEGORIES)
    cats.extend(_fetch_homepage_genres())
    return cats


def get_items_list(url):
    write_log(f"TxCima fetching items: {url}")
    items = []
    try:
        response = session.get(url, headers=get_headers(), timeout=12)
        if response.status_code != 200:
            write_log(f"TxCima fetch failed: HTTP {response.status_code}")
            return items

        soup = BeautifulSoup(response.text, "html.parser")

        # Cards can be in .SMallBloca, .slider-item, or .CimaclubBlocks div
        blocks = soup.find_all(class_="SMallBloca")
        if not blocks:
            blocks = soup.find_all(class_="slider-item")
        if not blocks:
            blocks = soup.select(
                ".CimaclubBlocks > div, #FilteringBlocks > div")

        for b in blocks:
            a_tag = b.find("a", href=True) if b.name != "a" else b
            if not a_tag:
                continue

            item_url = a_tag["href"]
            if not item_url or item_url.startswith("#"):
                continue

            # Title
            raw_title = ""
            h2 = b.find(["h2", "h3", "h1"])
            if h2:
                raw_title = h2.get_text(strip=True)
            if not raw_title:
                raw_title = a_tag.get(
                    "title") or a_tag.get_text(" ", strip=True)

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
            r_el = b.find(class_="IMDBRS") or b.find(class_="IMDB")
            if r_el:
                span = r_el.find("span")
                if span:
                    rating = span.get_text(strip=True)
                else:
                    m_r = re.search(r"(\d+(?:\.\d+)?)",
                                    r_el.get_text(strip=True))
                    if m_r:
                        rating = m_r.group(1)

            # Quality
            quality = ""
            m_q = re.search(
                r"(1080p|720p|480p|2160p|4k|bluray|web-dl|hd)", raw_title, re.I)
            if m_q:
                quality = m_q.group(1).upper()

            # Genre / Category
            genre = ""
            cat_el = b.find(class_="CategoryItem") or b.find(class_="category")
            if cat_el:
                genre = cat_el.get_text(strip=True)

            # Type
            item_type = "movie"
            check_str = f"{raw_title} {item_url}".lower()
            if any(k in check_str for k in ("مسلسل", "/series/", "series-", "/episodes/", "الموسم", "حلقة")):
                item_type = "series"

            items.append({
                "title": cleaned,
                "original_title": raw_title,
                "url": item_url,
                "poster": poster,
                "rating": rating or "N/A",
                "quality": quality,
                "genre": genre,
                "type": item_type,
            })

        # Pagination
        current_page = 1
        m_page = re.search(r"[?&]page=(\d+)", url)
        if m_page:
            current_page = int(m_page.group(1))

        next_page_url = None
        next_a = soup.select_one(
            "a.next.page-numbers, .page-numbers a.next, a.next")
        if next_a and next_a.get("href"):
            next_page_url = next_a["href"]

        if not next_page_url:
            # Check for page links matching current_page + 1
            for a in soup.find_all("a", href=True):
                if f"page={current_page + 1}" in a["href"] or f"/page/{current_page + 1}/" in a["href"]:
                    next_page_url = a["href"]
                    break

        if next_page_url:
            items.append({
                "title": f"Next Page >> ({current_page + 1})",
                "original_title": "Next Page",
                "url": _absolute_url(next_page_url),
                "poster": "",
                "rating": "",
                "quality": "",
                "type": "pagination",
            })

    except Exception as e:
        write_log(f"TxCima get_items_list error: {e}")

    write_log(f"TxCima loaded {len(items)} items for {url}")
    return items


def get_series_episodes(series_url):
    write_log(f"TxCima fetching series episodes: {series_url}")
    episodes = []
    try:
        response = session.get(series_url, headers=get_headers(), timeout=12)
        if response.status_code != 200:
            return episodes

        soup = BeautifulSoup(response.text, "html.parser")

        # Series Title
        series_title = ""
        h1 = soup.select_one(
            ".StageRight h1, .singlstart h1, .SingleContain h1")
        if h1:
            span = h1.find("span")
            raw_t = span.get_text(
                strip=True) if span else h1.get_text(strip=True)
            series_title = clean_title(raw_t)
        if not series_title:
            bread = soup.select(".BreadcrumbsFilters li, .Breadcrumbs li")
            if bread:
                series_title = clean_title(bread[-1].get_text(strip=True))

        # Poster
        poster = ""
        bg_el = soup.find(class_="BG")
        if bg_el and bg_el.get("data-bg"):
            poster = bg_el["data-bg"]
        if not poster:
            img = soup.find("img")
            if img:
                poster = img.get("data-src") or img.get("src") or ""
        poster = _absolute_url(poster)

        # Look for episode links
        seen_urls = set()
        raw_episodes = []

        # Find episode links: <a class="Hoverable" href="..." title="..."><em>9</em><span>حلقة</span></a>
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if href in seen_urls or href == series_url:
                continue

            txt = a.get_text(" ", strip=True)
            a_title = a.get("title") or ""
            comb = f"{txt} {a_title} {href}"

            m_num = None
            em = a.find("em")
            if em and em.get_text(strip=True).isdigit():
                m_num = int(em.get_text(strip=True))
            else:
                match = re.search(r"(?:الحلقة|حلقة)\s*(\d+)", comb, re.I)
                if match:
                    m_num = int(match.group(1))

            if m_num is not None:
                seen_urls.add(href)
                raw_episodes.append({
                    "title": f"Episode {m_num}",
                    "original_title": a_title or txt,
                    "url": _absolute_url(href),
                    "poster": poster,
                    "series_title": series_title,
                    "series_poster": poster,
                    "ep_num": m_num,
                    "type": "episode",
                })

        # Sort ascending by episode number
        raw_episodes.sort(
            key=lambda x: x["ep_num"] if x["ep_num"] > 0 else 9999)
        episodes = raw_episodes

    except Exception as e:
        write_log(f"TxCima get_series_episodes error: {e}")

    write_log(f"TxCima loaded {len(episodes)} episodes for {series_url}")
    return episodes


def get_movie_details(url):
    write_log(f"TxCima fetching details: {url}")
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
        h1 = soup.select_one(
            ".StageRight h1, .singlstart h1, .SingleContain h1")
        if h1:
            span = h1.find("span")
            raw_title = span.get_text(
                strip=True) if span else h1.get_text(" ", strip=True)
        if not raw_title:
            bread = soup.select(".BreadcrumbsFilters li, .Breadcrumbs li")
            if bread:
                raw_title = bread[-1].get_text(strip=True)
        if not raw_title:
            h1_any = soup.find("h1")
            if h1_any:
                raw_title = h1_any.get_text(" ", strip=True)

        details["original_title"] = raw_title
        details["title"] = clean_title(raw_title)

        # Poster & Backdrop
        bg = soup.find(class_="BG")
        if bg and bg.get("data-bg"):
            details["backdrop"] = _absolute_url(bg["data-bg"])
            details["poster"] = details["backdrop"]

        if not details["poster"]:
            img = soup.find("img")
            if img:
                details["poster"] = _absolute_url(
                    img.get("data-src") or img.get("src") or "")

        # Plot / Description
        desc = soup.find(class_="Description")
        if desc:
            p_text = desc.get_text(" ", strip=True)
            p_text = re.sub(r"^(?:القصه|القصة)\s*:\s*", "", p_text).strip()
            details["plot"] = p_text

        # Terms: Quality, Year, Duration
        meta_items = []
        terms = soup.find(class_="SingleContentTerms")
        if terms:
            for li in terms.find_all("li"):
                txt = li.get_text(" ", strip=True)
                if "سنة الإنتاج" in txt:
                    m_y = re.search(r"(\d{4})", txt)
                    if m_y:
                        details["year"] = m_y.group(1)
                elif "بجودة" in txt:
                    details["quality"] = txt.replace("بجودة", "").strip()
                elif "مدة العرض" in txt:
                    meta_items.append(txt)

        # Rating
        r_el = soup.select_one(".StageRight strong em, .IMDBRS span")
        if r_el:
            m_r = re.search(r"(\d+(?:\.\d+)?)", r_el.get_text(strip=True))
            if m_r:
                details["rating"] = m_r.group(1)

        # Genres
        genres = []
        clr = soup.select_one(".StageRight .clr")
        if clr:
            for a in clr.find_all("a", href=True):
                if "/genre/" in a["href"]:
                    genres.append(a.get_text(strip=True))
        if genres:
            details["genre"] = " / ".join(genres)
            meta_items.append(details["genre"])

        if meta_items:
            details["meta"] = " | ".join(meta_items)

        # Servers: Check Watch Page
        options = []
        seen_keys = set()

        watch_btn = soup.find("a", class_="WatchButton")
        watch_page_url = watch_btn["href"] if watch_btn else url.rstrip(
            "/") + "/watch/"

        try:
            r_w = session.get(watch_page_url, headers=dict(
                get_headers(), Referer=url), timeout=10)
            if r_w.status_code == 200:
                soup_w = BeautifulSoup(r_w.text, "html.parser")

                # 1. Watch servers: li[data-url]
                for li in soup_w.find_all("li", attrs={"data-url": True}):
                    raw_link = _absolute_url(li["data-url"].strip())
                    if not raw_link or not raw_link.startswith("http"):
                        continue

                    s_name = li.get_text(strip=True) or "سيرفر"
                    host_domain = urllib.parse.urlparse(
                        raw_link).netloc.replace("www.", "")
                    host_label = host_domain.split(".")[0].capitalize()

                    opt_title = f"[مشاهدة] - {host_label} ({s_name})"
                    key = f"watch_{raw_link}"
                    if key not in seen_keys:
                        seen_keys.add(key)
                        options.append({
                            "title": opt_title,
                            "action": "watch",
                            "watch_url": raw_link,
                            "server": host_label,
                            "host": host_label,
                            "server_name": s_name,
                            "quality": s_name,
                            "size": details.get("quality") or "HD",
                        })

                # Iframes in watch page
                for ifr in soup_w.find_all("iframe", src=True):
                    src = _absolute_url(ifr["src"].strip())
                    if not src or not src.startswith("http") or f"watch_{src}" in seen_keys:
                        continue
                    host_domain = urllib.parse.urlparse(
                        src).netloc.replace("www.", "")
                    host_label = host_domain.split(".")[0].capitalize()
                    seen_keys.add(f"watch_{src}")
                    options.append({
                        "title": f"[مشاهدة] - {host_label} (مشغل مدمج)",
                        "action": "watch",
                        "watch_url": src,
                        "server": host_label,
                        "host": host_label,
                        "server_name": "مشغل مدمج",
                        "quality": "مشغل مدمج",
                        "size": details.get("quality") or "HD",
                    })

                # 2. Download servers: li.Hoverable a[href] (where not internal)
                for li in soup_w.find_all("li", class_="Hoverable"):
                    a = li.find("a", href=True)
                    if not a:
                        continue
                    href = _absolute_url(a["href"].strip())
                    if not href or not href.startswith("http") or href == watch_page_url or "BackToPost" in str(a.get("class", [])):
                        continue
                    if f"{BASE_URL}/" in href and "/watch/" in href:
                        continue

                    raw_txt = li.get_text(" ", strip=True)
                    host_domain = urllib.parse.urlparse(
                        href).netloc.replace("www.", "")
                    host_label = host_domain.split(".")[0].capitalize()

                    opt_title = f"[تحميل] - {host_label} ({raw_txt[:25]})".strip()
                    key = f"dl_{href}"
                    if key not in seen_keys:
                        seen_keys.add(key)
                        options.append({
                            "title": opt_title,
                            "action": "download",
                            "download_url": href,
                            "server": host_label,
                            "host": host_label,
                            "server_name": raw_txt[:25].strip(),
                            "quality": host_label,
                            "size": details.get("quality") or "HD",
                        })

        except Exception as e_w:
            write_log(f"TxCima watch fetch error: {e_w}")

        details["options"] = options

    except Exception as e:
        write_log(f"TxCima get_movie_details error: {e}")

    write_log(
        f"TxCima loaded {len(details.get('options', []))} options for {url}")
    return details


def get_video_stream_url(watch_url):
    write_log(f"TxCima resolving video stream: {watch_url}")
    parser = LiteUrlParser(session=session)
    return parser.resolve(watch_url)


def get_direct_file_url(download_url):
    write_log(f"TxCima resolving direct file: {download_url}")
    parser = LiteUrlParser(session=session)
    res = parser.resolve(download_url)
    if isinstance(res, dict):
        return res.get("stream_url")
    return res or download_url


def get_search_url(query):
    if not query:
        return ""
    return f"{BASE_URL}/?s={urllib.parse.quote(str(query).strip())}"


def search(query):
    url = get_search_url(query)
    return get_items_list(url) if url else []
