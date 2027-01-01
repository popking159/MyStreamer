import base64
import json
import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://lodynet.watch"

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


def _absolute_url(url):
    if not url:
        return ""
    if url.startswith("//"):
        return "https:" + url
    if url.startswith("/"):
        return urllib.parse.urljoin(f"{BASE_URL}/", url)
    return url


def clean_title(title):
    if not title:
        return ""
    t = str(title).strip()
    t = re.sub(r"[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]", " ", t)

    prefix_pat = (
        r"^(?:(?:هندي|تيلوجو|ماليالام|كنادا|بنجابي|بنجالي|ماراثي|تاميل|تركي|كوري|ياباني|صيني|تايلندي|اجنبي|عربي|تحديث|حصري|حصريا|جديد|WebDL|Plus)\s+)*"
        r"(?:حلقة\s+رقم\s+\d+\s*(?:Plus)?\s+)*"
        r"(?:(?:مشاهدة\s+(?:و\s*تحميل\s+)?)?|(?:تحميل\s+)?)?"
        r"(?:فيلم|فلم|مسلسل|انمي|أنمي|برنامج|كرتون|سلسلة|عرض)?\s*"
    )

    changed = True
    while changed:
        before = t
        t = re.sub(prefix_pat, "", t, flags=re.I).strip()
        t = re.sub(r"^(?:مشاهدة\s+(?:و\s*تحميل\s+)?|تحميل\s+)", "", t, flags=re.I).strip()
        t = re.sub(r"^فيلم\s+", "", t, flags=re.I).strip()
        t = re.sub(r"^مسلسل\s+", "", t, flags=re.I).strip()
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
        r"\s+مترجم\s+عربي(?:\s+|$)",
        r"\s+مدبلج\s+عربي(?:\s+|$)",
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
        t = re.sub(r"[\s\-_\|\:\.\,\;]+$", "", t).strip()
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
        "title": "مسلسلات هندية (Indian Series)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d9%87%d9%86%d8%af%d9%8a%d9%87/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات هندية مدبلجة (Dubbed Indian Series)",
        "url": f"{BASE_URL}/dubbed-indian-series-p5/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات باكستانية (Pakistani Series)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%84%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a8%d8%a7%d9%83%d8%b3%d8%aa%d8%a7%d9%86%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات ويب هندية (Indian Web Series)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84-%d9%88%d9%8a%d8%a8-%d9%87%d9%86%d8%af%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات تركية (Turkish Series)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%aa%d8%b1%d9%83%d9%8a/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات تركية مدبلجة (Dubbed Turkish Series)",
        "url": f"{BASE_URL}/dubbed-turkish-series-g/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات كورية (Korean Series)",
        "url": f"{BASE_URL}/korean-series-b/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات صينية (Chinese Series)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%b5%d9%8a%d9%86%d9%8a%d8%a9-%d9%85%d8%aa%d8%b1%d8%ac%d9%85%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات تايلندية (Thai Series)",
        "url": f"{BASE_URL}/%d9%85%d8%b4%d8%a7%d9%87%d8%af%d8%a9-%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%aa%d8%a7%d9%8a%d9%84%d9%86%d8%af%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات اجنبية (Foreign Series)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a7%d8%ac%d9%86%d8%a8%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات مكسيكية (Mexican Series)",
        "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d9%85%d9%83%d8%b3%d9%8a%d9%83%d9%8a%d8%a9-a/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "افلام هندية (Indian Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d9%87%d9%86%d8%af%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movie_logo.png",
    },
    {
        "title": "افلام هندية جنوبية (South Indian Movies)",
        "url": f"{BASE_URL}/tag/%D8%A7%D9%84%D8%A7%D9%81%D9%84%D8%A7%D9%85-%D8%A7%D9%84%D9%87%D9%86%D8%AF%D9%8A%D8%A9-%D8%A7%D9%84%D8%AC%D9%86%D9%88%D8%A8%D9%8A%D8%A9/",
        "type": "movie",
        "logo": "cat_movie_logo.png",
    },
    {
        "title": "افلام باكستانية (Pakistani Movies)",
        "url": f"{BASE_URL}/tag/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a8%d8%a7%d9%83%d8%b3%d8%aa%d8%a7%d9%86%d9%8a%d8%a9-%d9%85%d8%aa%d8%b1%d8%ac%d9%85%d8%a9/",
        "type": "movie",
        "logo": "cat_movie_logo.png",
    },
    {
        "title": "أفلام هندية مدبلجة (Dubbed Indian Movies)",
        "url": f"{BASE_URL}/category/%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d9%87%d9%86%d8%af%d9%8a%d8%a9-%d9%85%d8%af%d8%a8%d9%84%d8%ac%d8%a9/",
        "type": "movie",
        "logo": "cat_movie_logo.png",
    },
    {
        "title": "افلام تركية مترجم (Turkish Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%aa%d8%b1%d9%83%d9%8a%d8%a9-%d9%85%d8%aa%d8%b1%d8%ac%d9%85/",
        "type": "movie",
        "logo": "cat_movie_logo.png",
    },
    {
        "title": "افلام اجنبي (Foreign Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%ac%d9%86%d8%a8%d9%8a%d8%a9-%d9%85%d8%aa%d8%b1%d8%ac%d9%85%d8%a9-a/",
        "type": "movie",
        "logo": "cat_movie_logo.png",
    },
    {
        "title": "افلام اسيوية (Asian Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%b3%d9%8a%d9%88%d9%8a%d8%a9-a/",
        "type": "movie",
        "logo": "cat_movie_logo.png",
    },
    {
        "title": "انيمي (Anime)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%86%d9%8a%d9%85%d9%8a/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "برامج و حفلات TV (TV Programs & Shows)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%84%d8%a8%d8%b1%d8%a7%d9%85%d8%ac-%d9%88-%d8%ad%d9%81%d9%84%d8%a7%d8%aa-tv/",
        "type": "series",
        "logo": "cat_tvshow_logo.png",
    },
]


def get_categories():
    return CATEGORIES


def get_items_list(url):
    write_log(f"LodyNet fetching items: {url}")
    items = []

    # Handle AJAX expansion pagination
    if "api-expand?" in url:
        try:
            parsed = urllib.parse.urlparse(url)
            params = urllib.parse.parse_qs(parsed.query)
            indicator = params.get("indicator", ["2"])[0]
            p_type = params.get("type", ["Categories"])[0]
            p_id = params.get("id", [""])[0]
            referer = params.get("referer", [f"{BASE_URL}/"])[0]

            api_url = f"{BASE_URL}/wp-content/themes/Lodynet2020/Api/RequestExpansion.php"
            data = {
                "indicator": indicator,
                "type": p_type,
                "id": p_id,
            }
            res = session.post(api_url, data=data, headers=get_headers(referer=referer), timeout=12)
            if res.status_code == 200:
                json_data = res.json()
                for item in json_data.get("Items", []):
                    raw_title = item.get("name", "")
                    cleaned = clean_title(raw_title)
                    item_url = _absolute_url(item.get("url", ""))
                    poster = _absolute_url(item.get("cover", ""))
                    ribbon = item.get("ribbon", "")
                    ep_num = item.get("episode", 0)
                    is_series = bool(ep_num > 0 or "مسلسل" in raw_title or "حلقة" in raw_title)

                    items.append({
                        "title": cleaned,
                        "original_title": raw_title,
                        "url": item_url,
                        "poster": poster,
                        "rating": "N/A",
                        "quality": ribbon,
                        "type": "series" if is_series else "movie",
                    })

                if json_data.get("Recall"):
                    next_indicator = int(indicator) + 1
                    next_url = (
                        f"{BASE_URL}/api-expand?indicator={next_indicator}&type={p_type}"
                        f"&id={p_id}&referer={urllib.parse.quote(referer)}"
                    )
                    items.append({
                        "title": "الصفحة التالية >> (Next Page)",
                        "url": next_url,
                        "type": "next_page",
                        "poster": "",
                    })
            return items
        except Exception as e:
            write_log(f"LodyNet api-expand error: {e}")
            return items

    # Standard HTML page fetch
    try:
        response = session.get(url, headers=get_headers(), timeout=12)
        if response.status_code != 200:
            write_log(f"LodyNet fetch failed: HTTP {response.status_code}")
            return items

        soup = BeautifulSoup(response.text, "html.parser")

        # Cards are in .ItemNewly
        blocks = soup.find_all(class_="ItemNewly")
        for b in blocks:
            a_tag = b.find("a", href=True)
            if not a_tag:
                continue

            item_url = a_tag["href"]
            if not item_url or item_url.startswith("#"):
                continue

            # Title
            raw_title = ""
            t_el = b.find(class_="NewlyTitle")
            if t_el:
                raw_title = t_el.get_text(strip=True)
            if not raw_title:
                raw_title = a_tag.get("title") or a_tag.get_text(" ", strip=True)

            cleaned = clean_title(raw_title)

            # Poster from .NewlyCover
            poster = ""
            cover_el = b.find(class_="NewlyCover")
            if cover_el:
                poster = cover_el.get("data-src") or cover_el.get("data-bg") or ""
                if not poster and cover_el.get("style"):
                    m_bg = re.search(r"url\(['\"]?(https?://[^'\")]+)['\"]?\)", cover_el["style"])
                    if m_bg:
                        poster = m_bg.group(1)

            if not poster:
                img = b.find("img")
                if img:
                    poster = img.get("data-src") or img.get("src") or ""

            poster = _absolute_url(poster)

            # Ribbon & Episode Number
            ribbon = ""
            ribbon_el = b.find(class_="NewlyRibbon")
            if ribbon_el:
                ribbon = ribbon_el.get_text(strip=True)

            ep_el = b.find(class_="NewlyEpNumber")
            ep_text = ep_el.get_text(strip=True) if ep_el else ""

            is_series = bool(ep_text or "مسلسل" in raw_title or "حلقة" in raw_title)

            items.append({
                "title": cleaned,
                "original_title": raw_title,
                "url": _absolute_url(item_url),
                "poster": poster,
                "rating": "N/A",
                "quality": ribbon,
                "type": "series" if is_series else "movie",
            })

        # Pagination detection
        # Check for GetExpansion(2, 'Categories', '6')
        m_exp = re.search(r"GetExpansion\s*\(\s*(\d+)\s*,\s*['\"]([^'\"]+)['\"]\s*,\s*['\"]([^'\"]+)['\"]", response.text)
        if m_exp:
            indicator, p_type, p_id = m_exp.groups()
            next_url = (
                f"{BASE_URL}/api-expand?indicator={indicator}&type={p_type}"
                f"&id={p_id}&referer={urllib.parse.quote(url)}"
            )
            items.append({
                "title": "الصفحة التالية >> (Next Page)",
                "url": next_url,
                "type": "next_page",
                "poster": "",
            })

    except Exception as e:
        write_log(f"LodyNet get_items_list error: {e}")

    write_log(f"LodyNet parsed {len(items)} items from {url}")
    return items


def get_series_episodes(series_url):
    write_log(f"LodyNet fetching series episodes: {series_url}")
    episodes = []
    try:
        response = session.get(series_url, headers=get_headers(), timeout=12)
        if response.status_code != 200:
            return episodes

        soup = BeautifulSoup(response.text, "html.parser")

        # Series Title
        series_title = ""
        h1 = soup.find(id="PrimaryTitle")
        if h1:
            series_title = h1.get_text(strip=True)
        if not series_title and soup.title:
            series_title = soup.title.get_text(strip=True).split("-")[0].strip()
        series_title = clean_title(series_title)

        # Poster
        poster = ""
        cover = soup.find(id="CoverSingle")
        if cover:
            poster = cover.get("data-src") or cover.get("data-bg") or ""
        if not poster:
            img = soup.find("img")
            if img:
                poster = img.get("data-src") or img.get("src") or ""
        poster = _absolute_url(poster)

        # 1. Check for episode links in a.ItemEpisode
        ep_links = soup.find_all("a", class_="ItemEpisode")
        if ep_links:
            seen_urls = set()
            raw_episodes = []
            for a in ep_links:
                href = a.get("href", "").strip()
                if not href or href in seen_urls:
                    continue
                seen_urls.add(href)

                txt = a.get_text(strip=True)
                m_num = None
                m_n = re.search(r"(\d+)", txt)
                if m_n:
                    m_num = int(m_n.group(1))
                else:
                    m_url = re.search(r"(?:الحلقة|حلقة|\-)(\d+)(?:/|$)", href)
                    if m_url:
                        m_num = int(m_url.group(1))

                num = m_num if m_num is not None else 0
                raw_episodes.append({
                    "title": f"Episode {num}" if num > 0 else (txt or "Episode"),
                    "original_title": txt or f"الحلقة {num}",
                    "url": _absolute_url(href),
                    "poster": poster,
                    "series_title": series_title,
                    "series_poster": poster,
                    "ep_num": num,
                    "type": "episode",
                })

            raw_episodes.sort(key=lambda x: x["ep_num"] if x["ep_num"] > 0 else 9999)
            episodes = raw_episodes

        # 2. If no ItemEpisode links, check for .ItemNewly cards (e.g. series tag/category)
        if not episodes:
            blocks = soup.find_all(class_="ItemNewly")
            for b in blocks:
                a_tag = b.find("a", href=True)
                if not a_tag:
                    continue
                href = a_tag["href"]
                raw_t = ""
                t_el = b.find(class_="NewlyTitle")
                if t_el:
                    raw_t = t_el.get_text(strip=True)
                if not raw_t:
                    raw_t = a_tag.get("title") or ""

                m_ep = re.search(r"(?:الحلقة|حلقة)\s*(\d+)", raw_t)
                ep_num = int(m_ep.group(1)) if m_ep else 0

                ep_poster = ""
                c_el = b.find(class_="NewlyCover")
                if c_el:
                    ep_poster = c_el.get("data-src") or c_el.get("data-bg") or ""
                if not ep_poster:
                    ep_poster = poster

                episodes.append({
                    "title": f"Episode {ep_num}" if ep_num > 0 else clean_title(raw_t),
                    "original_title": raw_t,
                    "url": _absolute_url(href),
                    "poster": _absolute_url(ep_poster),
                    "series_title": series_title,
                    "series_poster": poster,
                    "ep_num": ep_num,
                    "type": "episode",
                })

            episodes.sort(key=lambda x: x["ep_num"] if x["ep_num"] > 0 else 9999)

    except Exception as e:
        write_log(f"LodyNet get_series_episodes error: {e}")

    write_log(f"LodyNet loaded {len(episodes)} episodes for {series_url}")
    return episodes


def get_movie_details(url):
    write_log(f"LodyNet fetching details: {url}")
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

        html = response.text
        soup = BeautifulSoup(html, "html.parser")

        # Title
        raw_title = ""
        h1 = soup.find(id="PrimaryTitle")
        if h1:
            raw_title = h1.get_text(" ", strip=True)
        if not raw_title and soup.title:
            raw_title = soup.title.get_text(strip=True).split("-")[0].strip()

        details["original_title"] = raw_title
        details["title"] = clean_title(raw_title)

        # Poster
        cover = soup.find(id="CoverSingle")
        if cover:
            details["poster"] = cover.get("data-src") or cover.get("data-bg") or ""
        if not details["poster"]:
            img = soup.find("img")
            if img:
                details["poster"] = img.get("data-src") or img.get("src") or ""
        details["poster"] = _absolute_url(details["poster"])
        details["backdrop"] = details["poster"]

        # SpaceDetails / Plot / Meta
        sp = soup.find(id="SpaceDetails")
        if sp:
            full_text = sp.get_text("\n", strip=True)
            m_plot = re.search(r"قصة الفيلم\s*\n+([^\n]+(?:\n+[^\n]+)?)", full_text)
            if m_plot:
                details["plot"] = m_plot.group(1).strip()
            elif "نبذة مختصرة" in full_text:
                m_sum = re.search(r"نبذة مختصرة\s*\n+([^\n]+)", full_text)
                if m_sum:
                    details["plot"] = m_sum.group(1).strip()

            m_genre = re.search(r"التصنيف:\s*\n+([^\n\.]+)", full_text)
            if m_genre:
                details["genre"] = m_genre.group(1).replace("\n", "").replace(",", " / ").strip()

            m_y = re.search(r"(?:19|20)\d{2}", raw_title + " " + full_text)
            if m_y:
                details["year"] = m_y.group(0)

            m_q = re.search(r"(1080p|720p|480p|4K|2160p|WebDL|BluRay|HD|FHD)", full_text, re.I)
            if m_q:
                details["quality"] = m_q.group(1)

        # Type detection
        if "مسلسل" in raw_title or "حلقة" in raw_title:
            details["type"] = "series"

        options = []
        seen_keys = set()

        # Extract tokens from PageData if present
        token_plus1 = ""
        token_vidlo = ""
        m_pagedata = re.search(r"window\.PageData\s*=\s*(\{.+?\});", html, re.DOTALL)
        if m_pagedata:
            try:
                pd = json.loads(m_pagedata.group(1))
                token_plus1 = pd.get("TokenPlus1", "")
                token_vidlo = pd.get("TokenVidlo", "")
            except Exception:
                pass

        # Parse watch servers from PostData
        post_id = None
        m_postdata = re.search(r"(?:const|var|let)?\s*PostData\s*=\s*(\{.+?\});\s*(?:</script>|\n)", html, re.DOTALL)
        if m_postdata:
            pd_text = m_postdata.group(1)
            m_pid = re.search(r'ID\s*:\s*(\d+)', pd_text)
            if m_pid:
                post_id = int(m_pid.group(1))

            m_sw = re.search(r'ServersWatch\s*:\s*(\[\s*\{.+?\}\s*\])', pd_text, re.DOTALL)
            if m_sw:
                try:
                    servers = json.loads(m_sw.group(1))
                    for s in servers:
                        embed_b64 = s.get("Embed", "").strip()
                        if not embed_b64:
                            continue
                        try:
                            embed_url = base64.b64decode(embed_b64).decode("utf-8", errors="ignore").strip()
                        except Exception:
                            continue
                        if not embed_url.startswith("http"):
                            continue

                        s_id = s.get("Id", 0)
                        if s_id == 73 and token_plus1:
                            embed_url += token_plus1
                        elif s_id == 116413 and token_vidlo:
                            embed_url += token_vidlo

                        s_name = s.get("Name", "سيرفر")
                        domain = urllib.parse.urlparse(embed_url).netloc.replace("www.", "")
                        label = domain.split(".")[0].capitalize()

                        key = f"watch_{embed_url}"
                        if key not in seen_keys:
                            seen_keys.add(key)
                            options.append({
                                "title": f"[مشاهدة] - {label} ({s_name})",
                                "action": "watch",
                                "watch_url": embed_url,
                                "server": label,
                                "host": label,
                                "server_name": s_name,
                                "quality": s_name,
                                "size": details.get("quality") or "HD",
                            })
                except Exception as e:
                    write_log(f"LodyNet ServersWatch json parse error: {e}")

        # Parse download mirrors via API
        if not post_id:
            m_open_dl = re.search(r"OpenServersDownload\s*\(\s*(\d+)\s*\)", html)
            if m_open_dl:
                post_id = int(m_open_dl.group(1))

        if post_id:
            try:
                dl_api = f"{BASE_URL}/wp-content/themes/Lodynet2020/Api/RequestServersDownload.php"
                res_dl = session.post(dl_api, data={"PostID": post_id}, headers=get_headers(referer=url), timeout=10)
                if res_dl.status_code == 200:
                    dl_json = res_dl.json()
                    for s in dl_json.get("Serv", []):
                        dl_url = s.get("Url", "").strip()
                        if not dl_url or not dl_url.startswith("http"):
                            continue
                        s_name = s.get("Name", "تحميل")
                        domain = urllib.parse.urlparse(dl_url).netloc.replace("www.", "")
                        label = domain.split(".")[0].capitalize()

                        key = f"download_{dl_url}"
                        if key not in seen_keys:
                            seen_keys.add(key)
                            options.append({
                                "title": f"[تحميل] - {label} ({s_name})",
                                "action": "download",
                                "download_url": dl_url,
                                "server": label,
                                "host": label,
                                "server_name": s_name,
                                "quality": label,
                                "size": details.get("quality") or "HD",
                            })
            except Exception as e:
                write_log(f"LodyNet download servers fetch error: {e}")

        details["options"] = options

    except Exception as e:
        write_log(f"LodyNet get_movie_details error: {e}")

    write_log(f"LodyNet loaded {len(details['options'])} options for: {details['title']}")
    return details


def get_video_stream_url(watch_url):
    write_log(f"LodyNet resolving video stream: {watch_url}")
    parser = LiteUrlParser(session=session)
    return parser.resolve(watch_url)


def get_direct_file_url(download_url):
    write_log(f"LodyNet resolving direct file: {download_url}")
    parser = LiteUrlParser(session=session)
    return parser.resolve(download_url)


def get_search_url(query):
    if not query:
        return ""
    return f"{BASE_URL}/?s={urllib.parse.quote(str(query).strip())}"


def search(query):
    url = get_search_url(query)
    return get_items_list(url) if url else []
