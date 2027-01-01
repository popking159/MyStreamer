import base64
import re
import urllib.parse
from bs4 import BeautifulSoup
import requests
import urllib3

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

# Suppress insecure SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

BASE_URL = "https://aloytv.ink"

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
    return urllib.parse.urljoin(f"{BASE_URL}/", url)


def _is_valid_poster_url(url):
    if not url or not isinstance(url, str):
        return False
    u = url.strip().lower()
    if not u or u.startswith("data:") or "javascript:" in u:
        return False
    if any(k in u for k in ("cover.jpg", "placeholder", "loading", "blank", "1x1.png", "spinner", "logo")):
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
        r"\s+بجودة\s+عالية(?:\s+|$)",
        r"\s+كامل\s+HD(?:\s+|$)",
        r"\s+كاملة\s+HD(?:\s+|$)",
        r"\s+HD(?:\s+|$)",
    ]
    for pat in patterns:
        t = re.sub(pat, " ", t, flags=re.I)

    t = re.sub(r"\s+", " ", t).strip()
    return t


def _extract_slug(url):
    if not url:
        return ""
    u = str(url).strip().rstrip("/")
    m = re.search(r"/watch/([^/]+)/servers", u)
    if m:
        return m.group(1)
    m = re.search(r"/download/([^/]+)", u)
    if m:
        return m.group(1)
    m = re.search(r"/series/([^/]+)", u)
    if m:
        return m.group(1)
    m = re.search(r"aloytv\.cam/([^/]+)", u)
    if m:
        return m.group(1)
    parts = [p for p in u.split("/") if p]
    return parts[-1] if parts else ""


def _to_watch_servers_url(url):
    if not url:
        return ""
    u = str(url).strip()
    if "/watch/" in u and "/servers" in u:
        return u
    slug = _extract_slug(u)
    return f"{BASE_URL}/watch/{slug}/servers/"


def _to_download_url(url):
    if not url:
        return ""
    u = str(url).strip()
    if "/download/" in u:
        return u
    slug = _extract_slug(u)
    return f"{BASE_URL}/download/{slug}/"


def get_categories():
    """AlooyTV categories list, excluding live TV channels."""
    return [
        {"title": "كل المحتوى (All Content)", "url": f"{BASE_URL}/all-content/"},
        {"title": "أفلام (Movies)", "url": f"{BASE_URL}/films/"},
        {"title": "مسلسلات (Series)", "url": f"{BASE_URL}/seriestv/"},
        {"title": "أحدث الحلقات (Latest Episodes)", "url": f"{BASE_URL}/episodestv/"},
        {"title": "أفلام أجنبية (Foreign Movies)", "url": f"{BASE_URL}/category/افلام-اجنبية/"},
        {"title": "أفلام أجنبية 2026", "url": f"{BASE_URL}/category/افلام-اجنبية-2026/"},
        {"title": "أفلام أجنبية 2025", "url": f"{BASE_URL}/category/افلام-اجنبية-2025/"},
        {"title": "أفلام عربية (Arabic Movies)", "url": f"{BASE_URL}/category/افلام-عربي/"},
        {"title": "أفلام تركية (Turkish Movies)", "url": f"{BASE_URL}/category/افلام-تركية/"},
        {"title": "أفلام آسيوية (Asian Movies)", "url": f"{BASE_URL}/category/افلام-اسيوي/"},
        {"title": "أفلام هندية (Indian Movies)", "url": f"{BASE_URL}/category/افلام-هندية/"},
        {"title": "أفلام مدبلجة (Dubbed Movies)", "url": f"{BASE_URL}/category/افلام-مدبلجة/"},
        {"title": "أفلام كرتون (Animation Movies)", "url": f"{BASE_URL}/category/افلام-كرتون/"},
        {"title": "مسلسلات عربية (Arabic Series)", "url": f"{BASE_URL}/category/مسلسلات-عربية/"},
        {"title": "مسلسلات تركية مترجمة", "url": f"{BASE_URL}/category/مسلسلات-تركية-مترجمة/"},
        {"title": "مسلسلات تركية مدبلجة", "url": f"{BASE_URL}/category/مسلسلات-تركية-مدبلجة/"},
        {"title": "مسلسلات أجنبية (Foreign Series)", "url": f"{BASE_URL}/category/مسلسلات-اجنبية/"},
        {"title": "مسلسلات آسيوية (Asian Series)", "url": f"{BASE_URL}/category/مسلسلات-اسيوية/"},
        {"title": "مسلسلات مصرية (Egyptian Series)", "url": f"{BASE_URL}/category/مسلسلات-مصرية/"},
        {"title": "مسلسلات هندية (Indian Series)", "url": f"{BASE_URL}/category/مسلسلات-هندية/"},
        {"title": "مسلسلات كرتون (Animation Series)", "url": f"{BASE_URL}/category/مسلسلات-كرتون/"},
        {"title": "مسلسلات رمضان 2026", "url": f"{BASE_URL}/category/مسلسلات-رمضان-2026/"},
        {"title": "مسلسلات الوي (Alooy Series)", "url": f"{BASE_URL}/category/مسلسلات-الوي/"},
        {"title": "برامج تلفزيونية (TV Shows)", "url": f"{BASE_URL}/category/برامج-تلفزيونية-tv-shows/"},
    ]


def _parse_card_items(soup, category_url=""):
    items = []
    cards = soup.find_all("div", class_="ay-card")
    for card in cards:
        try:
            a_media = card.find("a", class_="ay-card-media") or card.find("a", href=True)
            if not a_media or not a_media.get("href"):
                continue

            href = _absolute_url(a_media["href"])
            if not href or href == f"{BASE_URL}/":
                continue

            # Title
            t_el = card.find("h3", class_="ay-card-title") or card.find(["h2", "h3", "h4"])
            raw_title = ""
            if t_el:
                raw_title = t_el.get_text(strip=True)
            if not raw_title and a_media.get("aria-label"):
                raw_title = a_media["aria-label"].strip()
            if not raw_title:
                img_tag = card.find("img")
                if img_tag and img_tag.get("alt"):
                    raw_title = img_tag["alt"].strip()
            if not raw_title:
                raw_title = a_media.get_text(strip=True)

            title = clean_title(raw_title)

            # Poster
            poster = _extract_poster_url(card)

            # Quality / Badge
            badge = card.find("span", class_="ay-card-badge")
            badge_text = badge.get_text(strip=True) if badge else ""
            quality = "HD"
            if badge_text and any(q in badge_text.upper() for q in ("1080P", "720P", "480P", "4K", "BLURAY", "WEB-DL", "CAM", "HD")):
                quality = badge_text.upper()
            else:
                qm = re.search(r"\b(1080p|720p|480p|2160p|4K|BluRay|WEB-DL|HDCAM|CAM)\b", raw_title, re.I)
                if qm:
                    quality = qm.group(1).upper()

            # Year
            ym = re.search(r"\b(19\d{2}|20\d{2})\b", raw_title)
            year = ym.group(1) if ym else ""

            # Duration
            dur_el = card.find("span", class_="ay-card-duration")
            duration = dur_el.get_text(strip=True) if dur_el else ""

            # Series detection:
            # - If href contains /series/ -> series
            # - If category is /seriestv/ and not an episode slug -> series
            # - If "مسلسل" or "انمي" or "برنامج" in title, and not an episode (no "-e\d+" in slug)
            is_episode = bool(re.search(r"-e\d+/?$", href) or "/episodestv/" in category_url or "الحلقة" in raw_title)
            is_series = False
            if "/series/" in href:
                is_series = True
            elif not is_episode and any(k in raw_title for k in ("مسلسل", "انمي", "أنمي", "برنامج", "موسم")):
                is_series = True

            item_type = "series" if is_series else ("episode" if is_episode else "movie")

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
                "duration": duration,
                "rating": "N/A",
                "thumb_alt": title or raw_title,
            })
        except Exception as e:
            write_log(f"AlooyTV error parsing card: {e}")

    return items


def get_items_list(category_url):
    items = []
    try:
        category_url = _absolute_url(category_url)
        write_log(f"AlooyTV fetching items: {category_url}")
        resp = session.get(category_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            return items

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")
        items = _parse_card_items(soup, category_url=category_url)

        # Pagination
        pagination = soup.find("div", class_="ay-pagination") or soup.find(class_=re.compile(r"pagination|nav-links"))
        if pagination:
            next_a = pagination.find("a", class_=re.compile(r"next", re.I))
            if not next_a:
                for a in pagination.find_all("a", href=True):
                    txt = a.get_text(strip=True)
                    if any(w in txt for w in ("التالي", "›", "»", "Next", "next")):
                        next_a = a
                        break

            if next_a and next_a.get("href"):
                next_url = _absolute_url(next_a["href"])
                if next_url != category_url:
                    items.append({
                        "type": "pagination",
                        "direction": "next",
                        "title": "الصفحة التالية »",
                        "url": next_url,
                    })

    except Exception as e:
        write_log(f"AlooyTV get_items_list error: {e}")

    return items


def get_series_episodes(series_url):
    episodes = []
    try:
        series_url = _absolute_url(series_url)
        write_log(f"AlooyTV fetching series episodes: {series_url}")
        resp = session.get(series_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            return episodes

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")

        # Check for season tabs
        tabs_container = soup.find("div", class_="ay-series-season-tabs") or soup.find(class_=re.compile(r"season-tabs"))
        seen_urls = set()

        if tabs_container and tabs_container.find_all("a", href=True):
            for tab_a in tabs_container.find_all("a", href=True):
                target_id = tab_a["href"].lstrip("#")
                s_name = tab_a.get_text(strip=True)
                # Clean season tab title
                s_name = re.sub(r"^(?:مسلسل|برنامج|انمي)\s+", "", s_name, flags=re.I).strip()

                target_elem = soup.find(id=target_id)
                if not target_elem:
                    continue

                card_links = target_elem.find_all("a", class_="ay-series-detail-card-link")
                for link in card_links:
                    ep_href = _absolute_url(link.get("href"))
                    if not ep_href or ep_href in seen_urls:
                        continue
                    seen_urls.add(ep_href)

                    # Title / ep number
                    h4 = link.find("h4")
                    ep_name = h4.get_text(strip=True) if h4 else ""
                    ep_no = link.find("span", class_="ay-series-detail-epno")
                    ep_no_txt = ep_no.get_text(strip=True) if ep_no else ""

                    if ep_name and s_name:
                        ep_title = ep_name
                    elif ep_no_txt and s_name:
                        ep_title = f"{s_name} - {ep_no_txt}"
                    else:
                        ep_title = ep_name or ep_no_txt or "الحلقة"

                    # Poster
                    ep_poster = _extract_poster_url(link)

                    # Duration
                    dur_el = link.find("span", class_="ay-series-detail-duration")
                    duration = dur_el.get_text(strip=True) if dur_el else ""

                    episodes.append({
                        "title": ep_title,
                        "raw_title": ep_name or ep_title,
                        "url": ep_href,
                        "poster": ep_poster,
                        "backdrop": ep_poster,
                        "duration": duration,
                        "type": "episode",
                    })

        # Fallback if no season tabs or no episodes found through tabs
        if not episodes:
            ep_container = soup.find("section", class_="ay-series-episodes") or soup
            card_links = ep_container.find_all("a", class_="ay-series-detail-card-link")
            if not card_links:
                card_links = soup.find_all("a", href=re.compile(r"-e\d+/?$"))

            for link in card_links:
                ep_href = _absolute_url(link.get("href"))
                if not ep_href or ep_href in seen_urls:
                    continue
                seen_urls.add(ep_href)

                h4 = link.find("h4")
                ep_name = h4.get_text(strip=True) if h4 else ""
                ep_no = link.find("span", class_="ay-series-detail-epno")
                ep_no_txt = ep_no.get_text(strip=True) if ep_no else ""
                ep_title = ep_name or ep_no_txt or link.get_text(strip=True) or "الحلقة"

                ep_poster = _extract_poster_url(link)
                dur_el = link.find("span", class_="ay-series-detail-duration")
                duration = dur_el.get_text(strip=True) if dur_el else ""

                episodes.append({
                    "title": ep_title,
                    "raw_title": ep_name or ep_title,
                    "url": ep_href,
                    "poster": ep_poster,
                    "backdrop": ep_poster,
                    "duration": duration,
                    "type": "episode",
                })

    except Exception as e:
        write_log(f"AlooyTV get_series_episodes error: {e}")

    return episodes


def get_movie_details(movie_url):
    details = {
        "title": "",
        "raw_title": "",
        "poster": "",
        "backdrop": "",
        "plot": "",
        "year": "",
        "quality": "",
        "rating": "",
        "duration": "",
        "genres": [],
        "actors": [],
        "directors": [],
        "country": "",
        "language": "",
        "options": [],
    }

    try:
        movie_url = _absolute_url(movie_url)
        write_log(f"AlooyTV fetching details: {movie_url}")
        resp = session.get(movie_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            return details

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")

        # 1. Metadata from <div class="ay-single-info"> (or series info fallback)
        info_div = soup.find("div", class_="ay-single-info") or soup.find("div", class_="ay-series-info") or soup

        # Title
        h1 = info_div.find("h1") or soup.find("h1")
        raw_title = h1.get_text(strip=True) if h1 else ""
        if not raw_title and soup.title:
            raw_title = soup.title.get_text(strip=True).split("|")[0].split("·")[0].strip()
        details["raw_title"] = raw_title
        details["title"] = clean_title(raw_title)

        # Plot / Story
        story_el = (
            info_div.find(class_=re.compile(r"ay-single-story|ay-series-story"))
            or soup.find(class_=re.compile(r"ay-single-story|ay-series-story"))
            or soup.find(class_=re.compile(r"story|synopsis|overview|desc", re.I))
        )
        if story_el:
            details["plot"] = story_el.get_text(" ", strip=True)
        if not details["plot"]:
            m_desc = soup.find("meta", property="og:description") or soup.find("meta", attrs={"name": "description"})
            if m_desc and m_desc.get("content"):
                details["plot"] = m_desc["content"].strip()

        # Poster
        poster = ""
        art_div = soup.find("div", class_="ay-single-art") or soup.find("div", class_="ay-series-cover")
        if art_div:
            poster = _extract_poster_url(art_div)
        if not poster:
            poster = _extract_poster_url(soup)
        details["poster"] = poster
        details["backdrop"] = poster

        # Meta list <dl class="ay-meta-list">
        meta_list = info_div.find("dl", class_="ay-meta-list")
        if meta_list:
            dts = meta_list.find_all("dt")
            dds = meta_list.find_all("dd")
            for dt, dd in zip(dts, dds):
                k = dt.get_text(strip=True).lower().rstrip(":")
                v = dd.get_text(strip=True)
                if not v:
                    continue

                if "genre" in k:
                    details["genres"] = [g.strip() for g in re.split(r"[,،]", v) if g.strip()]
                elif "duration" in k:
                    details["duration"] = v
                elif "actor" in k:
                    details["actors"] = [a.strip() for a in re.split(r"[,،]", v) if a.strip()]
                elif "director" in k:
                    details["directors"] = [d.strip() for d in re.split(r"[,،]", v) if d.strip()]
                elif "rating" in k:
                    details["rating"] = v
                elif "country" in k:
                    details["country"] = v
                elif "language" in k:
                    details["language"] = v
                elif "release" in k:
                    details["year"] = v
                elif "category" in k and not details["genres"]:
                    details["genres"] = [g.strip() for g in re.split(r"[,،]", v) if g.strip()]

        # Year fallback
        if not details["year"]:
            ym = re.search(r"\b(19\d{2}|20\d{2})\b", raw_title)
            details["year"] = ym.group(1) if ym else ""

        # Quality fallback
        qm = re.search(r"\b(1080p|720p|480p|2160p|4K|BluRay|WEB-DL|HDCAM|CAM)\b", raw_title, re.I)
        details["quality"] = qm.group(1).upper() if qm else "HD"

        # Series stats fallback
        series_cat = info_div.find(class_="ay-series-category")
        series_stats = info_div.find(class_="ay-series-stats")
        if series_cat and not details["genres"]:
            details["genres"] = [series_cat.get_text(strip=True)]

        # Append cast and directors to plot for full metadata display
        extra_info = []
        if details.get("actors"):
            extra_info.append(f"بطولة: {', '.join(details['actors'])}")
        if details.get("directors"):
            extra_info.append(f"إخراج: {', '.join(details['directors'])}")
        if extra_info:
            details["plot"] = (details["plot"] + "\n\n" if details["plot"] else "") + " | ".join(extra_info)

        # Build details["meta"] string consumed by UI
        meta_parts = []
        if details.get("quality"):
            meta_parts.append(details["quality"])
        if details.get("year"):
            meta_parts.append(details["year"])
        if details.get("duration"):
            meta_parts.append(f"⏰ {details['duration']}")
        if details.get("rating") and details.get("rating") not in ("N/A", "0", ""):
            meta_parts.append(f"★ {details['rating']}")
        if details.get("genres"):
            meta_parts.append(", ".join(details["genres"]))
        if series_stats:
            meta_parts.append(series_stats.get_text(" • ", strip=True))
        if details.get("country"):
            meta_parts.append(details["country"])
        if details.get("language"):
            meta_parts.append(details["language"])
        details["meta"] = " • ".join(meta_parts) if meta_parts else (details.get("year") or "HD")

        # 2. Watch options from watch servers page:
        # Convert movie_url e.g. "https://aloytv.cam/film-apex-2026/" -> "https://aloytv.cam/watch/film-apex-2026/servers/"
        watch_servers_url = _to_watch_servers_url(movie_url)
        write_log(f"AlooyTV fetching watch servers from: {watch_servers_url}")
        try:
            rw = session.get(watch_servers_url, headers=get_headers(), timeout=12)
            if rw.status_code == 200:
                rw.encoding = "utf-8"
                sw = BeautifulSoup(rw.content, "html.parser")
                server_btns = sw.find_all("button", class_="ay-server-button")
                if not server_btns:
                    server_btns = sw.find_all("button", attrs={"data-server-url": True})

                seen_watch = set()
                for btn in server_btns:
                    s_url = btn.get("data-server-url", "").strip()
                    if not s_url and btn.get("data-server-embed"):
                        try:
                            s_url = base64.b64decode(btn["data-server-embed"]).decode("utf-8", errors="ignore").strip()
                        except Exception:
                            pass

                    if not s_url or s_url in seen_watch:
                        continue
                    seen_watch.add(s_url)

                    btn_txt = btn.get_text(strip=True).replace("▶", "").strip()
                    netloc = urllib.parse.urlparse(s_url).netloc.lower().replace("www.", "")
                    label = f"[مشاهدة] {btn_txt} ({netloc})" if netloc else f"[مشاهدة] {btn_txt}"

                    details["options"].append({
                        "title": label,
                        "label": label,
                        "action": "watch",
                        "watch_url": s_url,
                        "url": s_url,
                        "server": netloc or btn_txt,
                        "host": netloc or btn_txt,
                    })
        except Exception as e:
            write_log(f"AlooyTV watch servers error: {e}")

        # 3. Download options from download page:
        # e.g. "https://aloytv.cam/download/film-apex-2026/"
        download_page_url = _to_download_url(movie_url)
        write_log(f"AlooyTV fetching download servers from: {download_page_url}")
        try:
            rd = session.get(download_page_url, headers=get_headers(), timeout=10)
            if rd.status_code == 200:
                rd.encoding = "utf-8"
                sd = BeautifulSoup(rd.content, "html.parser")
                dl_links = sd.find_all("a", class_="ay-download-server")
                if not dl_links:
                    dl_box = sd.find("div", class_="ay-download-server-list")
                    if dl_box:
                        dl_links = dl_box.find_all("a", href=True)

                seen_dl = set()
                for a in dl_links:
                    d_href = a.get("href", "").strip()
                    if not d_href or not d_href.startswith("http") or d_href in seen_dl:
                        continue
                    seen_dl.add(d_href)

                    s_span = a.find("span")
                    s_name = s_span.get_text(strip=True) if s_span else a.get_text(strip=True)
                    s_name = s_name.replace("تحميل", "").replace("↓", "").strip()
                    netloc = urllib.parse.urlparse(d_href).netloc.lower().replace("www.", "")
                    label = f"[تحميل] {s_name} ({netloc})" if netloc else f"[تحميل] {s_name}"

                    details["options"].append({
                        "title": label,
                        "label": label,
                        "action": "download",
                        "download_url": d_href,
                        "url": d_href,
                        "server": netloc or s_name,
                        "host": netloc or s_name,
                    })
        except Exception as e:
            write_log(f"AlooyTV download servers error: {e}")

        # Prioritize options so proven clean Enigma2 servers appear first
        def _server_priority(opt):
            srv = (opt.get("server") or opt.get("host") or "").lower()
            action = opt.get("action", "")
            if action == "watch":
                if any(k in srv for k in ("uqload", "vidspeed", "byse", "voe", "vidmoly", "ok.ru", "cybervynx")):
                    return 1
                if any(k in srv for k in ("filemoon", "hgcloud", "1vid", "vk")):
                    return 3
                if any(k in srv for k in ("smoothpre", "vidhide")):
                    return 20  # Lower priority (uses fake PNG chunks from TikTok CDN)
                if "mixdrop" in srv:
                    return 25  # Gated by captcha
                return 5
            else:  # download
                if any(k in srv for k in ("1cloudfile", "usersdrive", "mediafire")):
                    return 2
                return 10

        details["options"].sort(key=_server_priority)

    except Exception as e:
        write_log(f"AlooyTV get_movie_details error: {e}")

    return details


def get_video_stream_url(watch_page_url):
    try:
        write_log(f"AlooyTV resolving stream: {watch_page_url}")
        parser = LiteUrlParser()
        resolved = parser.resolve(watch_page_url, referer=f"{BASE_URL}/")
        if resolved:
            return resolved
    except Exception as e:
        write_log(f"AlooyTV get_video_stream_url error: {e}")

    return watch_page_url


def get_direct_file_url(download_page_url):
    try:
        write_log(f"AlooyTV resolving download link: {download_page_url}")
        parser = LiteUrlParser()
        resolved = parser.resolve(download_page_url, referer=f"{BASE_URL}/")
        if resolved and isinstance(resolved, dict) and resolved.get("stream_url"):
            return resolved["stream_url"]
        if resolved and isinstance(resolved, str):
            return resolved
    except Exception as e:
        write_log(f"AlooyTV get_direct_file_url error: {e}")

    return download_page_url


def get_search_url(query):
    return f"{BASE_URL}/?s={urllib.parse.quote(query)}"


def search(query):
    items = []
    try:
        search_url = f"{BASE_URL}/?s={urllib.parse.quote(query)}"
        write_log(f"AlooyTV searching: {search_url}")
        resp = session.get(search_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            return items

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")
        items = _parse_card_items(soup, category_url=search_url)
    except Exception as e:
        write_log(f"AlooyTV search error: {e}")

    return items


resolve_watch_link = get_video_stream_url
resolve_download_link = get_direct_file_url
