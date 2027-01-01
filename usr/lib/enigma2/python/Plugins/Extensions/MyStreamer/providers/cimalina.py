import base64
import html
import json
import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://x.ciimaaliinaa.shop"

session = requests.Session()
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
    # Normalize mirrors and dynamic domains to canonical BASE_URL
    url = re.sub(
        r"^https?://(?:tv\.cemalen\.shop|1\.cema-lin\.shop|cimalina\.[a-z]+|cema-lin\.[a-z]+)/?",
        f"{BASE_URL}/",
        url,
    )
    return urllib.parse.urljoin(f"{BASE_URL}/", url)


def _is_valid_poster_url(url):
    if not url or not isinstance(url, str):
        return False
    u = url.strip().lower()
    if not u or u.startswith("data:") or "javascript:" in u:
        return False
    if any(k in u for k in ("loading.gif", "placeholder", "blank.png", "spinner", "1x1.png", "default.jpg", "logo", "سيما-لينا")):
        return False
    if not (u.startswith("http://") or u.startswith("https://") or u.startswith("/")):
        return False
    return True


def _extract_poster_url(element):
    if not element:
        return ""
    # 1. Search img tags
    imgs = element.find_all("img") if hasattr(element, "find_all") else []
    for img in imgs:
        # Check high-res and lazy attributes first
        for attr in ("data-src", "data-lazy-src", "data-original", "data-url"):
            val = img.get(attr, "").strip()
            if _is_valid_poster_url(val):
                return _absolute_url(val)
        # Check srcset
        srcset = img.get("srcset", "").strip()
        if srcset:
            parts = [p.strip().split(" ")[0]
                     for p in srcset.split(",") if p.strip()]
            for p in reversed(parts):
                if _is_valid_poster_url(p):
                    return _absolute_url(p)
        # Check standard src
        src = img.get("src", "").strip()
        if _is_valid_poster_url(src):
            return _absolute_url(src)

    # 2. Check style background-image
    for tag in ([element] + (element.find_all(True) if hasattr(element, "find_all") else [])):
        style = tag.get("style", "") if hasattr(tag, "get") else ""
        if "background" in style and "url(" in style:
            m = re.search(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)", style, re.I)
            if m:
                val = m.group(1).strip()
                if _is_valid_poster_url(val):
                    return _absolute_url(val)

    # 3. Check meta og:image if element is soup
    if hasattr(element, "find"):
        og = element.find("meta", property="og:image")
        if og:
            val = og.get("content", "").strip()
            if _is_valid_poster_url(val):
                return _absolute_url(val)

    return ""


CATEGORIES = [
    # Main sections
    {
        "title": "المضاف حديثا (Latest Added)",
        "url": f"{BASE_URL}/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام أجنبية (Foreign Movies)",
        "url": f"{BASE_URL}/category/%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d8%a3%d8%ac%d9%86%d8%a8%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام هندية (Indian Movies)",
        "url": f"{BASE_URL}/category/%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d9%87%d9%86%d8%af%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام اسيوية (Asian Movies)",
        "url": f"{BASE_URL}/category/%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%b3%d9%8a%d9%88%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام تركية (Turkish Movies)",
        "url": f"{BASE_URL}/category/%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d8%aa%d8%b1%d9%83%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام أنمي (Anime Movies)",
        "url": f"{BASE_URL}/category/%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d8%a3%d9%86%d9%85%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "سلاسل الأفلام كاملة (Movie Collections)",
        "url": f"{BASE_URL}/assemblies/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات تركية مترجمة (Turkish Series Subbed)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%aa%d8%b1%d9%83%d9%8a%d8%a9-%d9%85%d8%aa%d8%b1%d8%ac%d9%85%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات تركية مدبلجة (Turkish Series Dubbed)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%aa%d8%b1%d9%83%d9%8a%d8%a9-%d9%85%d8%af%d8%a8%d9%84%d8%ac%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات أجنبية (Foreign Series)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a3%d8%ac%d9%86%d8%a8%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات كورية (Korean Series)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d9%83%d9%88%d8%b1%d9%8a%d8%a9/",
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
        "title": "مسلسلات أنمي (Anime Series)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a3%d9%86%d9%85%d9%8a/",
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
        "title": "مسلسلات مدبلجة (Dubbed Series)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d9%85%d8%af%d8%a8%d9%84%d8%ac%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },

    # Genres
    {
        "title": "أفلام ومسلسلات اكشن (Action)",
        "url": f"{BASE_URL}/genre/%d8%a7%d9%83%d8%b4%d9%86/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات مغامرات (Adventure)",
        "url": f"{BASE_URL}/genre/%d9%85%d8%ba%d8%a7%d9%85%d8%b1%d8%a7%d8%aa/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات رعب (Horror)",
        "url": f"{BASE_URL}/genre/%d8%b1%d8%b9%d8%a8/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات كوميدي (Comedy)",
        "url": f"{BASE_URL}/genre/%d9%83%d9%88%d9%85%d9%8a%d8%af%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات دراما (Drama)",
        "url": f"{BASE_URL}/genre/%d8%af%d8%b1%d8%a7%d9%85%d8%a7/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات رومانسي (Romance)",
        "url": f"{BASE_URL}/genre/%d8%b1%d9%88%d9%85%d8%a7%d9%86%d8%b3%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات خيال علمي (Sci-Fi)",
        "url": f"{BASE_URL}/genre/%d8%ae%d9%8a%d8%a7%d9%84-%d8%b9%d9%84%d9%85%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات غموض (Mystery)",
        "url": f"{BASE_URL}/genre/%d8%ba%d9%85%d9%88%d8%b6/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات جريمة (Crime)",
        "url": f"{BASE_URL}/genre/%d8%ac%d8%b1%d9%8a%d9%85%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات اثارة (Thriller)",
        "url": f"{BASE_URL}/genre/%d8%a7%d8%ab%d8%a7%d8%b1%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات فانتازيا (Fantasy)",
        "url": f"{BASE_URL}/genre/%d9%81%d8%a7%d9%86%d8%aa%d8%a7%d8%b2%d9%8a%d8%a7/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات حربي (War)",
        "url": f"{BASE_URL}/genre/%d8%ad%d8%b1%d8%a8%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات تاريخي (History)",
        "url": f"{BASE_URL}/genre/%d8%aa%d8%a7%d8%b1%d9%8a%d8%ae%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات وثائقي (Documentary)",
        "url": f"{BASE_URL}/genre/%d9%88%d8%ab%d8%a7%d8%a6%d9%82%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات عائلي (Family)",
        "url": f"{BASE_URL}/genre/%d8%b9%d8%a7%d8%a6%d9%84%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "كرتون ورسوم متحركة (Animation)",
        "url": f"{BASE_URL}/genre/%d9%83%d8%b1%d8%aa%d9%88%d9%86/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
]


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


_cached_categories = None


def get_categories():
    global _cached_categories
    if _cached_categories:
        return _cached_categories

    cats = []
    seen = set()

    try:
        write_log(f"CimaLina fetching dynamic categories from: {BASE_URL}")
        resp = session.get(BASE_URL, headers=get_headers(), timeout=10)
        if resp.status_code == 200:
            resp.encoding = "utf-8"
            soup = BeautifulSoup(resp.content, "html.parser")
            menu = soup.find("div", class_="headermenu")
            if menu:
                cats.append({
                    "title": "المضاف حديثاً (Latest Added)",
                    "url": f"{BASE_URL}/",
                    "type": "movie",
                    "logo": "cat_movies_logo.png",
                })
                seen.add(f"{BASE_URL}/")

                for a in menu.find_all("a", href=True):
                    href = a.get("href", "").strip()
                    if not href:
                        continue
                    url = _absolute_url(href)
                    title = a.get_text(strip=True)
                    if not title or title in ("الرئيسية", "اتصل بنا", "DMCA") or any(k in url.lower() for k in ("dmca", "contact", "اتصل-بنا")):
                        continue

                    if url in seen:
                        continue
                    seen.add(url)

                    is_series = (
                        "مسلسل" in title
                        or "سلسلة" in title
                        or "سلاسل" in title
                        or "/series/" in url
                        or "/assemblies/" in url
                        or "/assembly/" in url
                        or "%d9%85%d8%b3%d9%84%d8%b3%d9%84" in url
                        or "%d8%b3%d9%84%d8%a7%d8%b3%d9%84" in url
                        or "%d8%b3%d9%84%d8%b3%d9%84%d8%a9" in url
                    )
                    item_type = "series" if is_series else "movie"
                    logo = "cat_series_logo.png" if is_series else "cat_movies_logo.png"

                    cats.append({
                        "title": title,
                        "url": url,
                        "type": item_type,
                        "logo": logo,
                    })

                if len(cats) > 1:
                    write_log(
                        f"CimaLina dynamically extracted {len(cats)} categories from headermenu")
                    _cached_categories = cats
                    return _cached_categories
    except Exception as e:
        write_log(f"CimaLina error fetching categories: {e}")

    _cached_categories = CATEGORIES
    return _cached_categories


def _parse_item_blocks(soup):
    items = []
    seen_urls = set()

    blocks = soup.find_all("div", class_="movie")
    if not blocks:
        blocks = soup.find_all("div", class_="item")

    for b in blocks:
        a_tag = b.find("a", href=True)
        if not a_tag or not a_tag.get("href"):
            continue

        href = _absolute_url(a_tag["href"])
        if href in seen_urls:
            continue
        seen_urls.add(href)

        # Title
        title_tag = b.find("h3") or a_tag
        raw_title = title_tag.get_text(strip=True) if title_tag else ""
        if not raw_title:
            img_tag = b.find("img")
            raw_title = img_tag.get("alt", "") if img_tag else ""
        if not raw_title:
            continue

        # Poster using resilient helper
        poster = _extract_poster_url(b)

        # Quality
        quality = "HD"
        ribbon = b.find("div", class_="ribbon")
        if ribbon:
            quality = ribbon.get_text(strip=True).upper()
        else:
            q_match = re.search(
                r"\b(1080p|720p|480p|2160p|4K|BluRay|WEB-DL|HDTC|CAM|HDRIP|CAMRip)\b",
                raw_title,
                re.I,
            )
            if q_match:
                quality = q_match.group(1).upper()

        # Year
        year_match = re.search(r"\b(19\d{2}|20\d{2})\b", raw_title)
        year = year_match.group(1) if year_match else ""

        # Determine type BEFORE clean_title
        is_episode = any(w in raw_title for w in ("حلقة", "الحلقة")) or bool(
            re.search(r"[-_](?:الحلقة|حلقة)[-_]\d+", href)
        )

        is_series_container = (
            not is_episode and (
                any(w in raw_title for w in (
                    "مسلسل", "الموسم", "موسم", "سلسلة", "سلاسل"))
                or any(k in href.lower() for k in ("/selary/", "/series/", "/assemblies/", "/assembly/"))
                or any(k in href for k in ("%d9%85%d8%b3%d9%84%d8%b3%d9%84", "%d8%b3%d9%84%d8%a7%d8%b3%d9%84", "%d8%b3%d9%84%d8%b3%d9%84%d8%a9"))
            )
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
            "rating": "N/A",
            "thumb_alt": title or raw_title,
        })

    return items


def get_items_list(category_url):
    items = []
    try:
        write_log(f"CimaLina fetching items: {category_url}")
        resp = session.get(category_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            write_log(f"CimaLina error: HTTP {resp.status_code}")
            return items

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")

        items = _parse_item_blocks(soup)

        # Pagination
        pag = soup.find("div", class_="pagination")
        if pag:
            # Previous page link
            prev_a = pag.find("a", class_="prev")
            if not prev_a:
                for a in pag.find_all("a", href=True):
                    if "next" not in a.get("class", []) and any(
                        w in a.get_text() for w in ("السابق", "previous", "«")
                    ):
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
            next_a = pag.find("a", class_="next")
            if not next_a:
                for a in pag.find_all("a", href=True):
                    if "prev" not in a.get("class", []) and any(
                        w in a.get_text() for w in ("التالي", "next", "»")
                    ):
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
        write_log(f"CimaLina get_items_list error: {e}")

    return items


def get_series_episodes(series_url):
    episodes = []
    try:
        write_log(f"CimaLina fetching episodes: {series_url}")
        resp = session.get(series_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            return episodes

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")

        seen_urls = set()
        blocks = soup.find_all("div", class_="movie") or soup.find_all(
            "div", class_="item")

        is_assembly = "/assemblies/" in series_url or "/assembly/" in series_url

        if blocks:
            for idx, b in enumerate(blocks):
                a_tag = b.find("a", href=True)
                if not a_tag or not a_tag.get("href"):
                    continue
                href = _absolute_url(a_tag["href"])
                if not href or href == series_url or href in seen_urls:
                    continue
                seen_urls.add(href)

                title_tag = b.find("h3") or a_tag
                raw_title = title_tag.get_text(strip=True) if title_tag else ""
                if not raw_title:
                    img_tag = b.find("img")
                    raw_title = img_tag.get("alt", "") if img_tag else ""
                if not raw_title:
                    continue

                poster = _extract_poster_url(b)

                # Quality
                quality = "HD"
                ribbon = b.find("div", class_="ribbon")
                if ribbon:
                    quality = ribbon.get_text(strip=True).upper()
                else:
                    q_match = re.search(
                        r"\b(1080p|720p|480p|2160p|4K|BluRay|WEB-DL|HDTC|CAM|HDRIP|CAMRip)\b",
                        raw_title,
                        re.I,
                    )
                    if q_match:
                        quality = q_match.group(1).upper()

                # Episode number extraction
                ep_match = re.search(r"(?:الحلقة|حلقة)\s*(\d+)", raw_title)
                if ep_match:
                    ep_num = ep_match.group(1)
                else:
                    num_m = re.search(r"\b(\d+)\b", raw_title)
                    ep_num = num_m.group(1) if num_m else str(idx + 1)

                display_title = clean_title(raw_title) or raw_title
                if is_assembly and not any(char.isdigit() for char in display_title) and str(ep_num):
                    display_title = f"{display_title} {ep_num}"

                ep_type = "movie" if is_assembly else "episode"

                episodes.append({
                    "title": display_title,
                    "raw_title": raw_title,
                    "url": href,
                    "poster": poster,
                    "backdrop": poster,
                    "episode_number": str(ep_num),
                    "quality": quality,
                    "rating": "N/A",
                    "type": ep_type,
                })
        else:
            for idx, a in enumerate(soup.find_all("a", href=True)):
                txt = a.get_text(strip=True)
                href = _absolute_url(a["href"])
                if not href or href == series_url or href in seen_urls:
                    continue
                if ("الحلقة" in txt or "حلقة" in txt) or is_assembly:
                    seen_urls.add(href)
                    ep_match = re.search(r"(?:الحلقة|حلقة)\s*(\d+)", txt)
                    ep_num = ep_match.group(1) if ep_match else str(idx + 1)
                    poster = _extract_poster_url(
                        a) or _extract_poster_url(soup)
                    episodes.append({
                        "title": clean_title(txt) or txt,
                        "raw_title": txt,
                        "url": href,
                        "poster": poster,
                        "backdrop": poster,
                        "episode_number": str(ep_num),
                        "quality": "HD",
                        "rating": "N/A",
                        "type": "movie" if is_assembly else "episode",
                    })
    except Exception as e:
        write_log(f"CimaLina get_series_episodes error: {e}")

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
        write_log(f"CimaLina fetching details: {movie_url}")
        resp = session.get(movie_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            return details

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")

        # Title
        t_tag = soup.find("div", class_="TitleMovie")
        h2 = t_tag.find("h2") if t_tag else soup.find("h2", itemprop="name")
        raw_title = h2.get_text(strip=True) if h2 else ""
        title = clean_title(raw_title)
        details["title"] = title or raw_title

        # Plot
        story_div = soup.find("div", class_="StoryMovie")
        if story_div:
            details["plot"] = story_div.get_text(" ", strip=True)

        # Poster
        poster_div = soup.find("div", class_="Poster")
        poster = ""
        if poster_div:
            poster = _extract_poster_url(poster_div)
        if not poster:
            og = soup.find("meta", property="og:image")
            if og and _is_valid_poster_url(og.get("content")):
                poster = _absolute_url(og.get("content"))
        if not poster and t_tag:
            poster = _extract_poster_url(t_tag)
        if not poster:
            poster = _extract_poster_url(soup)

        details["poster"] = poster
        details["backdrop"] = poster

        # Year
        year_match = re.search(r"\b(19\d{2}|20\d{2})\b", title)
        if year_match:
            details["year"] = year_match.group(1)

        # Quality
        ribbon = soup.find("div", class_="ribbon")
        if ribbon:
            details["quality"] = ribbon.get_text(strip=True).upper()
        else:
            q_match = re.search(
                r"\b(1080p|720p|480p|2160p|4K|BluRay|WEB-DL|HDTC|CAM|HDRIP|CAMRip)\b",
                title,
                re.I,
            )
            if q_match:
                details["quality"] = q_match.group(1).upper()

        # Meta (category + genres)
        meta_items = []
        if t_tag:
            cat_el = t_tag.select_one("li.category a")
            if cat_el:
                meta_items.append(cat_el.get_text(strip=True))
            for g in t_tag.select("li.genre a"):
                meta_items.append(g.get_text(strip=True))
        if meta_items:
            details["meta"] = ", ".join(dict.fromkeys(meta_items))

        # Parse hidden inputs for servers and downloads
        servers_val = None
        downloads_val = None
        for inp in soup.find_all("input", {"name": ["servers", "downloads"]}):
            if inp.get("name") == "servers":
                servers_val = inp.get("value", "")
            elif inp.get("name") == "downloads":
                downloads_val = inp.get("value", "")

        srv_dict = {}
        dl_dict = {}
        if servers_val:
            try:
                srv_dict = json.loads(base64.b64decode(
                    servers_val).decode("utf-8"))
            except Exception:
                pass
        if downloads_val:
            try:
                dl_dict = json.loads(base64.b64decode(
                    downloads_val).decode("utf-8"))
            except Exception:
                pass

        seen_links = set()

        # 1. Process watch servers
        for srv_name, srv_url in srv_dict.items():
            if not srv_url or not isinstance(srv_url, str):
                continue
            srv_url = srv_url.strip()
            if not srv_url.startswith("http"):
                continue

            # If megamax/share4max embed, perform Inertia partial query to get direct host mirrors
            has_mirrors = False
            is_multi_host = any(h in srv_url for h in ("megamax", "share4max"))
            if is_multi_host:
                try:
                    ih = {"Referer": movie_url,
                          "User-Agent": get_current_user_agent()}
                    ir = session.get(srv_url, headers=ih, timeout=10)
                    version = None
                    for s in re.findall(r'<script[^>]*>(.*?)</script>', ir.text, re.DOTALL):
                        if '"version":"' in s:
                            version = s.split('"version":"')[1].split('"')[0]
                            break
                    if not version:
                        m_ver = re.search(r'data-page="([^"]+)"', ir.text)
                        if m_ver:
                            version = json.loads(html.unescape(
                                m_ver.group(1))).get("version")

                    if version:
                        inertia_headers = {
                            "Referer": srv_url,
                            "User-Agent": get_current_user_agent(),
                            "X-Inertia": "true",
                            "X-Inertia-Version": version,
                            "X-Inertia-Partial-Component": "files/mirror/video",
                            "X-Inertia-Partial-Data": "streams",
                            "X-Requested-With": "XMLHttpRequest",
                            "Accept": "text/html, application/xhtml+xml",
                        }
                        r_st = session.get(
                            srv_url, headers=inertia_headers, timeout=10)
                        streams_data = (
                            r_st.json()
                            .get("props", {})
                            .get("streams", {})
                            .get("data", [])
                        )
                        for group in streams_data:
                            label = group.get("label", "HD")
                            res = group.get("resolution", "")
                            for m in group.get("mirrors", []):
                                m_link = m.get("link", "")
                                if m_link.startswith("//"):
                                    m_link = "https:" + m_link
                                if not m_link.startswith("http"):
                                    continue
                                driver = m.get("driver") or m.get(
                                    "symbol") or "Stream"
                                if m_link not in seen_links:
                                    has_mirrors = True
                                    seen_links.add(m_link)
                                    write_log(
                                        f"CimaLina found stream mirror: [{label} - {driver}] -> {m_link}"
                                    )
                                    details["options"].append({
                                        "quality": f"[{label}] {driver.title()}",
                                        "watch_url": m_link,
                                        "download_url": None,
                                        "size": res or label,
                                    })
                except Exception as ie:
                    write_log(f"CimaLina Inertia mirror query error: {ie}")

            # If multi-host container (share4max/megamax) already provided direct mirrors, do not add raw container
            if is_multi_host and has_mirrors:
                continue

            # Also provide the main server as a fallback option if not already added
            if srv_url not in seen_links:
                seen_links.add(srv_url)
                write_log(
                    f"CimaLina found watch link: [{srv_name}] -> {srv_url}")
                details["options"].append({
                    "quality": f"Watch ({srv_name})",
                    "watch_url": srv_url,
                    "download_url": None,
                    "size": "سيرفر مشاهدة",
                })

        # 2. Process download servers
        for dl_name, dl_url in dl_dict.items():
            if not dl_url or not isinstance(dl_url, str):
                continue
            dl_url = dl_url.strip()
            if not dl_url.startswith("http"):
                continue

            # Skip share4max/megamax from download options if direct options/mirrors exist
            if any(h in dl_url for h in ("megamax", "share4max")) and details["options"]:
                continue

            can_stream = any(h in dl_url.lower() for h in (
                "mp4upload", "workupload", "mediafire", "pixeldrain", "byse", "mixdrop", "doodstream"
            ))
            if dl_url not in seen_links:
                seen_links.add(dl_url)
                write_log(
                    f"CimaLina found download link: [{dl_name}] -> {dl_url}")
                details["options"].append({
                    "quality": f"Download ({dl_name})",
                    "watch_url": dl_url if can_stream else None,
                    "download_url": dl_url,
                    "size": "تحميل",
                })

        write_log(
            f"CimaLina ItemDetailScreen loaded {len(details['options'])} options for '{details['title']}'"
        )

    except Exception as e:
        write_log(f"CimaLina get_movie_details error: {e}")

    return details


def get_video_stream_url(watch_page_url):
    try:
        write_log(f"CimaLina resolving watch link: {watch_page_url}")
        parser = LiteUrlParser(session=session)
        resolved = parser.resolve(watch_page_url)
        if resolved:
            s_url = resolved.get("stream_url") if isinstance(
                resolved, dict) else resolved
            write_log(f"CimaLina watch link successfully resolved: {s_url}")
            return resolved
        else:
            write_log(
                f"CimaLina watch link resolution FAILED (unsupported or broken): {watch_page_url}"
            )
    except Exception as e:
        write_log(
            f"CimaLina get_video_stream_url error: {e} for {watch_page_url}")
    return watch_page_url


def get_direct_file_url(download_page_url):
    try:
        write_log(f"CimaLina resolving download link: {download_page_url}")
        parser = LiteUrlParser(session=session)
        resolved = parser.resolve(download_page_url)
        if resolved and isinstance(resolved, dict):
            direct = resolved.get("stream_url", download_page_url)
            write_log(
                f"CimaLina download link successfully resolved: {direct}")
            return direct
        else:
            write_log(
                f"CimaLina direct download link returned as-is: {download_page_url}")
    except Exception as e:
        write_log(
            f"CimaLina get_direct_file_url error: {e} for {download_page_url}")
    return download_page_url


def search(query):
    items = []
    try:
        search_url = f"{BASE_URL}/?s={urllib.parse.quote(query)}"
        write_log(f"CimaLina searching: {search_url}")
        resp = session.get(search_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            return items

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")
        items = _parse_item_blocks(soup)
    except Exception as e:
        write_log(f"CimaLina search error: {e}")
    return items


resolve_watch_link = get_video_stream_url
resolve_download_link = get_direct_file_url
