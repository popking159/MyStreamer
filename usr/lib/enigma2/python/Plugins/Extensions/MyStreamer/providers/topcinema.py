import re
import urllib.parse
from bs4 import BeautifulSoup
import requests
import urllib3

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

# Suppress insecure SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

BASE_URL = "https://topcineema.guru"

session = requests.Session()
session.verify = False
adapter = requests.adapters.HTTPAdapter(
    pool_connections=10, pool_maxsize=10, max_retries=3)
session.mount("http://", adapter)
session.mount("https://", adapter)


def get_headers():
    return {
        "User-Agent": get_current_user_agent(),
        "Referer": f"{BASE_URL}/",
    }


def _absolute_url(url):
    if not url:
        return ""
    url = str(url).strip()
    url = re.sub(r"^https?://(?:www\.)?topcinema\.io/?", f"{BASE_URL}/", url)
    return urllib.parse.urljoin(f"{BASE_URL}/", url)


def _is_valid_poster_url(url):
    if not url or not isinstance(url, str):
        return False
    u = url.strip().lower()
    if not u or u.startswith("data:") or "javascript:" in u:
        return False
    if any(k in u for k in ("cover.jpg", "placeholder", "loading", "blank", "1x1.png", "spinner")):
        return False
    if not (u.startswith("http://") or u.startswith("https://") or u.startswith("/")):
        return False
    return True


def _extract_poster_url(element):
    if not element:
        return ""
    imgs = element.find_all("img") if hasattr(
        element, "find_all") else [element]
    for img in imgs:
        for attr in ("data-src", "data-lazy-src", "data-original", "data-url"):
            val = img.get(attr, "").strip()
            if _is_valid_poster_url(val):
                return _absolute_url(val)
        srcset = img.get("srcset", "").strip()
        if srcset:
            parts = [p.strip().split(" ")[0]
                     for p in srcset.split(",") if p.strip()]
            for p in reversed(parts):
                if _is_valid_poster_url(p):
                    return _absolute_url(p)
        src = img.get("src", "").strip()
        if _is_valid_poster_url(src):
            return _absolute_url(src)

    for tag in ([element] + (element.find_all(True) if hasattr(element, "find_all") else [])):
        style = tag.get("style", "") if hasattr(tag, "get") else ""
        if "background" in style and "url(" in style:
            m = re.search(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)", style, re.I)
            if m:
                val = m.group(1).strip()
                if _is_valid_poster_url(val):
                    return _absolute_url(val)

    if hasattr(element, "find"):
        og = element.find("meta", property="og:image")
        if og:
            val = og.get("content", "").strip()
            if _is_valid_poster_url(val):
                return _absolute_url(val)

    return ""


def clean_title(title):
    if not title:
        return ""
    t = str(title).strip()
    t = re.sub(
        r"[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]", " ", t)

    prefix_pat = r"^(?:(?:مشاهدة\s+(?:و\s*تحميل\s+)?)?|(?:تحميل\s+)?)?(?:فيلم|فلم|مسلسل|انمي|أنمي|برنامج|كرتون|سلسلة|عرض)\s+"
    changed = True
    while changed:
        before = t
        t = re.sub(prefix_pat, "", t, flags=re.I).strip()
        t = re.sub(r"^(?:مشاهدة\s+(?:و\s*تحميل\s+)?|تحميل\s+)",
                   "", t, flags=re.I).strip()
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
        "title": "الأفلام الرائجة (Trending Movies)",
        "url": f"{BASE_URL}/#trending",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "المضاف حديثا (Latest Added)",
        "url": f"{BASE_URL}/recent/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "الافلام (All Movies)",
        "url": f"{BASE_URL}/movies/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام اجنبي (Foreign Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%ac%d9%86%d8%a8%d9%8a-8/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام انمي (Anime Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d9%86%d9%85%d9%8a-2/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام اسيوي (Asian Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%b3%d9%8a%d9%88%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام نتفليكس (Netflix Movies)",
        "url": f"{BASE_URL}/netflix-movies/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "سلاسل الافلام (Movies Collections)",
        "url": f"{BASE_URL}/movies-collections/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "الاعلي تقييما IMDB (Top Rated Movies IMDB)",
        "url": f"{BASE_URL}/top-rating-imdb/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "مسلسلات اجنبي (Foreign Series)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a7%d8%ac%d9%86%d8%a8%d9%8a/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "احدث الحلقات اجنبي (Latest Foreign Episodes)",
        "url": f"{BASE_URL}/category/%D9%85%D8%B3%D9%84%D8%B3%D9%84%D8%A7%D8%AA-%D8%A7%D8%AC%D9%86%D8%A8%D9%8A/?key=episodes",
        "type": "episode",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "اجنبي نتفليكس (Netflix Foreign Series)",
        "url": f"{BASE_URL}/netflix-series/?cat=7",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "المسلسلات الاعلي تقييما IMDB (Top Rated Series IMDB)",
        "url": f"{BASE_URL}/top-rating-imdb-series/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "القسم الاسيوي (Asian Series)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a7%d8%b3%d9%8a%d9%88%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "احدث الحلقات اسيوي (Latest Asian Episodes)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a7%d8%b3%d9%8a%d9%88%d9%8a%d8%a9/?key=episodes",
        "type": "episode",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "اسيوي نتفلكس (Netflix Asian Series)",
        "url": f"{BASE_URL}/netflix-series/?cat=9",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "الانمي (Anime Series)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a7%d9%86%d9%85%d9%8a/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "احدث الحلقات انمي (Latest Anime Episodes)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a7%d9%86%d9%85%d9%8a/?key=episodes",
        "type": "episode",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "انمي نتفلكس (Netflix Anime)",
        "url": f"{BASE_URL}/netflix-series/?cat=8",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
]

_cached_categories = None


def get_categories():
    global _cached_categories
    if _cached_categories:
        return _cached_categories

    cats = [
        {
            "title": "الأفلام الرائجة (Trending Movies)",
            "url": f"{BASE_URL}/#trending",
            "type": "movie",
            "logo": "cat_movies_logo.png",
        }
    ]
    seen = {f"{BASE_URL}/#trending", f"{BASE_URL}/"}

    try:
        write_log(f"TopCinema fetching dynamic categories from: {BASE_URL}")
        resp = session.get(BASE_URL, headers=get_headers(), timeout=10)
        if resp.status_code == 200:
            resp.encoding = "utf-8"
            soup = BeautifulSoup(resp.content, "html.parser")
            menu = soup.find("ul", id="main-menu")
            if menu:
                for a in menu.find_all("a", href=True):
                    href = a.get("href", "").strip()
                    if not href or href == "#" or href == "javascript:void(0)":
                        continue
                    url = _absolute_url(href)
                    title = a.get_text(strip=True)
                    if not title or title in ("الرئيسية", "اتصل بنا", "DMCA") or any(
                        k in url.lower() for k in ("dmca", "contact", "اتصل-بنا")
                    ):
                        continue
                    if url in seen:
                        continue
                    seen.add(url)

                    is_collection = "سلاسل" in title or "سلسلة" in title or "/movies-collections" in url or "/assemblies" in url
                    is_episode = "حلقة" in title or "الحلقات" in title or "episodes" in url
                    is_series = is_collection or "مسلسل" in title or "انمي" in title or "/series" in url or "/netflix-series" in url

                    if is_collection:
                        item_type = "series"
                        logo = "cat_series_logo.png"
                    elif is_episode:
                        item_type = "episode"
                        logo = "cat_series_logo.png"
                    elif is_series:
                        item_type = "series"
                        logo = "cat_series_logo.png"
                    else:
                        item_type = "movie"
                        logo = "cat_movies_logo.png"

                    cats.append({
                        "title": title,
                        "url": url,
                        "type": item_type,
                        "logo": logo,
                    })

                if len(cats) > 3:
                    write_log(
                        f"TopCinema dynamically extracted {len(cats)} categories from main-menu")
                    _cached_categories = cats
                    return _cached_categories
    except Exception as e:
        write_log(f"TopCinema error fetching categories: {e}")

    _cached_categories = CATEGORIES
    return _cached_categories


def _parse_item_blocks(soup, category_url=""):
    items = []
    seen_urls = set()

    blocks = soup.find_all("div", class_="Small--Box")
    if not blocks:
        blocks = soup.find_all("div", class_="Block--Item")

    for b in blocks:
        a_tag = b.find("a", href=True)
        if not a_tag or not a_tag.get("href"):
            continue

        href = _absolute_url(a_tag["href"])
        if href in seen_urls:
            continue
        seen_urls.add(href)

        raw_title = a_tag.get("title") or ""
        if not raw_title:
            t_el = b.find(class_="title")
            raw_title = t_el.get_text(
                strip=True) if t_el else a_tag.get_text(strip=True)
        if not raw_title:
            continue

        poster = _extract_poster_url(b)

        # Quality
        quality = "HD"
        ribbon = b.find("div", class_="ribbon")
        if ribbon:
            quality = ribbon.get_text(strip=True).upper()
        else:
            for li in b.select("ul.liList li"):
                txt = li.get_text(strip=True)
                if any(q in txt.upper() for q in ("1080P", "720P", "480P", "2160P", "4K", "BLURAY", "WEB-DL", "HDTC", "CAM")):
                    quality = txt
                    break

        # Rating
        rating = "N/A"
        r_el = b.find(class_="imdbRating")
        if r_el:
            r_m = re.search(r"(\d+(?:\.\d+)?)", r_el.get_text())
            if r_m:
                rating = r_m.group(1)

        # Year
        year_match = re.search(r"\b(19\d{2}|20\d{2})\b", raw_title)
        year = year_match.group(1) if year_match else ""

        # Type detection
        is_collection = (
            bool(b.find(class_="Collection"))
            or "/assemblies/" in href
            or "/movies-collections/" in category_url
            or "سلسلة" in raw_title
        )
        is_episode = (
            "key=episodes" in category_url
            or any(w in raw_title for w in ("حلقة", "الحلقة"))
            or bool(re.search(r"[-_](?:الحلقة|حلقة)[-_]\d+", href))
        )
        is_series_container = not is_episode and (
            is_collection
            or "/series/" in href
            or any(w in raw_title for w in ("مسلسل", "الموسم", "موسم"))
        )

        if is_episode:
            item_type = "episode"
            is_series = False
        elif is_series_container:
            item_type = "series"
            is_series = True
        else:
            item_type = "movie"
            is_series = False

        title = clean_title(raw_title)

        items.append({
            "title": title or raw_title,
            "raw_title": raw_title,
            "url": href,
            "poster": poster,
            "backdrop": poster,
            "type": item_type,
            "is_series": is_series,
            "year": year,
            "quality": quality,
            "rating": rating,
            "thumb_alt": title or raw_title,
        })

    return items


def get_items_list(category_url):
    items = []
    try:
        # Check if Trending requested via #trending or homepage
        if category_url.endswith("#trending") or category_url == f"{BASE_URL}/#trending":
            write_log("TopCinema fetching trending items from Slider--Outer")
            resp = session.get(BASE_URL, headers=get_headers(), timeout=12)
            if resp.status_code != 200:
                return items
            resp.encoding = "utf-8"
            soup = BeautifulSoup(resp.content, "html.parser")
            slider = soup.find("div", class_="Slider--Outer")
            if slider:
                for b in slider.find_all("div", class_="Block--Item"):
                    a_tag = b.find("a", href=True)
                    if not a_tag or not a_tag.get("href"):
                        continue
                    href = _absolute_url(a_tag["href"])
                    raw_title = a_tag.get(
                        "title") or a_tag.get_text(strip=True)
                    poster = _extract_poster_url(b)
                    ribbon = b.find("div", class_="ribbon")
                    quality = ribbon.get_text(
                        strip=True).upper() if ribbon else "HD"
                    year_match = re.search(r"\b(19\d{2}|20\d{2})\b", raw_title)
                    year = year_match.group(1) if year_match else ""
                    title = clean_title(raw_title)

                    items.append({
                        "title": title or raw_title,
                        "raw_title": raw_title,
                        "url": href,
                        "poster": poster,
                        "backdrop": poster,
                        "type": "movie",
                        "is_series": False,
                        "year": year,
                        "quality": quality,
                        "rating": "N/A",
                        "thumb_alt": title or raw_title,
                    })
                return items

        write_log(f"TopCinema fetching items: {category_url}")
        resp = session.get(category_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            write_log(f"TopCinema error: HTTP {resp.status_code}")
            return items

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")

        items = _parse_item_blocks(soup, category_url=category_url)

        # Pagination
        pag = soup.find("div", class_="paginate") or soup.find(
            class_=lambda c: c and "page-numbers" in str(c))
        if pag:
            active_li = pag.find("li", class_="active") or pag.find(
                class_=lambda c: c and "current" in str(c))

            # Previous page link
            prev_a = None
            if active_li:
                prev_li = active_li.find_previous_sibling("li")
                if prev_li:
                    prev_a = prev_li.find("a", href=True)
            if not prev_a:
                for a in pag.find_all("a", href=True):
                    txt = a.get_text(strip=True)
                    if "«" in txt or "prev" in a.get("class", []) or "السابق" in txt:
                        prev_a = a
                        break

            if prev_a and prev_a.get("href"):
                items.append({
                    "type": "pagination",
                    "direction": "prev",
                    "title": "« الصفحة السابقة",
                    "url": _absolute_url(prev_a["href"]),
                })

            # Next page link
            next_a = None
            if active_li:
                next_li = active_li.find_next_sibling("li")
                if next_li:
                    next_a = next_li.find("a", href=True)
            if not next_a:
                for a in pag.find_all("a", href=True):
                    txt = a.get_text(strip=True)
                    if "»" in txt or "next" in a.get("class", []) or "التالي" in txt:
                        next_a = a
                        break

            if next_a and next_a.get("href"):
                items.append({
                    "type": "pagination",
                    "direction": "next",
                    "title": "الصفحة التالية »",
                    "url": _absolute_url(next_a["href"]),
                })

    except Exception as e:
        write_log(f"TopCinema get_items_list error: {e}")

    return items


def get_series_episodes(series_url):
    episodes = []
    try:
        write_log(f"TopCinema fetching episodes: {series_url}")
        resp = session.get(series_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            return episodes

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")
        seen_urls = set()
        page_poster = _extract_poster_url(soup)

        is_collection = "/assemblies/" in series_url or "سلسلة" in series_url

        # 1. Check for individual episodes container (allepcont)
        allep = soup.find(class_="allepcont")
        if allep:
            a_tags = allep.find_all("a", href=True)
            if a_tags:
                for idx, a in enumerate(a_tags):
                    href = _absolute_url(a["href"])
                    if not href or href == series_url or href in seen_urls:
                        continue
                    seen_urls.add(href)

                    title_el = a.find(class_="title") or a.find(
                        ["h2", "h3", "h4", "span", "p"])
                    title = a.get("title") or (title_el.get_text(
                        strip=True) if title_el else a.get_text(" ", strip=True))

                    poster = _extract_poster_url(a) or page_poster

                    epnum = ""
                    ep_div = a.find(class_="epnum")
                    if ep_div:
                        m = re.search(r"(\d+)", ep_div.get_text())
                        if m:
                            epnum = m.group(1)
                    if not epnum and title:
                        m = re.search(r"(?:الحلقة|حلقة)\s*(\d+)", title)
                        if m:
                            epnum = m.group(1)
                    if not epnum:
                        epnum = str(idx + 1)

                    display_title = clean_title(title) or title

                    episodes.append({
                        "title": display_title,
                        "raw_title": title,
                        "url": href,
                        "poster": poster,
                        "backdrop": poster,
                        "episode_number": str(epnum),
                        "quality": "HD",
                        "rating": "N/A",
                        "type": "episode",
                        "is_series": False,
                    })
                return episodes

        # 2. Check for seasons container (allseasonss)
        allseas = soup.find("section", class_="allseasonss")
        if allseas:
            boxes = allseas.find_all("div", class_="Small--Box")
            if boxes:
                # If Movie Collection: each box is an individual movie in the collection
                if is_collection or any("فيلم" in ((b.find(class_="title") or b.find("a")).get_text() if (b.find(class_="title") or b.find("a")) else "") for b in boxes):
                    for idx, b in enumerate(boxes):
                        a_tag = b.find("a", href=True)
                        if not a_tag or not a_tag.get("href"):
                            continue
                        href = _absolute_url(a_tag["href"])
                        if href in seen_urls or href == series_url:
                            continue
                        seen_urls.add(href)

                        title_el = b.find(class_="title") or a_tag.find(
                            ["h2", "h3", "h4", "span", "p"])
                        raw_title = a_tag.get("title") or (title_el.get_text(
                            strip=True) if title_el else a_tag.get_text(" ", strip=True))
                        poster = _extract_poster_url(b) or page_poster
                        num_m = re.search(r"\b(\d+)\b", raw_title)
                        num = num_m.group(1) if num_m else str(idx + 1)
                        display_title = clean_title(raw_title) or raw_title
                        if not any(char.isdigit() for char in display_title) and str(num):
                            display_title = f"{display_title} {num}"

                        episodes.append({
                            "title": display_title,
                            "raw_title": raw_title,
                            "url": href,
                            "poster": poster,
                            "backdrop": poster,
                            "episode_number": str(num),
                            "quality": "HD",
                            "rating": "N/A",
                            "type": "movie",
                            "is_series": False,
                        })
                    return episodes

                # If only 1 season in allseasonss, auto-drill down directly to episodes
                if len(boxes) == 1:
                    single_season_url = _absolute_url(
                        boxes[0].find("a", href=True)["href"])
                    if single_season_url and single_season_url != series_url:
                        return get_series_episodes(single_season_url)

                # Multiple seasons container: list seasons so user can pick
                for idx, b in enumerate(boxes):
                    a_tag = b.find("a", href=True)
                    if not a_tag or not a_tag.get("href"):
                        continue
                    href = _absolute_url(a_tag["href"])
                    if href in seen_urls or href == series_url:
                        continue
                    seen_urls.add(href)

                    title_el = b.find(class_="title") or a_tag.find(
                        ["h2", "h3", "h4", "span", "p"])
                    raw_title = a_tag.get("title") or (title_el.get_text(
                        strip=True) if title_el else a_tag.get_text(" ", strip=True))
                    poster = _extract_poster_url(b) or page_poster

                    num = ""
                    ep_div = b.find(class_="epnum")
                    if ep_div:
                        m = re.search(r"(\d+)", ep_div.get_text())
                        if m:
                            num = m.group(1)
                    if not num:
                        num_m = re.search(
                            r"(?:الموسم|موسم)\s*(\d+)", raw_title)
                        num = num_m.group(1) if num_m else str(idx + 1)

                    display_title = clean_title(raw_title) or raw_title
                    if num and f"الموسم {num}" not in display_title and f"الموسم{num}" not in display_title:
                        display_title = f"{display_title} - الموسم {num}"

                    episodes.append({
                        "title": display_title,
                        "raw_title": raw_title,
                        "url": href,
                        "poster": poster,
                        "backdrop": poster,
                        "episode_number": str(num),
                        "quality": "HD",
                        "rating": "N/A",
                        "type": "series",
                        "is_series": True,
                    })
                return episodes

        # 3. Fallback: parse Small--Box items on page
        fallback_boxes = soup.find_all("div", class_="Small--Box")
        for idx, b in enumerate(fallback_boxes):
            a_tag = b.find("a", href=True)
            if not a_tag:
                continue
            href = _absolute_url(a_tag["href"])
            if href in seen_urls or href == series_url:
                continue
            seen_urls.add(href)

            title_el = b.find(class_="title") or a_tag.find(
                ["h2", "h3", "h4", "span", "p"])
            raw_title = a_tag.get("title") or (title_el.get_text(
                strip=True) if title_el else a_tag.get_text(" ", strip=True))
            poster = _extract_poster_url(b) or page_poster
            num_m = re.search(r"(?:الحلقة|حلقة)\s*(\d+)", raw_title)
            num = num_m.group(1) if num_m else str(idx + 1)
            display_title = clean_title(raw_title) or raw_title

            episodes.append({
                "title": display_title,
                "raw_title": raw_title,
                "url": href,
                "poster": poster,
                "backdrop": poster,
                "episode_number": str(num),
                "quality": "HD",
                "rating": "N/A",
                "type": "movie" if is_collection else "episode",
                "is_series": False,
            })

    except Exception as e:
        write_log(f"TopCinema get_series_episodes error: {e}")

    return episodes


def get_movie_details(movie_url):
    details = {
        "title": "",
        "poster": "",
        "backdrop": "",
        "plot": "",
        "year": "N/A",
        "quality": "HD",
        "rating": "N/A",
        "meta": "",
        "options": [],
    }

    try:
        write_log(f"TopCinema fetching details: {movie_url}")
        resp = session.get(movie_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            return details

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")

        # 1. Main container: MainSingle
        main_single = soup.find("div", class_="MainSingle")

        # Title: search for post-title, avoiding site logo header
        t_el = (
            (main_single.find("h1", class_="post-title") if main_single else None)
            or soup.find("h1", class_="post-title")
            or soup.find(class_="post-title")
            or soup.find(class_="TitleBox")
        )
        if not t_el:
            # Fallback to og:title or title tag
            og_t = soup.find("meta", property="og:title")
            raw_title = og_t.get("content", "") if og_t else (
                soup.title.get_text() if soup.title else "")
            raw_title = re.sub(r"\s*-\s*توب\s*سينما\s*$", "", raw_title)
        else:
            raw_title = t_el.get_text(strip=True)

        title = clean_title(raw_title)
        details["title"] = title or raw_title

        # 2. Poster from MainSingle
        poster = ""
        if main_single:
            poster = _extract_poster_url(main_single)
        if not poster:
            poster = _extract_poster_url(soup)
        details["poster"] = poster
        details["backdrop"] = poster

        # 3. Metadata and story from infoB
        info_b = soup.find("div", class_="infoB")
        if info_b:
            # Story / Plot
            story_el = info_b.find("div", class_="story") or info_b.find("p")
            if story_el:
                details["plot"] = story_el.get_text(" ", strip=True)

            # Details list (RightTaxContent)
            meta_parts = []
            for li in info_b.select("ul.RightTaxContent li"):
                txt = li.get_text(" ", strip=True)
                txt_clean = re.sub(r"\s+", " ", txt).strip()

                # Quality
                if "جودة" in txt_clean:
                    val = re.sub(
                        r"^.*?جودة\s*(?:المسلسل|الفيلم)?\s*:\s*", "", txt_clean).strip()
                    if val:
                        details["quality"] = val.upper()
                # Year
                elif "موعد الصدور" in txt_clean or "سنة" in txt_clean:
                    m_yr = re.search(r"\b(19\d{2}|20\d{2})\b", txt_clean)
                    if m_yr:
                        details["year"] = m_yr.group(1)
                # Cast / Actors
                elif "بطولة" in txt_clean:
                    actors = [a.get_text(strip=True) for a in li.find_all(
                        "a") if a.get_text(strip=True)]
                    if actors:
                        meta_parts.append(f"بطولة: {', '.join(actors)}")
                # Genres / Categories / Language
                elif any(k in txt_clean for k in ("نوع", "قسم", "تصنيف", "لغة")):
                    items = [a.get_text(strip=True) for a in li.find_all(
                        "a") if a.get_text(strip=True)]
                    if items:
                        meta_parts.extend(items)
                    else:
                        val = re.sub(r"^.*?:\s*", "", txt_clean).strip()
                        if val:
                            meta_parts.append(val)

            if meta_parts:
                details["meta"] = " | ".join(dict.fromkeys(meta_parts))

        # Fallback for plot if not in infoB
        if not details["plot"]:
            story_el = (
                soup.find("div", class_="Story")
                or soup.find(class_=lambda c: c and "story" in str(c).lower())
                or soup.find(class_="desc")
            )
            if story_el:
                details["plot"] = story_el.get_text(" ", strip=True)

        # Fallback for year from raw_title if not found in infoB
        if details["year"] == "N/A":
            year_match = re.search(r"\b(19\d{2}|20\d{2})\b", raw_title)
            if year_match:
                details["year"] = year_match.group(1)

        # Rating
        r_el = (main_single.find(class_="imdbRating")
                if main_single else None) or soup.find(class_="imdbRating")
        if r_el:
            r_m = re.search(r"(\d+(?:\.\d+)?)", r_el.get_text())
            if r_m:
                details["rating"] = r_m.group(1)

        # Extract direct watch and download page URLs from MainSingle buttons if present
        w_url = ""
        d_url = ""
        if main_single:
            w_btn = main_single.find("a", class_="watch")
            if w_btn and w_btn.get("href"):
                w_url = _absolute_url(w_btn["href"])
            d_btn = main_single.find("a", class_="download")
            if d_btn and d_btn.get("href"):
                d_url = _absolute_url(d_btn["href"])

        base_url = re.sub(r"/(?:watch|download)/?$", "/", movie_url)
        if not w_url:
            w_url = base_url.rstrip("/") + "/watch/"
        if not d_url:
            d_url = base_url.rstrip("/") + "/download/"

        # 1. Watch options from /watch/ page
        try:
            rw = session.get(w_url, headers=get_headers(), timeout=10)
            if rw.status_code == 200:
                rw.encoding = "utf-8"
                sw = BeautifulSoup(rw.content, "html.parser")
                init_iframe = sw.find("iframe")
                init_src = init_iframe.get("src") if init_iframe else ""

                servers = sw.find_all("li", class_="server--item")
                for s in servers:
                    s_name = s.get_text(strip=True)
                    sid = s.get("data-id")
                    snum = s.get("data-server")
                    if not sid or snum is None:
                        continue

                    if str(snum) == "0" and init_src:
                        watch_target = init_src
                    else:
                        watch_target = f"topcinema_ajax:{sid}:{snum}:{s_name}"

                    details["options"].append({
                        "title": f"[مشاهدة] {s_name}",
                        "label": f"[مشاهدة] {s_name}",
                        "action": "watch",
                        "watch_url": watch_target,
                        "url": watch_target,
                        "server": s_name,
                        "host": s_name,
                    })
        except Exception as e:
            write_log(f"TopCinema error fetching watch options: {e}")

        # 2. Download options from /download/ page
        try:
            rd = session.get(d_url, headers=get_headers(), timeout=10)
            if rd.status_code == 200:
                rd.encoding = "utf-8"
                sw = BeautifulSoup(rw.content, "html.parser")
                init_iframe = sw.find("iframe")
                init_src = init_iframe.get("src") if init_iframe else ""

                servers = sw.find_all("li", class_="server--item")
                for s in servers:
                    s_name = s.get_text(strip=True)
                    sid = s.get("data-id")
                    snum = s.get("data-server")
                    if not sid or snum is None:
                        continue

                    if str(snum) == "0" and init_src:
                        watch_target = init_src
                    else:
                        watch_target = f"topcinema_ajax:{sid}:{snum}:{s_name}"

                    details["options"].append({
                        "title": f"[مشاهدة] {s_name}",
                        "label": f"[مشاهدة] {s_name}",
                        "action": "watch",
                        "watch_url": watch_target,
                        "url": watch_target,
                        "server": s_name,
                        "host": s_name,
                    })
        except Exception as e:
            write_log(f"TopCinema error fetching watch options: {e}")

        # 2. Download options from /download/ page
        d_url = base_url.rstrip("/") + "/download/"
        try:
            rd = session.get(d_url, headers=get_headers(), timeout=10)
            if rd.status_code == 200:
                rd.encoding = "utf-8"
                sd = BeautifulSoup(rd.content, "html.parser")

                # ProServer / direct download link
                pro = sd.find("a", class_="proServer")
                if pro and pro.get("href"):
                    details["options"].append({
                        "title": f"[تحميل] {pro.get_text(strip=True)}",
                        "label": f"[تحميل] {pro.get_text(strip=True)}",
                        "action": "download",
                        "download_url": _absolute_url(pro["href"]),
                        "url": _absolute_url(pro["href"]),
                        "server": "ProServer",
                        "host": "ProServer",
                    })

                for block in sd.find_all("div", class_="DownloadBlock"):
                    h_q = block.find(["h3", "h4", "span"])
                    q_name = h_q.get_text(strip=True) if h_q else "HD"
                    for a in block.find_all("a", href=True):
                        dl_link = _absolute_url(a["href"])
                        s_name = a.get_text(strip=True)
                        details["options"].append({
                            "title": f"[تحميل] {s_name} ({q_name})",
                            "label": f"[تحميل] {s_name} ({q_name})",
                            "action": "download",
                            "download_url": dl_link,
                            "url": dl_link,
                            "server": s_name,
                            "host": s_name,
                            "quality": q_name,
                        })
        except Exception as e:
            write_log(f"TopCinema error fetching download options: {e}")

    except Exception as e:
        write_log(f"TopCinema get_movie_details error: {e}")

    return details


def _fetch_ajax_iframe(sid, snum, base_url):
    ajax_url = f"{base_url}/wp-content/themes/movies2023/Ajaxat/Single/Server.php"
    post_headers = {
        "User-Agent": get_current_user_agent(),
        "Referer": f"{base_url}/",
        "Origin": base_url,
        "X-Requested-With": "XMLHttpRequest",
    }
    r = session.post(
        ajax_url, data={"id": sid, "i": snum}, headers=post_headers, timeout=10)
    if r.status_code != 200:
        return None, None
    soup = BeautifulSoup(r.content, "html.parser")
    ifr = soup.find("iframe")
    if ifr:
        src = ifr.get("src") or ifr.get("data-src")
        if src:
            return src.strip(), None
    link = soup.find("a", href=True)
    if link:
        parsed_new = urllib.parse.urlparse(link["href"].strip())
        if parsed_new.scheme in ("http", "https") and parsed_new.netloc:
            return None, f"{parsed_new.scheme}://{parsed_new.netloc}"
    return None, None


def get_video_stream_url(watch_page_url):
    global BASE_URL
    try:
        if watch_page_url.startswith("topcinema_ajax:"):
            parts = watch_page_url.split(":")
            if len(parts) < 3:
                return None
            sid, snum = parts[1], parts[2]
            write_log(f"TopCinema requesting AJAX server id={sid} i={snum}")
            iframe_src, new_base = _fetch_ajax_iframe(sid, snum, BASE_URL)
            if not iframe_src and new_base and new_base != BASE_URL:
                write_log(f"TopCinema updating BASE_URL {BASE_URL} -> {new_base}")
                BASE_URL = new_base
                iframe_src, _ = _fetch_ajax_iframe(sid, snum, BASE_URL)
            if not iframe_src:
                write_log(f"TopCinema AJAX failed to resolve iframe for id={sid} i={snum}")
                return None
            watch_page_url = iframe_src
            write_log(f"TopCinema AJAX resolved iframe: {watch_page_url}")

        parser = LiteUrlParser()
        resolved = parser.resolve(watch_page_url, referer=f"{BASE_URL}/")
        if resolved:
            return resolved
    except Exception as e:
        write_log(f"TopCinema get_video_stream_url error: {e}")

    return watch_page_url


def get_direct_file_url(download_page_url):
    try:
        parser = LiteUrlParser()
        resolved = parser.resolve(download_page_url, referer=f"{BASE_URL}/")
        if resolved and isinstance(resolved, dict) and resolved.get("stream_url"):
            return resolved["stream_url"]
        if resolved and isinstance(resolved, str):
            return resolved
    except Exception as e:
        write_log(f"TopCinema get_direct_file_url error: {e}")

    return download_page_url


def get_search_url(query):
    return f"{BASE_URL}/?s={urllib.parse.quote(query)}"


def search(query):
    items = []
    try:
        search_url = f"{BASE_URL}/?s={urllib.parse.quote(query)}"
        write_log(f"TopCinema searching: {search_url}")
        resp = session.get(search_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            return items

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")
        items = _parse_item_blocks(soup)
    except Exception as e:
        write_log(f"TopCinema search error: {e}")

    return items


resolve_watch_link = get_video_stream_url
resolve_download_link = get_direct_file_url
