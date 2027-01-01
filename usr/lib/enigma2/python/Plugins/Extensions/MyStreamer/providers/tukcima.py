import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://tukcima.com"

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


CATEGORIES = [
    {
        "title": "أفلام (Movies)",
        "url": f"{BASE_URL}/category/movies/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام أجنبي (Foreign Movies)",
        "url": f"{BASE_URL}/category/movies/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%ac%d9%86%d8%a8%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام مدبلجة (Dubbed Movies)",
        "url": f"{BASE_URL}/category/movies/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d9%85%d8%af%d8%a8%d9%84%d8%ac%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام آسيوي (Asian Movies)",
        "url": f"{BASE_URL}/category/movies/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%b3%d9%8a%d9%88%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام تركي (Turkish Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%aa%d8%b1%d9%83%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام هندي (Indian Movies)",
        "url": f"{BASE_URL}/category/movies/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d9%87%d9%86%d8%af%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام أنمي (Anime Movies)",
        "url": f"{BASE_URL}/category/anime/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d9%86%d9%85%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "مسلسلات (Series)",
        "url": f"{BASE_URL}/category/series/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات أجنبي (Foreign Series)",
        "url": f"{BASE_URL}/category/series/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a3%d8%ac%d9%86%d8%a8%d9%8a/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات تركي (Turkish Series)",
        "url": f"{BASE_URL}/category/series/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%aa%d8%b1%d9%83%d9%8a/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات آسيوي (Asian Series)",
        "url": f"{BASE_URL}/category/series/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a3%d8%b3%d9%8a%d9%88%d9%8a/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات هندي (Indian Series)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d9%87%d9%86%d8%af%d9%8a/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات الأنميات (Anime Series)",
        "url": f"{BASE_URL}/category/anime/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a7%d9%84%d8%a3%d9%86%d9%85%d9%8a%d8%a7%d8%aa/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "أنمي (Anime)",
        "url": f"{BASE_URL}/category/anime/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "برامج تلفزيونية (TV Shows)",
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

    cats = []
    seen = set()

    try:
        write_log("TukCima fetching dynamic categories...")
        resp = session.get(BASE_URL, headers=get_headers(), timeout=10)
        if resp.status_code == 200:
            resp.encoding = "utf-8"
            soup = BeautifulSoup(resp.content, "html.parser")
            tt_cats = soup.find("div", class_="tt-categories")
            if tt_cats:
                for a in tt_cats.find_all("a", href=True):
                    href = a.get("href", "").strip()
                    if not href:
                        continue
                    url = _absolute_url(href)
                    if url in seen:
                        continue
                    seen.add(url)

                    st = a.find("strong")
                    title = st.get_text(strip=True) if st else a.get_text(strip=True)
                    if not title:
                        continue

                    is_movie = "افلام" in title or "فيلم" in title or "/movies/" in url
                    is_series = not is_movie and ("مسلسل" in title or "/series/" in url or "برامج" in title or "حلقة" in title or "/anime/" in url)
                    item_type = "series" if is_series else "movie"
                    logo = "cat_tvshow_logo.png" if "برامج" in title else ("cat_series_logo.png" if is_series else "cat_movies_logo.png")

                    cats.append({
                        "title": title,
                        "url": url,
                        "type": item_type,
                        "logo": logo,
                    })

                if cats:
                    write_log(f"TukCima dynamically extracted {len(cats)} categories from homepage")
                    _cached_categories = cats
                    return _cached_categories
    except Exception as e:
        write_log(f"TukCima error fetching categories: {e}")

    _cached_categories = CATEGORIES
    return _cached_categories


def clean_title(title):
    if not title:
        return ""
    t = str(title).strip()
    t = re.sub(r"[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]", " ", t)

    prefix_pat = r"^(?:(?:نسخ[ةه]\s+[^|]+\|\s*)|(?:مشاهدة\s+(?:و\s*تحميل\s+)?)?|(?:تحميل\s+)?)?(?:فيلم|فلم|مسلسل|انمي|أنمي|برنامج|كرتون|سلسلة|عرض)\s+"
    changed = True
    while changed:
        before = t
        t = re.sub(prefix_pat, "", t, flags=re.I).strip()
        t = re.sub(r"^(?:مشاهدة\s+(?:و\s*تحميل\s+)?|تحميل\s+)", "", t, flags=re.I).strip()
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


def _parse_item_blocks(soup):
    items = []
    seen_urls = set()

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
            h3_tag = b.find("h3")
            if h3_tag:
                raw_title = h3_tag.get_text(strip=True)
        if not raw_title:
            img_tag = b.find("img")
            if img_tag:
                raw_title = img_tag.get("alt", "")
        if not raw_title:
            continue

        title = clean_title(raw_title)

        # Poster
        img_tag = b.find("img")
        poster = ""
        if img_tag:
            poster = img_tag.get("data-src") or img_tag.get("src") or ""
            if "no.png" in poster and img_tag.get("data-src"):
                poster = img_tag.get("data-src")
        if poster:
            poster = _absolute_url(poster)

        # Quality
        quality = "HD"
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

        # Determine type
        item_type = (
            "episode"
            if any(w in raw_title for w in ("حلقة", "الحلقة"))
            else ("series" if any(w in raw_title for w in ("مسلسل", "الموسم", "موسم")) or "/series/" in href else "movie")
        )

        items.append({
            "title": title,
            "url": href,
            "poster": poster,
            "backdrop": poster,
            "type": item_type,
            "year": year,
            "quality": quality,
            "rating": "N/A",
            "thumb_alt": title,
        })

    return items


def get_items_list(category_url):
    items = []
    try:
        write_log(f"TukCima fetching items: {category_url}")
        resp = session.get(category_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            write_log(f"TukCima error: HTTP {resp.status_code}")
            return items

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")

        items = _parse_item_blocks(soup)

        # Pagination: <div class="pagination"><ul class="page-numbers">...</ul></div>
        pag = soup.find("div", class_="pagination")
        if pag:
            # Prev page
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

            # Next page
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
        write_log(f"TukCima get_items_list error: {e}")

    return items


def get_series_episodes(series_url):
    episodes = []
    try:
        write_log(f"TukCima fetching episodes: {series_url}")
        resp = session.get(series_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            return episodes

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")
        seen_urls = set()

        # Check if the page itself is an episode
        t_tag = soup.find("h1", class_="post-title") or soup.title
        page_title = t_tag.get_text() if t_tag else ""
        cur_match = re.search(r"(?:الحلقة|حلقة)\s*(\d+)", page_title)
        if cur_match:
            ep_num = cur_match.group(1)
            seen_urls.add(series_url.rstrip("/"))
            episodes.append({
                "title": f"الحلقة {ep_num}",
                "url": series_url,
                "episode_number": ep_num,
                "type": "episode",
            })

        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            norm_href = href.rstrip("/")
            if not href or norm_href in seen_urls:
                continue

            title_attr = a.get("title", "")
            text = a.get_text(" ", strip=True)
            combined = f"{title_attr} {text}"

            if "حلقة" in combined or "الحلقة" in combined:
                ep_match = re.search(r"(?:الحلقة|حلقة)\s*(\d+)", combined)
                if ep_match:
                    seen_urls.add(norm_href)
                    ep_num = ep_match.group(1)
                    episodes.append({
                        "title": f"الحلقة {ep_num}",
                        "url": _absolute_url(href),
                        "episode_number": ep_num,
                        "type": "episode",
                    })

        try:
            episodes.sort(key=lambda x: int(x["episode_number"]))
        except Exception:
            pass

        write_log(f"TukCima found {len(episodes)} episodes for: {series_url}")
    except Exception as e:
        write_log(f"TukCima get_series_episodes error: {e}")

    return episodes


STREAMABLE_HOSTS = (
    "dood", "mixdrop", "streamruby", "lulustream", "upns", "upnshare",
    "byseraguci", "streamtape", "vidara", "voe", "uqload", "earnvid"
)


def _get_host_name(url, raw_name=""):
    if raw_name:
        clean = re.sub(r"[^\w\.\-\s]", "", raw_name).strip()
        if clean and clean.lower() not in ("server", "watch", "download", "حمل الان", "سيرفر", "مشاهدة", "تحميل"):
            c_low = clean.lower()
            if "dood" in c_low:
                return "Doodstream"
            if "mixdrop" in c_low:
                return "Mixdrop"
            if "tuktuk" in c_low or "upns" in c_low:
                return "Upnshare"
            if "streamruby" in c_low:
                return "Streamruby"
            if "lulustream" in c_low:
                return "Lulustream"
            if "byse" in c_low:
                return "Byseraguci"
            if "viking" in c_low:
                return "Vikingfile"
            if "nitroflare" in c_low:
                return "Nitroflare"
            return clean.title()
    if not url:
        return "Server"
    try:
        parsed = urllib.parse.urlparse(url)
        netloc = parsed.netloc.lower()
        netloc = re.sub(r"^www\.", "", netloc)
        if "upns.one" in netloc or "upnshare" in netloc or "tuktuk" in netloc:
            return "Upnshare"
        if "dood" in netloc or "cloudatacdn" in netloc:
            return "Doodstream"
        if "mixdrop" in netloc:
            return "Mixdrop"
        if "streamruby" in netloc:
            return "Streamruby"
        if "lulustream" in netloc:
            return "Lulustream"
        if "byseraguci" in netloc:
            return "Byseraguci"
        if "vikingfile" in netloc:
            return "Vikingfile"
        if "nitroflare" in netloc:
            return "Nitroflare"
        parts = netloc.split(".")
        if len(parts) >= 2:
            return parts[-2].title()
        return netloc.title()
    except Exception:
        return "Server"


def _get_unique_file_key(url):
    if not url:
        return ""
    try:
        parsed = urllib.parse.urlparse(url)
        host = parsed.netloc.lower()
        host = re.sub(r"^www\.", "", host)
        if "mixdrop" in host:
            host = "mixdrop"
        elif "dood" in host or "cloudatacdn" in host:
            host = "doodstream"
        elif "upns" in host or "upnshare" in host:
            host = "upnshare"
        elif "streamruby" in host:
            host = "streamruby"
        elif "lulustream" in host:
            host = "lulustream"
        elif "byseraguci" in host:
            host = "byseraguci"
        elif "vikingfile" in host:
            host = "vikingfile"
        elif "nitroflare" in host:
            host = "nitroflare"
        else:
            host = host.split(".")[0]

        path = parsed.path
        if host == "upnshare" and parsed.fragment:
            file_id = parsed.fragment.split("&")[0].lstrip("#")
        else:
            m = re.search(r"/(?:e|d|f|v|view|embed)/([a-zA-Z0-9_\-]+)", path)
            file_id = m.group(1) if m else path.strip("/")
        return f"{host}:{file_id}"
    except Exception:
        return url


def get_movie_details(movie_url):
    details = {
        "title": "TukCima Stream",
        "poster": "",
        "backdrop": "",
        "plot": "",
        "year": "N/A",
        "quality": "HD",
        "rating": "N/A",
        "meta": "",
        "options": [],
        "download_options": [],
    }

    try:
        write_log(f"TukCima fetching details: {movie_url}")
        resp = session.get(movie_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            return details

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")

        # Title
        t_tag = soup.find("h1", class_="post-title") or soup.title
        raw_title = t_tag.get_text(strip=True) if t_tag else ""
        details["title"] = clean_title(raw_title)

        # Plot
        story_div = soup.find("div", class_="story")
        if story_div:
            details["plot"] = story_div.get_text(" ", strip=True)
        else:
            cc = soup.find("div", class_="ContentContent")
            if cc:
                details["plot"] = cc.get_text(" ", strip=True)

        # Poster
        img_left = soup.select_one(".left .image img")
        if img_left:
            p_src = img_left.get("data-src") or img_left.get("src") or ""
            if "no.png" in p_src and img_left.get("data-src"):
                p_src = img_left.get("data-src")
            details["poster"] = _absolute_url(p_src)
            details["backdrop"] = details["poster"]

        # Year & Actors from RightTaxContent
        tax = soup.find("ul", class_="RightTaxContent")
        if tax:
            for li in tax.find_all("li"):
                txt = li.get_text()
                if "الصدور" in txt:
                    y_m = re.search(r"\b(19\d{2}|20\d{2})\b", txt)
                    if y_m:
                        details["year"] = y_m.group(1)

        if details["year"] == "N/A":
            y_m = re.search(r"\b(19\d{2}|20\d{2})\b", raw_title)
            if y_m:
                details["year"] = y_m.group(1)

        # Quality
        q_m = re.search(
            r"\b(1080p|720p|480p|2160p|4K|BluRay|WEB-DL|HDTC|CAM)\b",
            raw_title + " " + details.get("plot", ""),
            re.I,
        )
        if q_m:
            details["quality"] = q_m.group(1).upper()

        # Categories & Genres
        cats_list = []
        genres_list = []
        cats_sec = soup.find("div", class_="catssection")
        if cats_sec:
            for li in cats_sec.find_all("li"):
                ltxt = li.get_text()
                if "التصنيفات" in ltxt:
                    for a in li.find_all("a"):
                        cats_list.append(a.get_text(strip=True))
                elif "الانواع" in ltxt:
                    for a in li.find_all("a"):
                        genres_list.append(a.get_text(strip=True))

        meta_parts = []
        if details["year"] != "N/A":
            meta_parts.append(details["year"])
        if details["quality"]:
            meta_parts.append(details["quality"])
        if cats_list:
            meta_parts.append(", ".join(cats_list))
        if genres_list:
            meta_parts.append(", ".join(genres_list))
        details["meta"] = " • ".join(meta_parts) if meta_parts else details["quality"]

        # Fetch watch page (MUST pass Referer: movie_url to prevent redirect)
        watch_url = movie_url.rstrip("/") + "/watch/"
        watch_headers = dict(get_headers())
        watch_headers["Referer"] = movie_url
        rw = session.get(watch_url, headers=watch_headers, timeout=12)
        if rw.status_code == 200:
            rw.encoding = "utf-8"
            soup_w = BeautifulSoup(rw.content, "html.parser")

            raw_options = []
            seen_keys = set()

            # 1. Watch servers
            w_list = soup_w.find("div", class_="watch--servers--list")
            if w_list:
                for li in w_list.find_all("li", class_=lambda c: c and "server--item" in str(c)):
                    srv_url = li.get("data-link", "").strip()
                    if not srv_url:
                        continue
                    key = _get_unique_file_key(srv_url)
                    if key in seen_keys:
                        continue
                    seen_keys.add(key)

                    srv_name = li.get_text(strip=True)
                    host = _get_host_name(srv_url, srv_name)
                    raw_options.append({
                        "host": host,
                        "url": srv_url,
                        "type": "watch",
                    })

            # Check default iframe if present
            player_iframe = soup_w.select_one(".player--iframe iframe")
            if player_iframe and player_iframe.get("src"):
                iframe_src = player_iframe["src"].strip()
                key = _get_unique_file_key(iframe_src)
                if iframe_src and key not in seen_keys:
                    seen_keys.add(key)
                    raw_options.insert(0, {
                        "host": "Main Player",
                        "url": iframe_src,
                        "type": "watch",
                    })

            # 2. Download links (deduplicate against watch servers)
            dl_div = soup_w.find("div", class_="downloads")
            if dl_div:
                for a in dl_div.find_all("a", class_=lambda c: c and "download--item" in str(c)):
                    dl_url = a.get("href", "").strip()
                    if not dl_url:
                        continue
                    key = _get_unique_file_key(dl_url)
                    # Skip duplicate mirrors already available in watch servers
                    if key in seen_keys:
                        continue
                    seen_keys.add(key)

                    sp = a.find("span")
                    dl_name = sp.get_text(strip=True) if sp else a.get_text(strip=True)
                    host = _get_host_name(dl_url, dl_name)
                    is_streamable = any(h in dl_url.lower() for h in STREAMABLE_HOSTS)
                    raw_options.append({
                        "host": host,
                        "url": dl_url,
                        "type": "watch" if is_streamable else "download",
                    })

            # Count occurrences per host to label multiple mirrors cleanly: e.g. "Doodstream 1", "Doodstream 2"
            host_totals = {}
            for opt in raw_options:
                h = opt["host"]
                host_totals[h] = host_totals.get(h, 0) + 1

            host_counters = {}
            for opt in raw_options:
                h = opt["host"]
                if host_totals[h] > 1:
                    host_counters[h] = host_counters.get(h, 0) + 1
                    label = f"{h} {host_counters[h]}"
                else:
                    label = h

                is_watch = (opt["type"] == "watch")
                item = {
                    "server": label,
                    "quality": label,
                    "watch_url": opt["url"] if is_watch else None,
                    "download_url": opt["url"] if not is_watch else None,
                    "size": details["quality"] or "HD",
                }
                details["options"].append(item)
                if not is_watch:
                    details["download_options"].append(item)

        write_log(f"TukCima loaded {len(details['options'])} options for: {details['title']}")
    except Exception as e:
        write_log(f"TukCima get_movie_details error: {e}")

    return details


def get_video_stream_url(watch_page_url):
    try:
        write_log(f"TukCima resolving watch link: {watch_page_url}")
        parser = LiteUrlParser(session=session)
        resolved = parser.resolve(watch_page_url)
        if resolved:
            s_url = resolved.get("stream_url") if isinstance(resolved, dict) else resolved
            write_log(f"TukCima watch link successfully resolved: {s_url}")
            return resolved
        else:
            write_log(f"TukCima watch link resolution FAILED: {watch_page_url}")
    except Exception as e:
        write_log(f"TukCima get_video_stream_url error: {e} for {watch_page_url}")
    return watch_page_url


def get_direct_file_url(download_page_url):
    try:
        write_log(f"TukCima resolving download link: {download_page_url}")
        parser = LiteUrlParser(session=session)
        resolved = parser.resolve(download_page_url)
        if resolved and isinstance(resolved, dict):
            direct = resolved.get("stream_url", download_page_url)
            write_log(f"TukCima download link successfully resolved: {direct}")
            return direct
        else:
            write_log(f"TukCima direct download link returned as-is: {download_page_url}")
    except Exception as e:
        write_log(f"TukCima get_direct_file_url error: {e} for {download_page_url}")
    return download_page_url


def search(query):
    items = []
    try:
        search_url = f"{BASE_URL}/?s={urllib.parse.quote(query)}"
        write_log(f"TukCima searching: {search_url}")
        resp = session.get(search_url, headers=get_headers(), timeout=12)
        if resp.status_code == 200:
            resp.encoding = "utf-8"
            soup = BeautifulSoup(resp.content, "html.parser")
            items = _parse_item_blocks(soup)

        # Fallback to Searching.php ajax if standard search returned 0
        if not items:
            ajax_url = f"{BASE_URL}/wp-content/themes/tuktukcima/Inc/Ajax/Searching.php"
            data = {"search": query}
            headers = dict(get_headers())
            headers["X-Requested-With"] = "XMLHttpRequest"
            headers["Referer"] = f"{BASE_URL}/"
            r_ajax = session.post(ajax_url, data=data, headers=headers, timeout=10)
            if r_ajax.status_code == 200:
                soup_ajax = BeautifulSoup(r_ajax.content, "html.parser")
                for a in soup_ajax.find_all("a", href=True):
                    href = _absolute_url(a["href"])
                    txt = a.get_text(strip=True)
                    if href and txt:
                        c_title = clean_title(txt)
                        items.append({
                            "title": c_title,
                            "url": href,
                            "poster": "",
                            "backdrop": "",
                            "type": "series" if any(k in txt for k in ("مسلسل", "حلقة")) else "movie",
                            "year": "",
                            "quality": "HD",
                            "rating": "N/A",
                            "thumb_alt": c_title,
                        })
    except Exception as e:
        write_log(f"TukCima search error: {e}")
    return items


resolve_watch_link = get_video_stream_url
resolve_download_link = get_direct_file_url
