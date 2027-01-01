import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://egydead.boutique"
FALLBACK_URL = "https://egydead.link"

session = requests.Session()
_discovered_base = None


def get_base_url():
    global _discovered_base
    if _discovered_base:
        return _discovered_base
    ua = get_current_user_agent()
    candidates = (BASE_URL, FALLBACK_URL, "https://egydead.live")
    headers = {
        "User-Agent": ua,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "ar,en-US;q=0.7,en;q=0.3",
    }
    for candidate in candidates:
        try:
            req_headers = dict(headers)
            req_headers["Referer"] = f"{candidate}/"
            r = session.get(candidate, headers=req_headers, timeout=5, allow_redirects=True)
            if r.status_code == 200 and len(r.text) > 10000:
                parsed = urllib.parse.urlparse(r.url)
                if parsed.scheme and parsed.netloc:
                    _discovered_base = f"{parsed.scheme}://{parsed.netloc}"
                    write_log(f"EgyDead active domain: {_discovered_base}")
                    return _discovered_base
        except Exception:
            pass
    _discovered_base = BASE_URL
    return _discovered_base


def get_headers():
    base = _discovered_base or BASE_URL
    return {
        "User-Agent": get_current_user_agent(),
        "Referer": f"{base}/",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "ar,en-US;q=0.7,en;q=0.3",
    }


def _absolute_url(url, base=None):
    if not url:
        return ""
    if url.startswith("//"):
        return "https:" + url
    base = base or get_base_url()
    if url.startswith("/"):
        return urllib.parse.urljoin(f"{base}/", url)
    return url


CATEGORIES = [
    # General Latest
    {
        "title": "أحدث الأفلام (Latest Movies)",
        "url": f"{BASE_URL}/movies/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أحدث المسلسلات (Latest Series)",
        "url": f"{BASE_URL}/series/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    # Movies (من القائمة)
    {
        "title": "افلام اجنبي",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%ac%d9%86%d8%a8%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام عربي",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%b9%d8%b1%d8%a8%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام هندي",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d9%87%d9%86%d8%af%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام تركية",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%aa%d8%b1%d9%83%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "افلام اسيوية",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%b3%d9%8a%d9%88%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    # Series (من القائمة)
    {
        "title": "مسلسلات اجنبي",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a7%d8%ac%d9%86%d8%a8%d9%8a/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات عربي",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%b9%d8%b1%d8%a8%d9%8a/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات تركية",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%aa%d8%b1%d9%83%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات انمي",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a7%d9%86%d9%85%d9%8a/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات هندية",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d9%87%d9%86%d8%af%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات مدبلجة",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d9%85%d8%af%d8%a8%d9%84%d8%ac%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات اسيوية",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a7%d8%b3%d9%8a%d9%88%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "رمضان 2022",
        "url": f"{BASE_URL}/category/%d8%b1%d9%85%d8%b6%d8%a7%d9%86-2022/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات رمضان 2023",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%b1%d9%85%d8%b6%d8%a7%d9%86-2023/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات رمضان 2024",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%b1%d9%85%d8%b6%d8%a7%d9%86-2024/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات رمضان 2025",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%b1%d9%85%d8%b6%d8%a7%d9%86-2025/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات رمضان 2026",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%b1%d9%85%d8%b6%d8%a7%d9%86-2026/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    # Direct Links (من القائمة)
    {
        "title": "عروض مصارعة",
        "url": f"{BASE_URL}/category/%d8%b9%d8%b1%d9%88%d8%b6-%d9%85%d8%b5%d8%a7%d8%b1%d8%b9%d8%a9/",
        "type": "movie",
        "logo": "cat_mix_logo.png",
    },
    {
        "title": "برامج تلفزيونية",
        "url": f"{BASE_URL}/category/%d8%a8%d8%b1%d8%a7%d9%85%d8%ac-%d8%aa%d9%84%d9%81%d8%b2%d9%8a%d9%88%d9%86%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_tvshow_logo.png",
    },
]

_cached_categories = None


def get_categories():
    global _cached_categories
    if _cached_categories:
        return _cached_categories

    base = get_base_url()
    try:
        r = session.get(base, headers=get_headers(), timeout=8)
        if r.status_code == 200:
            soup = BeautifulSoup(r.text, "html.parser")

            # 1. Primary: Extract directly from <nav class="mainMenu">
            nav = soup.find("nav", class_="mainMenu")
            if nav:
                ul = nav.find("ul", class_="menu") or nav.find("ul")
                if ul:
                    dynamic_cats = []
                    seen_urls = set()
                    latest_movies = None
                    latest_series = None
                    movie_cats = []
                    series_cats = []
                    other_cats = []

                    for li in ul.find_all("li", recursive=False):
                        parent_a = li.find("a", recursive=False) or li.find("a")
                        if not parent_a:
                            continue

                        p_text = parent_a.get_text(strip=True)
                        p_href = _normalize_item_url(parent_a.get("href", ""), base)

                        # Skip Home link
                        if "الرئيسية" in p_text or p_href.rstrip("/") == base.rstrip("/"):
                            continue

                        sub_ul = li.find(["ul", "div"])

                        if "افلام" in p_text or "/movies" in p_href:
                            latest_movies = {
                                "title": "أحدث الأفلام (Latest Movies)",
                                "url": p_href,
                                "type": "movie",
                                "logo": "cat_movies_logo.png",
                            }
                            if sub_ul:
                                for sub_a in sub_ul.find_all("a", href=True):
                                    s_title = sub_a.get_text(strip=True)
                                    s_url = _normalize_item_url(sub_a["href"], base)
                                    if s_url and s_url not in seen_urls:
                                        seen_urls.add(s_url)
                                        movie_cats.append({
                                            "title": s_title,
                                            "url": s_url,
                                            "type": "movie",
                                            "logo": "cat_movies_logo.png",
                                        })
                        elif "مسلسلات" in p_text or "/series" in p_href:
                            latest_series = {
                                "title": "أحدث المسلسلات (Latest Series)",
                                "url": p_href,
                                "type": "series",
                                "logo": "cat_series_logo.png",
                            }
                            if sub_ul:
                                for sub_a in sub_ul.find_all("a", href=True):
                                    s_title = sub_a.get_text(strip=True)
                                    s_url = _normalize_item_url(sub_a["href"], base)
                                    if s_url and s_url not in seen_urls:
                                        seen_urls.add(s_url)
                                        series_cats.append({
                                            "title": s_title,
                                            "url": s_url,
                                            "type": "series",
                                            "logo": "cat_series_logo.png",
                                        })
                        else:
                            is_series = any(k in p_text for k in ("برامج", "مسلسل", "انمي"))
                            logo = "cat_tvshow_logo.png" if "برامج" in p_text else (
                                "cat_mix_logo.png" if "مصارعة" in p_text else "cat_movies_logo.png"
                            )
                            if p_href and p_href not in seen_urls:
                                seen_urls.add(p_href)
                                other_cats.append({
                                    "title": p_text,
                                    "url": p_href,
                                    "type": "series" if is_series else "movie",
                                    "logo": logo,
                                })

                    if latest_movies:
                        dynamic_cats.append(latest_movies)
                    if latest_series:
                        dynamic_cats.append(latest_series)
                    dynamic_cats.extend(movie_cats)
                    dynamic_cats.extend(series_cats)
                    dynamic_cats.extend(other_cats)

                    if len(dynamic_cats) >= 10:
                        _cached_categories = dynamic_cats
                        write_log(f"EgyDead dynamically extracted {len(_cached_categories)} categories from nav.mainMenu")
                        return _cached_categories

            # 2. Secondary fallback: parse from #slideMenu if nav.mainMenu was missing
            slide_menu = soup.find("div", id="slideMenu")
            if slide_menu:
                dynamic_cats = [
                    {
                        "title": "أحدث الأفلام (Latest Movies)",
                        "url": _normalize_item_url(f"{base}/movies/", base),
                        "type": "movie",
                        "logo": "cat_movies_logo.png",
                    },
                    {
                        "title": "أحدث المسلسلات (Latest Series)",
                        "url": _normalize_item_url(f"{base}/series/", base),
                        "type": "series",
                        "logo": "cat_series_logo.png",
                    },
                ]

                # Parse details sections (افلام & مسلسلات)
                for details in slide_menu.find_all("details"):
                    summary = details.find("summary")
                    section_title = summary.get_text(strip=True) if summary else ""
                    is_series_sec = "مسلسلات" in section_title or "مسلسل" in section_title

                    for a in details.find_all("a", href=True):
                        link = _normalize_item_url(a["href"], base)
                        title = a.get_text(strip=True)
                        if not title or link == base or link == f"{base}/":
                            continue

                        is_series = is_series_sec or any(k in title for k in ("مسلسل", "مسلسلات", "انمي", "رمضان"))
                        logo = "cat_series_logo.png" if is_series else "cat_movies_logo.png"
                        dynamic_cats.append({
                            "title": title,
                            "url": link,
                            "type": "series" if is_series else "movie",
                            "logo": logo,
                        })

                # Parse direct links (.direct-link)
                menu_body = slide_menu.find("div", class_="menu-body")
                if menu_body:
                    for a in menu_body.find_all("a", class_="direct-link", href=True):
                        link = _normalize_item_url(a["href"], base)
                        title = a.get_text(strip=True)
                        if not title or "الرئيسية" in title or link == base or link == f"{base}/":
                            continue
                        logo = "cat_tvshow_logo.png" if "برامج" in title else "cat_mix_logo.png"
                        dynamic_cats.append({
                            "title": title,
                            "url": link,
                            "type": "series" if "برامج" in title else "movie",
                            "logo": logo,
                        })

                if len(dynamic_cats) >= 15:
                    _cached_categories = dynamic_cats
                    write_log(f"EgyDead dynamically extracted {len(_cached_categories)} categories from slideMenu")
                    return _cached_categories
    except Exception as e:
        write_log(f"EgyDead dynamic categories extraction error: {e}")

    # Fallback with base url normalized
    normalized_cats = []
    for c in CATEGORIES:
        c_copy = dict(c)
        c_copy["url"] = _normalize_item_url(c_copy["url"], base)
        normalized_cats.append(c_copy)
    _cached_categories = normalized_cats
    return _cached_categories


def clean_title(title):
    if not title:
        return ""
    t = str(title).strip()
    # Normalize unicode spaces & non-breaking spaces
    t = re.sub(r"[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]", " ", t)

    # 1. Strip leading common prefixes
    prefix_pat = r"^(?:(?:مشاهدة\s+(?:و\s*تحميل\s+)?)?|(?:تحميل\s+)?)?(?:فيلم|فلم|مسلسل|انمي|أنمي|برنامج|كرتون|سلسلة|عرض)\s+"
    changed = True
    while changed:
        before = t
        t = re.sub(prefix_pat, "", t, flags=re.I).strip()
        t = re.sub(r"^(?:مشاهدة\s+(?:و\s*تحميل\s+)?|تحميل\s+)", "", t, flags=re.I).strip()
        changed = (t != before)

    # 2. Iteratively strip trailing common suffixes / badges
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


def _normalize_item_url(url, base=None):
    if not url:
        return ""
    base = base or get_base_url()
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme and parsed.netloc:
        target_parsed = urllib.parse.urlparse(base)
        return urllib.parse.urlunparse((
            target_parsed.scheme,
            target_parsed.netloc,
            parsed.path,
            parsed.params,
            parsed.query,
            parsed.fragment
        ))
    return _absolute_url(url, base)


def get_items_list(page_url):
    items = []
    base = get_base_url()
    real_url = _normalize_item_url(page_url, base)
    try:
        response = session.get(real_url, headers=get_headers(), timeout=10)
        if response.status_code != 200:
            write_log(f"EgyDead get_items_list HTTP {response.status_code} for {real_url}")
            return items

        soup = BeautifulSoup(response.text, "html.parser")
        containers = soup.find_all("li", class_="movieItem")
        if not containers:
            containers = soup.find_all(
                ["div", "article", "li"],
                class_=lambda c: c and any(k in str(c).lower() for k in ("movie", "post-item", "item"))
            )

        for el in containers:
            a_tag = el.find("a")
            if not a_tag or not a_tag.get("href"):
                continue

            link = _normalize_item_url(a_tag["href"], base)
            if not link or any(k in link for k in ("/page/dmca", "/contact", "/page/privacy", "/category/")):
                continue

            # Poster: prefer data-bg, then img src/data-src/data-lazy-src
            poster = ""
            bg_el = el.find(attrs={"data-bg": True})
            if bg_el and bg_el.get("data-bg"):
                poster = bg_el["data-bg"]
            if not poster:
                img_tag = el.find("img")
                if img_tag:
                    poster = img_tag.get("data-src") or img_tag.get("data-lazy-src") or img_tag.get("src") or ""
            poster = _absolute_url(poster, base)

            # Title
            title = ""
            t_el = el.find(["p", "h1", "h2", "h3", "h4", "span", "div"], class_=lambda c: c and "title" in str(c).lower())
            if t_el:
                title = t_el.get_text(strip=True)
            if not title:
                title = a_tag.get("title", "")
            if not title:
                title = a_tag.get_text(strip=True)

            # Quality
            quality = "HD"
            q_el = el.find(class_=lambda c: c and "quality" in str(c).lower())
            if q_el:
                quality = q_el.get_text(strip=True)
            else:
                q_match = re.search(r"\b(1080p|720p|480p|2160p|4K|BluRay|WEB-DL|HDTC|CAM)\b", title, re.I)
                if q_match:
                    quality = q_match.group(1).upper()

            # Year
            year = "N/A"
            ep_b = el.find(class_=lambda c: c and any(k in str(c).lower() for k in ("ep-badge", "badge", "year")))
            if ep_b:
                y_m = re.search(r"\b(19\d{2}|20\d{2})\b", ep_b.get_text(strip=True))
                if y_m:
                    year = y_m.group(1)
            if year == "N/A":
                year_match = re.search(r"\b(19\d{2}|20\d{2})\b", title)
                if year_match:
                    year = year_match.group(1)

            # Rating
            rating = "N/A"
            r_el = el.find(class_=lambda c: c and any(k in str(c).lower() for k in ("rating", "rate", "imdb")))
            if r_el:
                r_text = r_el.get_text(strip=True)
                r_match = re.search(r"(\d+(?:\.\d+)?)", r_text)
                if r_match:
                    rating = r_match.group(1)

            # Type
            is_series = any(k in link for k in ("/series/", "/season/", "/series-category/")) or any(k in title for k in ("مسلسل", "الموسم", "انمي"))
            is_episode = "/episode/" in link or any(k in link for k in ("الحلقة", "%d8%a7%d9%84%d8%ad%d9%84%d9%82%d8%a9"))
            item_type = "episode" if is_episode else ("series" if is_series else "movie")

            clean_t = clean_title(title)
            items.append({
                "title": clean_t or title,
                "url": link,
                "poster": poster,
                "type": item_type,
                "quality": quality,
                "rating": rating,
                "year": year,
            })

        # Pagination
        pag = soup.find(["div", "ul", "nav"], class_=lambda c: c and any(k in str(c).lower() for k in ("page", "pagination", "paging", "nav-links")))
        if pag:
            next_a = None
            for a in pag.find_all("a", href=True):
                txt = a.get_text(strip=True)
                if any(k in txt for k in ("التالي", "التالى", "next", "›", "»")):
                    next_a = a
                    break
            if not next_a:
                next_a = pag.find("a", rel="next")
            if next_a and next_a.get("href"):
                next_url = _normalize_item_url(next_a["href"], base)
                items.append({
                    "title": "الصفحة التالية »",
                    "url": next_url,
                    "poster": "next.png",
                    "type": "pagination",
                    "direction": "next",
                })
    except Exception as e:
        write_log(f"EgyDead get_items_list exception: {e}")

    return items


def get_series_episodes(series_url):
    episodes = []
    seen = set()
    base = get_base_url()
    real_url = _normalize_item_url(series_url, base)
    try:
        response = session.get(real_url, headers=get_headers(), timeout=10)
        if response.status_code != 200:
            return episodes

        soup = BeautifulSoup(response.text, "html.parser")

        # 1. Check for season links in the page
        season_links = []
        for a in soup.find_all("a", href=True):
            href = _normalize_item_url(a["href"], base)
            txt = a.get_text(strip=True)
            if any(k in txt for k in ("موسم", "الموسم")) and any(k in href for k in ("/series/", "/season/")):
                if href not in [s[0] for s in season_links] and href != real_url:
                    season_links.append((href, txt))

        if season_links:
            for s_url, s_title in season_links:
                try:
                    sr = session.get(s_url, headers=get_headers(), timeout=8)
                    ssoup = BeautifulSoup(sr.text, "html.parser")
                    ep_box = ssoup.find("div", class_="episodes-selector-box") or ssoup.find("div", class_="episodes-row")
                    if ep_box:
                        m_s = re.search(r"(الموسم\s+\S+|موسم\s+\d+)", s_title)
                        clean_s_title = m_s.group(1) if m_s else s_title
                        for a in ep_box.find_all("a", href=True):
                            h = _normalize_item_url(a["href"], base)
                            if h not in seen:
                                seen.add(h)
                                ep_txt = a.get_text(strip=True)
                                episodes.append({
                                    "title": f"{clean_s_title} - {ep_txt}",
                                    "url": h,
                                    "poster": "",
                                    "type": "episode",
                                    "quality": "HD",
                                    "rating": "N/A",
                                })
                except Exception:
                    pass
            if episodes:
                return episodes

        # 2. Directly find episodes in episodes-selector-box or episodes-row
        ep_box = soup.find("div", class_="episodes-selector-box") or soup.find("div", class_="episodes-row")
        if ep_box:
            for a in ep_box.find_all("a", href=True):
                h = _normalize_item_url(a["href"], base)
                if h not in seen and not any(k in h for k in ("/page/", "/category/", "/series-category/")):
                    seen.add(h)
                    ep_txt = a.get_text(strip=True)
                    episodes.append({
                        "title": ep_txt or "الحلقة",
                        "url": h,
                        "poster": "",
                        "type": "episode",
                        "quality": "HD",
                        "rating": "N/A",
                    })
            if episodes:
                return episodes

        # 3. Fallback: all links that look like episodes (/الحلقة-/)
        for a in soup.find_all("a", href=True):
            h = _normalize_item_url(a["href"], base)
            if any(k in h for k in ("الحلقة", "episode", "%d8%a7%d9%84%d8%ad%d9%84%d9%82%d8%a9")) and h not in seen:
                seen.add(h)
                episodes.append({
                    "title": a.get_text(strip=True) or "Episode",
                    "url": h,
                    "poster": "",
                    "type": "episode",
                    "quality": "HD",
                    "rating": "N/A",
                })
    except Exception as e:
        write_log(f"EgyDead get_series_episodes exception: {e}")

    return episodes


def get_movie_details(movie_url):
    details = {
        "title": "EgyDead Stream",
        "poster": "",
        "backdrop": "",
        "plot": "",
        "story": "",
        "meta": "",
        "category": "N/A",
        "genre": "N/A",
        "year": "N/A",
        "quality": "HD",
        "rating": "N/A",
        "options": [],
        "download_options": [],
    }

    base = get_base_url()
    real_url = _normalize_item_url(movie_url, base)
    try:
        response = session.get(real_url, headers=get_headers(), timeout=10)
        if response.status_code != 200:
            return details

        soup = BeautifulSoup(response.text, "html.parser")

        # Title
        t_el = soup.find("div", class_=lambda c: c and any(k in str(c).lower() for k in ("singletitle", "single-title", "entry-title")))
        if not t_el:
            for h in soup.find_all(["h1", "h2"]):
                txt = h.get_text(strip=True)
                if txt and not any(k in txt for k in ("شاهد ايضا", "شاهد أيضاً", "سيرفرات", "روابط", "تحميل")):
                    t_el = h
                    break
        if not t_el and soup.title:
            t_el = soup.title

        if t_el:
            raw_title = t_el.get_text(strip=True)
            raw_title = re.sub(r"\s*[-|]\s*ايجي\s*ديد.*", "", raw_title, flags=re.I).strip()
            details["title"] = clean_title(raw_title)
        else:
            raw_title = ""

        # Poster
        p_el = soup.find("div", class_="single-thumbnail")
        if p_el:
            img = p_el.find("img")
            if img:
                details["poster"] = _absolute_url(img.get("src") or img.get("data-src") or "", base)
        if not details["poster"]:
            og_img = soup.find("meta", property="og:image")
            if og_img and og_img.get("content"):
                details["poster"] = _absolute_url(og_img["content"], base)
        details["backdrop"] = details["poster"]

        # Plot / Story from <div class="extra-content"><span>القصه</span><p>...</p></div>
        extra_el = soup.find("div", class_="extra-content")
        if extra_el:
            p_el = extra_el.find("p")
            if p_el:
                details["plot"] = p_el.get_text(strip=True)
            else:
                clone = BeautifulSoup(str(extra_el), "html.parser")
                for sp in clone.find_all("span"):
                    sp.decompose()
                details["plot"] = clone.get_text(strip=True)
        elif soup.find("div", class_="singleStory"):
            details["plot"] = soup.find("div", class_="singleStory").get_text(strip=True)
        details["story"] = details["plot"]

        # Metadata from <div class="LeftBox">
        left_box = soup.find("div", class_="LeftBox")
        if left_box:
            for li in left_box.find_all("li"):
                txt = li.get_text()
                if "القسم" in txt:
                    a = li.find("a")
                    if a:
                        details["category"] = a.get_text(strip=True)
                elif "النوع" in txt or "نوع" in txt:
                    genres = [a.get_text(strip=True) for a in li.find_all("a", href=lambda h: h and ("/genre/" in h or "/type/" in h))]
                    if not genres:
                        genres = [a.get_text(strip=True) for a in li.find_all("a")]
                    if genres:
                        details["genre"] = ", ".join(genres)
                elif "السنه" in txt or "السنة" in txt:
                    y_m = re.search(r"\b(19\d{2}|20\d{2})\b", txt)
                    if y_m:
                        details["year"] = y_m.group(1)
                elif "الجودة" in txt or "جودة" in txt:
                    q_m = re.search(r"\b(1080p|720p|480p|2160p|4K|BluRay|WEB-DL|HDTC|CAM|HD)\b", txt, re.I)
                    if q_m:
                        details["quality"] = q_m.group(1).upper()

        if details["year"] == "N/A":
            y_m = re.search(r"\b(19\d{2}|20\d{2})\b", raw_title or details["title"])
            if y_m:
                details["year"] = y_m.group(1)

        if details["quality"] == "HD":
            q_m = re.search(r"\b(1080p|720p|480p|2160p|4K|BluRay|WEB-DL|HDTC|CAM)\b", details.get("plot", "") + " " + raw_title, re.I)
            if q_m:
                details["quality"] = q_m.group(1).upper()

        # Build meta string for UI (ItemDetailScreen widget name="meta")
        meta_parts = []
        if details.get("year") and details["year"] != "N/A":
            meta_parts.append(details["year"])
        if details.get("quality") and details["quality"] != "N/A":
            meta_parts.append(details["quality"])
        if details.get("category") and details["category"] != "N/A":
            meta_parts.append(details["category"])
        if details.get("genre") and details["genre"] != "N/A":
            meta_parts.append(details["genre"])
        if details.get("rating") and details["rating"] != "N/A":
            meta_parts.append(f"{details['rating']} ★")
        details["meta"] = " • ".join(meta_parts) if meta_parts else (details.get("quality") or "HD")

        # Watch Servers from <div class="watchAreaMaster"> & Download Servers from <div class="downloadMaster">
        watch_area = soup.find("div", class_="watchAreaMaster")
        dl_area = soup.find("div", class_="downloadMaster")

        # If not present on current page, fetch watch page via watch-btn-link or ?watch=1
        if not watch_area or not dl_area:
            watch_now_btn = soup.find("a", class_="watch-btn-link")
            if watch_now_btn and watch_now_btn.get("href"):
                watch_page_url = _normalize_item_url(watch_now_btn["href"], base)
            else:
                watch_page_url = real_url.rstrip("/") + "/?watch=1"

            watch_headers = dict(get_headers())
            watch_headers["Referer"] = real_url
            rw = session.get(watch_page_url, headers=watch_headers, timeout=10)
            if rw.status_code == 200:
                wsoup = BeautifulSoup(rw.text, "html.parser")
                if not watch_area:
                    watch_area = wsoup.find("div", class_="watchAreaMaster")
                if not dl_area:
                    dl_area = wsoup.find("div", class_="downloadMaster")

        # Parse watch servers from <div class="watchAreaMaster">
        if watch_area:
            for li in watch_area.find_all("li"):
                link = li.get("data-watch") or li.get("data-link")
                srv_name = li.get_text(strip=True) or "Server"
                if link and not any(opt["watch_url"] == link for opt in details["options"]):
                    details["options"].append({
                        "title": srv_name,
                        "quality": srv_name,
                        "watch_url": link,
                    })

            for ifr in watch_area.find_all("iframe"):
                src = ifr.get("src") or ifr.get("data-src")
                if src and "youtube.com" not in src:
                    if not any(opt["watch_url"] == src for opt in details["options"]):
                        details["options"].append({
                            "title": "Main Player (Govid)",
                            "quality": "Main Player (Govid)",
                            "watch_url": src,
                        })

        # Parse download servers from <div class="downloadMaster">
        if dl_area:
            for li in dl_area.find_all("li"):
                name_el = li.find("span", class_="ser-name")
                qual_el = li.find("div", class_="server-info")
                a_el = li.find("a", href=True)
                if a_el and a_el["href"]:
                    srv_title = (name_el.get_text(strip=True) if name_el else "Server") + (
                        " (" + qual_el.get_text(strip=True) + ")" if qual_el else ""
                    )
                    dl_url = a_el["href"]
                    details["download_options"].append({
                        "title": srv_title,
                        "quality": srv_title,
                        "download_url": dl_url,
                    })
                    # Also add playable streaming hosts to watch options
                    if any(h in dl_url.lower() for h in ("uqload", "voe", "vidara", "vinovo", "derricknationtop", "dstyladsg")):
                        if not any(opt["watch_url"] == dl_url for opt in details["options"]):
                            details["options"].append({
                                "title": srv_title,
                                "quality": srv_title,
                                "watch_url": dl_url,
                            })

        # Fallback to direct iframe if still no options
        if not details["options"]:
            for ifr in soup.find_all("iframe"):
                src = ifr.get("src") or ifr.get("data-src")
                if src and "youtube.com" not in src:
                    details["options"].append({
                        "title": "Main Player",
                        "quality": "Main Player",
                        "watch_url": src,
                    })

    except Exception as e:
        write_log(f"EgyDead get_movie_details exception: {e}")

    return details


def get_video_stream_url(watch_url):
    write_log(f"EgyDead resolving watch link: {watch_url}")
    parser = LiteUrlParser(session=session)
    res = parser.resolve(watch_url, referer=get_base_url())
    if isinstance(res, dict):
        write_log(f"EgyDead watch link successfully resolved: {res.get('stream_url')}")
    else:
        write_log(f"EgyDead watch link resolved: {res}")
    return res


def get_direct_file_url(download_url):
    write_log(f"EgyDead resolving download link: {download_url}")
    parser = LiteUrlParser(session=session)
    res = parser.resolve(download_url, referer=get_base_url())
    if isinstance(res, dict):
        return res.get("stream_url", "")
    return res or ""


def get_search_url(query):
    if not query:
        return ""
    base = get_base_url()
    return f"{base}/?s={urllib.parse.quote(str(query).strip())}"


def search(query):
    url = get_search_url(query)
    return get_items_list(url) if url else []
