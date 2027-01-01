import re
import urllib.parse
from bs4 import BeautifulSoup
import requests
import urllib3

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

BASE_URL = "https://w.cimacub.com"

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
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "ar,en-US;q=0.7,en;q=0.3",
    }


def _absolute_url(url):
    if not url:
        return ""
    url = str(url).strip()
    url = re.sub(r"^https?://(?:www\.|w\.)?cimacl?ub\.[a-z]+/?", f"{BASE_URL}/", url)
    if url.startswith("//"):
        return "https:" + url
    return urllib.parse.urljoin(f"{BASE_URL}/", url)


def _ensure_jpg_poster_url(url):
    if not url:
        return ""
    full_url = _absolute_url(url)
    parsed = urllib.parse.urlsplit(full_url)
    if parsed.path.lower().endswith(".webp"):
        safe_path = urllib.parse.quote(urllib.parse.unquote(parsed.path), safe="/:")
        clean_url = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, safe_path, parsed.query, ""))
        return f"https://wsrv.nl/?url={urllib.parse.quote(clean_url, safe='')}&output=jpg"
    return full_url


def _is_valid_poster_url(url):
    if not url or not isinstance(url, str):
        return False
    u = url.strip().lower()
    if not u or u.startswith("data:") or "javascript:" in u:
        return False
    if any(k in u for k in ("icon.webp", "icon2.svg", "cover.jpg", "placeholder", "loading", "blank", "1x1.png", "spinner", "no.png")):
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
        for attr in ("data-src", "data-srccs", "data-lazy-src", "data-original", "data-url"):
            val = img.get(attr, "").strip()
            if _is_valid_poster_url(val):
                return _ensure_jpg_poster_url(val)
        srcset = img.get("srcset", "").strip()
        if srcset:
            parts = [p.strip().split(" ")[0]
                     for p in srcset.split(",") if p.strip()]
            for p in reversed(parts):
                if _is_valid_poster_url(p):
                    return _ensure_jpg_poster_url(p)
        src = img.get("src", "").strip()
        if _is_valid_poster_url(src):
            return _ensure_jpg_poster_url(src)

    for tag in ([element] + (element.find_all(True) if hasattr(element, "find_all") else [])):
        style = tag.get("style", "") if hasattr(tag, "get") else ""
        if "background" in style and "url(" in style:
            m = re.search(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)", style, re.I)
            if m:
                val = m.group(1).strip()
                if _is_valid_poster_url(val):
                    return _ensure_jpg_poster_url(val)

    if hasattr(element, "find"):
        og = element.find("meta", property="og:image")
        if og:
            val = og.get("content", "").strip()
            if _is_valid_poster_url(val):
                return _ensure_jpg_poster_url(val)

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
        "title": "المضاف حديثا (Latest Added)",
        "url": f"{BASE_URL}/",
        "type": "movie",
        "logo": "cat_mix_logo.png",
    },
    {
        "title": "افلام اجنبي (Foreign Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%ac%d9%86%d8%a8%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام اجنبية 2026 (Foreign Movies 2026)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%ac%d9%86%d8%a8%d9%8a%d8%a9-2026/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام عربي (Arabic Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%b9%d8%b1%d8%a8%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام تركية (Turkish Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%aa%d8%b1%d9%83%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام هندي (Indian Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d9%87%d9%86%d8%af%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام اسيوية (Asian Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%b3%d9%8a%d9%88%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام انمي (Anime Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d9%86%d9%85%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام كرتون (Cartoon Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d9%83%d8%b1%d8%aa%d9%88%d9%86/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام مدبلجة (Dubbed Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d9%85%d8%af%d8%a8%d9%84%d8%ac%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام وثائقية (Documentary Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d9%88%d8%ab%d8%a7%d8%a6%d9%82%d9%8a%d8%a9/",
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
        "title": "مسلسلات اسيوية (Asian Series)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a7%d8%b3%d9%8a%d9%88%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات تركية (Turkish Series)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%aa%d8%b1%d9%83%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات تركية مدبلجة (Dubbed Turkish Series)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%aa%d8%b1%d9%83%d9%8a%d8%a9-%d9%85%d8%af%d8%a8%d9%84%d8%ac%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات عربي (Arabic Series)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%b9%d8%b1%d8%a8%d9%8a/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات هندية (Indian Series)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d9%87%d9%86%d8%af%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات انمي (Anime Series)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a7%d9%86%d9%85%d9%8a/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات كرتون (Cartoon Series)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d9%83%d8%b1%d8%aa%d9%88%d9%86/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "برامج تلفزيونية (TV Shows)",
        "url": f"{BASE_URL}/category/%d8%a8%d8%b1%d8%a7%d9%85%d8%ac-%d8%aa%d9%84%d9%81%d8%b2%d9%8a%d9%88%d9%86%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_tvshow_logo.png",
    },
    {
        "title": "عروض وحفلات (Shows & Concerts)",
        "url": f"{BASE_URL}/category/%d8%b9%d8%b1%d9%88%d8%b6-%d9%88%d8%ad%d9%81%d9%84%d8%a7%d8%aa/",
        "type": "movie",
        "logo": "cat_tvshow_logo.png",
    },
]


def get_categories():
    return CATEGORIES


def _parse_item_blocks(soup, category_url=""):
    items = []
    seen_urls = set()

    main_container = (
        soup.find("div", class_="holdposts")
        or soup.find("main")
        or soup.find("div", class_="BlocksHolder")
        or soup
    )
    blocks = main_container.find_all("div", class_="Small--Box")
    if not blocks:
        blocks = soup.find_all("div", class_="Small--Box")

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
            h2_el = b.find("h2") or b.find(class_="title")
            raw_title = h2_el.get_text(
                strip=True) if h2_el else a_tag.get_text(strip=True)
        if not raw_title:
            continue

        poster = _extract_poster_url(b)

        # Quality
        quality = "HD"
        ribbon = b.find("div", class_="ribbon")
        if ribbon and ribbon.get_text(strip=True):
            quality = ribbon.get_text(strip=True).upper()
        else:
            q_m = re.search(
                r"\b(1080p|720p|480p|2160p|4K|BluRay|WEB-DL|WEBRip|HDTC|CAM)\b",
                raw_title,
                re.I,
            )
            if q_m:
                quality = q_m.group(1).upper()

        # Category badge
        cat_txt = ""
        cat_li = b.find("li", class_="category")
        if cat_li:
            cat_txt = cat_li.get_text(strip=True)

        # Year
        year_match = re.search(r"\b(19\d{2}|20\d{2})\b", raw_title)
        year = year_match.group(1) if year_match else ""

        # Type detection: series/episode cards on CimaClub contain the full episode list on their page
        is_movie = (
            any(w in raw_title for w in ("فيلم", "فلم"))
            or ("افلام" in cat_txt and "مسلسل" not in raw_title)
        )
        is_series = not is_movie and (
            "/series/" in href
            or any(w in raw_title for w in ("مسلسل", "الموسم", "موسم", "حلقة", "الحلقة", "انمي", "أنمي", "برنامج"))
            or any(w in cat_txt for w in ("مسلسل", "انمي", "أنمي", "برامج"))
        )

        item_type = "series" if is_series else "movie"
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
            "rating": "N/A",
            "thumb_alt": title or raw_title,
        })

    return items


def get_items_list(category_url):
    items = []
    try:
        target_url = _absolute_url(category_url)
        write_log(f"CimaClub fetching items: {target_url}")
        resp = session.get(target_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            write_log(f"CimaClub error: HTTP {resp.status_code}")
            return items

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")

        items = _parse_item_blocks(soup, category_url=target_url)

        # Pagination: <div class="pagination"><ul class="page-numbers">...</ul></div>
        pag = soup.find("div", class_="pagination") or soup.find(
            class_=lambda c: c and "page-numbers" in str(c))
        if pag:
            prev_a = pag.find("a", class_="prev")
            if not prev_a:
                curr_li = pag.find("span", class_="current")
                if curr_li and curr_li.parent and curr_li.parent.name == "li":
                    prev_li = curr_li.parent.find_previous_sibling("li")
                    if prev_li:
                        prev_a = prev_li.find("a", href=True)

            if prev_a and prev_a.get("href"):
                items.append({
                    "type": "pagination",
                    "direction": "prev",
                    "title": "« الصفحة السابقة",
                    "url": _absolute_url(prev_a["href"]),
                })

            next_a = pag.find("a", class_="next")
            if not next_a:
                curr_li = pag.find("span", class_="current")
                if curr_li and curr_li.parent and curr_li.parent.name == "li":
                    next_li = curr_li.parent.find_next_sibling("li")
                    if next_li:
                        next_a = next_li.find("a", href=True)

            if next_a and next_a.get("href"):
                items.append({
                    "type": "pagination",
                    "direction": "next",
                    "title": "الصفحة التالية »",
                    "url": _absolute_url(next_a["href"]),
                })

    except Exception as e:
        write_log(f"CimaClub get_items_list error: {e}")

    return items


def get_series_episodes(series_url):
    episodes = []
    try:
        target_url = _absolute_url(series_url)
        write_log(f"CimaClub fetching episodes: {target_url}")
        resp = session.get(target_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            return episodes

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")
        seen_urls = set()

        single_post = soup.find("div", class_="SinglePost") or soup
        page_poster = _extract_poster_url(single_post) or _extract_poster_url(soup)

        # 1. Individual episodes list (<section class="allepcont">)
        allep = soup.find("section", class_=lambda c: c and "allepcont" in str(c)) or soup.find(class_="allepcont")
        if allep:
            a_tags = allep.find_all("a", href=True)
            for idx, a in enumerate(a_tags):
                href = _absolute_url(a["href"])
                if not href or href in seen_urls:
                    continue
                seen_urls.add(href)

                title_el = a.find(["h2", "h3", "h4"]) or a.find(class_="ep-info")
                raw_title = a.get("title") or (
                    title_el.get_text(strip=True) if title_el else a.get_text(" ", strip=True)
                )

                poster = _extract_poster_url(a) or page_poster

                epnum = ""
                ep_div = a.find(class_="epnum")
                if ep_div:
                    m = re.search(r"(\d+)", ep_div.get_text())
                    if m:
                        epnum = m.group(1)
                if not epnum and raw_title:
                    m = re.search(r"(?:الحلقة|حلقة)\s*(\d+)", raw_title)
                    if m:
                        epnum = m.group(1)
                if not epnum:
                    epnum = str(idx + 1)

                display_title = clean_title(raw_title) or raw_title

                episodes.append({
                    "title": display_title,
                    "raw_title": raw_title,
                    "url": href,
                    "poster": poster,
                    "backdrop": poster,
                    "episode_number": str(epnum),
                    "quality": "HD",
                    "rating": "N/A",
                    "type": "episode",
                    "is_series": False,
                })

            # Site lists newest episodes first; reverse into ascending episode order
            if len(episodes) > 1:
                try:
                    if int(episodes[0]["episode_number"]) > int(episodes[-1]["episode_number"]):
                        episodes.reverse()
                except Exception:
                    episodes.reverse()

        # 2. Check for additional seasons in Blocks--List
        season_boxes = soup.select("ul.Blocks--List div.Small--Box")
        if len(season_boxes) > 1:
            for idx, sb in enumerate(season_boxes):
                sa = sb.find("a", href=True)
                if not sa or not sa.get("href"):
                    continue
                shref = _absolute_url(sa["href"])
                if not shref or shref in seen_urls or shref == target_url:
                    continue
                seen_urls.add(shref)

                ep_div = sb.find(class_="epnum")
                ep_txt = ep_div.get_text(" ", strip=True) if ep_div else ""
                h2_el = sb.find("h2")
                raw_title = sa.get("title") or (h2_el.get_text(strip=True) if h2_el else ep_txt)
                sposter = _extract_poster_url(sb) or page_poster
                display_title = f"{clean_title(raw_title)} ({ep_txt})" if ep_txt and ep_txt not in raw_title else (clean_title(raw_title) or ep_txt or f"الموسم {idx + 1}")

                episodes.append({
                    "title": display_title,
                    "raw_title": raw_title or display_title,
                    "url": shref,
                    "poster": sposter,
                    "backdrop": sposter,
                    "episode_number": str(idx + 1),
                    "quality": "HD",
                    "rating": "N/A",
                    "type": "series",
                    "is_series": True,
                })

        # 3. Fallback: if no episodes were found on the page, treat the page itself as a playable episode
        if not episodes:
            h1 = soup.find("h1", class_="PostTitle") or soup.find("h1")
            raw_title = h1.get_text(strip=True) if h1 else "الحلقة 1"
            episodes.append({
                "title": clean_title(raw_title) or raw_title,
                "raw_title": raw_title,
                "url": target_url,
                "poster": page_poster,
                "backdrop": page_poster,
                "episode_number": "1",
                "quality": "HD",
                "rating": "N/A",
                "type": "episode",
                "is_series": False,
            })

    except Exception as e:
        write_log(f"CimaClub get_series_episodes error: {e}")

    return episodes


def _extract_file_code(url):
    if not url:
        return ""
    m = re.search(r"/(?:e|d|f|v)/([A-Za-z0-9_-]+)", url)
    return m.group(1) if m else ""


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
        target_url = _absolute_url(movie_url)
        write_log(f"CimaClub fetching details: {target_url}")
        resp = session.get(target_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            return details

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")

        single_post = soup.find("div", class_="SinglePost") or soup.find("div", class_="MainSingle")

        # 1. Title
        t_el = (
            (single_post.find("h1", class_="PostTitle") if single_post else None)
            or soup.find("h1", class_="PostTitle")
            or soup.find("h1")
        )
        if t_el:
            raw_title = t_el.get_text(strip=True)
        else:
            og_t = soup.find("meta", property="og:title")
            raw_title = og_t.get("content", "") if og_t else (
                soup.title.get_text(strip=True) if soup.title else "")
            raw_title = re.sub(r"\s*[-|]\s*سيما\s*كلوب.*$", "", raw_title, flags=re.I)

        title = clean_title(raw_title)
        details["title"] = title or raw_title

        # 2. Poster
        poster = ""
        if single_post:
            poster = _extract_poster_url(single_post)
        if not poster:
            poster = _extract_poster_url(soup)
        details["poster"] = poster
        details["backdrop"] = poster

        # 3. Story / Plot
        story_el = (
            soup.find("div", class_="StoryArea")
            or soup.find("div", class_="story")
            or soup.find(class_=lambda c: c and "story" in str(c).lower())
        )
        if story_el:
            story_p = story_el.find("p")
            plot_txt = story_p.get_text(" ", strip=True) if story_p else story_el.get_text(" ", strip=True)
            plot_txt = re.sub(r"^قصة\s+(?:الفيلم|المسلسل|العرض)\s*", "", plot_txt).strip()
            details["plot"] = plot_txt

        # 4. Metadata from RightTaxContent / TaxContent
        meta_parts = []
        tax_ul = soup.find("ul", class_="RightTaxContent") or soup.find("div", class_="TaxContent")
        if tax_ul:
            for li in tax_ul.find_all("li"):
                txt = re.sub(r"\s+", " ", li.get_text(" ", strip=True)).strip()
                if not txt:
                    continue
                if "جودة" in txt:
                    val = re.sub(r"^.*?:\s*", "", txt).strip()
                    if val:
                        details["quality"] = val.upper()
                elif "سنة" in txt or "اصدار" in txt or "صدور" in txt:
                    m_yr = re.search(r"\b(19\d{2}|20\d{2})\b", txt)
                    if m_yr:
                        details["year"] = m_yr.group(1)
                else:
                    links = [a.get_text(strip=True) for a in li.find_all("a") if a.get_text(strip=True)]
                    if links:
                        meta_parts.extend(links)

        if details["year"] == "N/A":
            year_match = re.search(r"\b(19\d{2}|20\d{2})\b", raw_title)
            if year_match:
                details["year"] = year_match.group(1)

        if meta_parts:
            details["meta"] = " • ".join(dict.fromkeys(meta_parts))

        # 5. Watch & Download servers from /watch/ page
        w_url = ""
        w_btn = soup.find("a", class_="watch")
        if w_btn and w_btn.get("href"):
            w_url = _absolute_url(w_btn["href"])
        if not w_url:
            base_clean = re.sub(r"/watch/?$", "/", target_url)
            w_url = base_clean.rstrip("/") + "/watch/"

        rw = session.get(w_url, headers={"User-Agent": get_current_user_agent(), "Referer": target_url}, timeout=12)
        if rw.status_code == 200:
            rw.encoding = "utf-8"
            sw = BeautifulSoup(rw.content, "html.parser")

            # Collect download links from <div class="ServersList Download">
            dl_by_code = {}
            dl_list = []
            dl_div = sw.find("div", class_=lambda c: c and "Download" in str(c))
            if dl_div:
                for a in dl_div.find_all("a", href=True):
                    dl_href = a["href"].strip()
                    if not dl_href or dl_href.startswith("javascript:") or dl_href == "#":
                        continue
                    if dl_href.startswith("//"):
                        dl_href = "https:" + dl_href
                    dl_host = a.get_text(" ", strip=True) or urllib.parse.urlparse(dl_href).netloc
                    code = _extract_file_code(dl_href)
                    if code:
                        dl_by_code[code] = dl_href
                    dl_list.append((dl_host, dl_href))

            # Collect watch servers from <ul id="watch">
            host_counts = {}
            seen_watch = set()
            watch_lis = sw.select("#watch li[data-watch]") or sw.find_all("li", attrs={"data-watch": True})
            for li in watch_lis:
                w_link = (li.get("data-watch") or "").strip()
                if not w_link or w_link in seen_watch:
                    continue
                if w_link.startswith("//"):
                    w_link = "https:" + w_link
                seen_watch.add(w_link)

                s_name = li.get_text(" ", strip=True)
                if not s_name:
                    s_name = urllib.parse.urlparse(w_link).netloc.replace("www.", "").split(".")[0]
                s_name = s_name.strip().capitalize()

                host_counts[s_name] = host_counts.get(s_name, 0) + 1
                idx = host_counts[s_name]
                label = f"{s_name} #{idx}" if idx > 1 else s_name

                code = _extract_file_code(w_link)
                matching_dl = dl_by_code.get(code, w_link)

                details["options"].append({
                    "title": f"[مشاهدة] {label}",
                    "label": f"[مشاهدة] {label}",
                    "quality": label,
                    "action": "watch",
                    "watch_url": w_link,
                    "download_url": matching_dl,
                    "url": w_link,
                    "server": label,
                    "host": s_name,
                    "size": "سيرفر مشاهدة",
                })

            # Add any extra download links that were not already paired with a watch server
            for dl_host, dl_href in dl_list:
                code = _extract_file_code(dl_href)
                # Convert /d/ or /f/ to /e/ to check if already in seen_watch
                embed_equiv = re.sub(r"/(?:d|f)/", "/e/", dl_href)
                if dl_href in seen_watch or embed_equiv in seen_watch:
                    continue
                seen_watch.add(dl_href)
                s_name = dl_host.strip().capitalize() or "Download"
                host_counts[s_name] = host_counts.get(s_name, 0) + 1
                idx = host_counts[s_name]
                label = f"{s_name} #{idx}" if idx > 1 else s_name

                details["options"].append({
                    "title": f"[تحميل/مشاهدة] {label}",
                    "label": f"[تحميل/مشاهدة] {label}",
                    "quality": label,
                    "action": "watch",
                    "watch_url": embed_equiv,
                    "download_url": dl_href,
                    "url": embed_equiv,
                    "server": label,
                    "host": s_name,
                    "size": "سيرفر تحميل",
                })

    except Exception as e:
        write_log(f"CimaClub get_movie_details error: {e}")

    return details


def get_video_stream_url(watch_page_url):
    try:
        write_log(f"CimaClub resolving stream: {watch_page_url}")
        parser = LiteUrlParser(session)
        resolved = parser.resolve(watch_page_url)
        if isinstance(resolved, dict):
            if not resolved.get("referer"):
                resolved["referer"] = f"{BASE_URL}/"
            return resolved
        if resolved:
            return {"type": "mp4", "stream_url": resolved, "referer": f"{BASE_URL}/"}
    except Exception as e:
        write_log(f"CimaClub get_video_stream_url error: {e}")

    return None


def get_direct_file_url(download_page_url):
    try:
        url = re.sub(r"/(?:d|f)/", "/e/", str(download_page_url or ""))
        res = get_video_stream_url(url)
        if isinstance(res, dict) and res.get("stream_url"):
            return res
        if isinstance(res, str):
            return res
    except Exception as e:
        write_log(f"CimaClub get_direct_file_url error: {e}")

    return download_page_url


def get_search_url(query):
    if not query:
        return ""
    return f"{BASE_URL}/?s={urllib.parse.quote_plus(str(query).strip())}"


def search(query):
    url = get_search_url(query)
    return get_items_list(url) if url else []


resolve_watch_link = get_video_stream_url
resolve_download_link = get_direct_file_url
