import re
import urllib.parse
from bs4 import BeautifulSoup
import requests
import urllib3

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

# Suppress insecure SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

BASE_URL = "https://www.hwnaturkya.com"

session = requests.Session()
session.verify = False
adapter = requests.adapters.HTTPAdapter(
    pool_connections=10, pool_maxsize=10, max_retries=3)
session.mount("http://", adapter)
session.mount("https://", adapter)

url_parser = LiteUrlParser()


def _quote_url(url):
    """Ensure url and query parts are latin-1 encodable for http.client headers."""
    if not url:
        return ""
    try:
        parts = urllib.parse.urlsplit(url)
        path = urllib.parse.quote(parts.path, safe="/%+")
        query = urllib.parse.quote(parts.query, safe="=&%+[]@!$'()*;,")
        return urllib.parse.urlunsplit(
            (parts.scheme, parts.netloc, path, query, parts.fragment)
        )
    except Exception:
        return url


def get_headers(referer=None):
    ref = _quote_url(referer) if referer else f"{BASE_URL}/"
    return {
        "User-Agent": get_current_user_agent(),
        "Referer": ref,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "ar,en-US;q=0.7,en;q=0.3",
    }


def _normalize_url(url, base=BASE_URL):
    if not url:
        return ""
    u = str(url).strip()
    if u.startswith("//"):
        u = "https:" + u
    elif not u.startswith("http://") and not u.startswith("https://"):
        u = urllib.parse.urljoin(f"{base}/", u)
    return _quote_url(u)


def _clean_server_url(url):
    """Normalize server embed URL and strip third-party tracking queries (e.g. uqload)."""
    if not url:
        return ""
    u = _normalize_url(url)
    if "uqload." in u.lower():
        u = u.split("?")[0]
    return u


def _request_get(url, referer=None, timeout=12):
    norm_url = _normalize_url(url)
    try:
        resp = session.get(
            norm_url, headers=get_headers(referer=referer), timeout=timeout)
        if resp.status_code == 200:
            return resp
        write_log(
            f"HwnaTurkya _request_get status {resp.status_code} for {norm_url}")
    except Exception as e:
        write_log(f"HwnaTurkya _request_get error on {norm_url}: {e}")
    return None


def clean_title(title):
    if not title:
        return ""
    t = str(title).strip()
    t = re.sub(
        r"[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def get_categories():
    """Return categorized navigation for HwnaTurkya."""
    write_log("HwnaTurkya fetching categories")
    return [
        {
            "title": "المسلسلات (جميع المسلسلات)",
            "url": f"{BASE_URL}/series.html",
        },
        {
            "title": "مسلسلات تركية مترجمة",
            "url": f"{BASE_URL}/category/" + urllib.parse.quote("مسلسلات-تركية-مترجمة"),
        },
        {
            "title": "مسلسلات تركية مدبلجة",
            "url": f"{BASE_URL}/category/" + urllib.parse.quote("مسلسلات-تركية-مدبلجة"),
        },
        {
            "title": "الأفلام (جميع الأفلام)",
            "url": f"{BASE_URL}/movies.html",
        },
        {
            "title": "أفلام تركية مترجمة",
            "url": f"{BASE_URL}/category/" + urllib.parse.quote("افلام-تركية-مترجمة"),
        },
        {
            "title": "أفلام تركية مدبلجة",
            "url": f"{BASE_URL}/category/" + urllib.parse.quote("افلام-تركية-مدبلجة"),
        },
        {
            "title": "الحلقات المضافة حديثاً",
            "url": f"{BASE_URL}/episodes.html",
        },
    ]


def _extract_year_and_quality(title):
    year = ""
    quality = ""
    m_year = re.search(r"\b(19\d\d|20\d\d)\b", title)
    if m_year:
        year = m_year.group(1)
    m_qual = re.search(
        r"\b(1080p|720p|480p|HD|BluRay|WEB-DL|HDRip)\b", title, re.I)
    if m_qual:
        quality = m_qual.group(1).upper()
    return year, quality


def get_items_list(category_url):
    """Parse list of items (movies, series, episodes) from a category URL."""
    write_log(f"HwnaTurkya fetching items for: {category_url}")
    resp = _request_get(category_url)
    if not resp:
        return []

    soup = BeautifulSoup(resp.text, "html.parser")
    items = []
    seen = set()

    cards = soup.find_all(
        "div",
        class_=lambda c: c and any(
            k in str(c) for k in ["block-post", "block-movie", "slide-movies"]
        ),
    )
    if not cards:
        cards = soup.find_all("div", class_="hover")

    for card in cards:
        a = card.find("a")
        if not a:
            parent = card.parent
            if parent and parent.name == "a":
                a = parent
            else:
                a = card.find_parent("div", class_="block-post")
                if a:
                    a = a.find("a")
        if not a or not a.get("href"):
            continue

        raw_href = a.get("href", "")
        item_url = _normalize_url(raw_href)
        if not item_url or item_url in seen:
            continue
        if not any(k in item_url for k in ["/movies/", "/series/", "/episodes/"]):
            continue

        title = a.get("title") or ""
        if not title:
            h_tag = card.find(["h1", "h2", "h3", "h4"])
            if h_tag:
                title = h_tag.get_text(strip=True)
        if not title:
            title = a.get_text(strip=True)

        title = clean_title(title)
        if not title:
            continue

        # Strip numeric counter prefixes (e.g. "85058.8")
        title = re.sub(r"^\d+(?:\.\d+)?", "", title).strip()

        img = card.find("img") or (card.parent.find("img") if card.parent else None)
        poster = ""
        if img:
            poster = img.get("data-original") or img.get("data-src") or img.get("src") or ""
            if "grey.gif" in poster:
                poster = img.get("data-original") or img.get("data-src") or ""
        poster = _normalize_url(poster)

        rating = ""
        r_el = card.find("div", class_="imdb-rating") or card.find(
            class_=re.compile(r"rating", re.I)
        )
        if r_el:
            r_text = r_el.get_text(strip=True)
            m_r = re.search(r"(\d+(?:\.\d+)?)", r_text)
            if m_r:
                rating = m_r.group(1)

        year, quality = _extract_year_and_quality(title)
        is_series = ("/series/" in item_url)
        item_type = "series" if is_series else "movie"

        seen.add(item_url)
        items.append({
            "title": title,
            "url": item_url,
            "poster": poster,
            "type": item_type,
            "is_series": is_series,
            "rating": rating,
            "year": year,
            "quality": quality,
        })

    # Pagination handling
    pag = soup.find("ul", class_=lambda c: c and "pagination" in c)
    if pag:
        next_a = None
        for a in pag.find_all("a"):
            t = a.get_text(strip=True)
            if "التالى" in t or "التالي" in t or ">" in t:
                next_a = a
                break
        if not next_a:
            active_li = pag.find("li", class_="active")
            if active_li:
                next_li = active_li.find_next_sibling("li")
                if next_li:
                    next_a = next_li.find("a")

        if next_a and next_a.get("href"):
            next_url = _normalize_url(next_a.get("href"))
            if next_url and next_url != category_url:
                items.append({
                    "title": "الصفحة التالية",
                    "url": next_url,
                    "type": "pagination",
                    "is_page": True,
                })

    write_log(f"HwnaTurkya loaded {len(items)} items for {category_url}")
    return items


def _extract_ep_num(title):
    m = re.search(r"الحلقة\s*(\d+)", title)
    if m:
        return int(m.group(1))
    m2 = re.search(r"\b(\d+)\b", title)
    if m2:
        return int(m2.group(1))
    return 0


def get_series_episodes(series_url):
    """
    Extract seasons or episodes for a series.
    - If <div id="getSeasonsBySeries"> contains multiple seasons and user hasn't chosen one,
      return the seasons list so the user can select a season first.
    - Once a season is selected (or if single season), extract all episodes from <ul class="list-episodes">.
    """
    write_log(f"HwnaTurkya fetching episodes for series: {series_url}")
    clean_url = series_url.split("?")[0]
    resp = _request_get(clean_url)
    if not resp:
        return []

    soup = BeautifulSoup(resp.text, "html.parser")

    # Extract series poster from <div class="single-info-poster">
    series_poster = ""
    p_div = soup.find("div", class_="single-info-poster")
    if p_div:
        img = p_div.find("img")
        if img:
            series_poster = img.get("data-original") or img.get("data-src") or img.get("src") or ""
    if not series_poster:
        og_img = soup.find("meta", property="og:image")
        if og_img and og_img.get("content"):
            series_poster = og_img["content"]
    series_poster = _normalize_url(series_poster)

    # 1. Check <div id="getSeasonsBySeries"> for seasons
    season_items = []
    seen_seasons = set()
    seasons_div = soup.find(id="getSeasonsBySeries")
    if seasons_div:
        for block in seasons_div.find_all("div", class_="block-post"):
            a = block.find("a")
            if not a or not a.get("href"):
                continue
            s_url = _normalize_url(a["href"])
            if s_url in seen_seasons:
                continue
            seen_seasons.add(s_url)

            s_name_el = block.find("div", class_="seasonNum")
            s_title = clean_title(s_name_el.get_text(strip=True)) if s_name_el else ""
            if not s_title:
                s_title = clean_title(a.get("title") or a.get_text(strip=True))
            s_title = re.sub(r"^\d+(?:\.\d+)?", "", s_title).strip()

            s_img = block.find("img")
            s_poster = ""
            if s_img:
                s_poster = s_img.get("data-original") or s_img.get("data-src") or s_img.get("src") or ""
                if "grey.gif" in s_poster:
                    s_poster = s_img.get("data-original") or s_img.get("data-src") or ""
            s_poster = _normalize_url(s_poster) or series_poster

            season_items.append({
                "title": s_title or "الموسم",
                "url": f"{s_url}?season_view=1",
                "poster": s_poster,
                "type": "series",
                "is_series": True,
            })

    # If there are multiple seasons and user has not clicked a specific season yet, return seasons!
    if len(season_items) > 1 and "season_view=1" not in series_url:
        write_log(f"HwnaTurkya presenting {len(season_items)} seasons from getSeasonsBySeries")
        return season_items

    # 2. Extract episodes from <ul class="list-episodes">
    episodes = []
    seen = set()

    ep_ul = soup.find("ul", class_=lambda c: c and "list-episodes" in c)
    links = (
        ep_ul.find_all("a")
        if ep_ul
        else [a for a in soup.find_all("a") if "/episodes/" in a.get("href", "")]
    )

    for a in links:
        raw_href = a.get("href", "")
        if not raw_href or "/episodes/" not in raw_href:
            continue
        ep_url = _normalize_url(raw_href)
        if ep_url in seen:
            continue

        title = a.get("title") or a.get_text(strip=True)
        title = clean_title(title)
        title = re.sub(r"^\d+(?:\.\d+)?", "", title).strip()
        ep_num = _extract_ep_num(title)

        seen.add(ep_url)
        episodes.append({
            "title": title or f"الحلقة {ep_num}",
            "url": ep_url,
            "poster": series_poster,
            "type": "episode",
            "is_series": False,
            "ep_num": ep_num,
        })

    episodes.sort(key=lambda x: x["ep_num"] if x["ep_num"] > 0 else 99999)
    write_log(f"HwnaTurkya loaded {len(episodes)} episodes from list-episodes")
    return episodes


def _extract_host_name(url):
    if not url:
        return "Server"
    try:
        parsed = urllib.parse.urlsplit(url)
        domain = parsed.netloc.lower()
        domain = re.sub(r"^www\.", "", domain)
        parts = domain.split(".")
        if len(parts) >= 2:
            return parts[0].capitalize()
        return domain.capitalize()
    except Exception:
        return "Server"


def get_movie_details(item_url):
    """
    Extract watch/download options and metadata for a movie, episode, or series.
    - Poster extracted from <div class="single-info-poster">.
    - Metadata extracted from <div class="singleInfo">.
    - If a series URL is passed, episodes/seasons are returned as selectable options.
    """
    write_log(f"HwnaTurkya fetching details: {item_url}")
    clean_url = item_url.split("?")[0]
    resp = _request_get(clean_url)
    if not resp:
        return None

    soup = BeautifulSoup(resp.text, "html.parser")

    # 1. Poster from <div class="single-info-poster">
    poster = ""
    poster_div = soup.find("div", class_="single-info-poster")
    if poster_div:
        img = poster_div.find("img")
        if img:
            poster = img.get("data-original") or img.get("data-src") or img.get("src") or ""
            if "grey.gif" in poster:
                poster = img.get("data-original") or img.get("data-src") or ""
    if not poster:
        og_img = soup.find("meta", property="og:image")
        if og_img and og_img.get("content"):
            poster = og_img["content"]
    if not poster:
        img_any = soup.find("img", class_=lambda c: c and "img-responsive" in c)
        if img_any:
            poster = img_any.get("data-original") or img_any.get("data-src") or img_any.get("src") or ""
    poster = _normalize_url(poster)
    backdrop = poster

    # 2. Metadata from <div class="singleInfo">
    title = ""
    story_text = ""
    desc_text = ""
    cast_list = []
    genre_list = []
    year = ""
    quality = ""
    series_name = ""
    season_name = ""
    category = ""

    info_div = soup.find("div", class_="singleInfo")
    if info_div:
        h1 = info_div.find("h1")
        if h1:
            title = clean_title(h1.get_text(strip=True))

        story_el = info_div.find("h3", class_="story") or info_div.find("div", class_="the-story")
        if story_el:
            story_text = clean_title(story_el.get_text(" ", strip=True))
            story_text = re.sub(r"^القصة\s*", "", story_text).strip()

        desc_el = info_div.find("h2", class_="the-description")
        if desc_el:
            desc_text = clean_title(desc_el.get_text(" ", strip=True))

        for ul in info_div.find_all("ul", class_=lambda c: c and "single-info" in c):
            sp = ul.find("span")
            label = clean_title(sp.get_text(strip=True)).rstrip(":").strip() if sp else ""
            links = [clean_title(a.get_text(strip=True)) for a in ul.find_all("a") if a.get_text(strip=True)]
            val = ", ".join(dict.fromkeys(links))
            if "الممثلين" in label:
                cast_list = list(dict.fromkeys(links))
            elif "النوع" in label or "التصنيف" in label:
                genre_list = list(dict.fromkeys(links))
            elif "سنة" in label or "الانتاج" in label:
                year = val
            elif "الجودة" in label:
                quality = val
            elif "المسلسل" in label:
                series_name = val
            elif "المواسم" in label:
                season_name = val
            elif "القسم" in label:
                category = val

    if not title:
        og_title = soup.find("meta", property="og:title")
        if og_title and og_title.get("content"):
            title = clean_title(og_title["content"])
        elif soup.title and soup.title.string:
            title = clean_title(soup.title.string)
    title = re.sub(r"\s*-\s*هنا تركيا.*$", "", title).strip()

    if not year or not quality:
        ext_year, ext_q = _extract_year_and_quality(title)
        if not year and ext_year:
            year = ext_year
        if not quality and ext_q:
            quality = ext_q
        if not year and desc_text:
            m_yr = re.search(r"\b(19\d\d|20\d\d)\b", desc_text)
            if m_yr:
                year = m_yr.group(1)

    if not quality:
        quality = "HD"

    # Build concise meta line for display
    meta_parts = []
    if year:
        meta_parts.append(year)
    if quality:
        meta_parts.append(quality)
    if genre_list:
        meta_parts.append(" / ".join(genre_list))
    elif category:
        meta_parts.append(category)
    if season_name:
        meta_parts.append(season_name)
    m_ep = re.search(r"الحلقة\s*(\d+)", title)
    if m_ep and not any("الحلقة" in p for p in meta_parts):
        meta_parts.append(f"الحلقة {m_ep.group(1)}")
    meta = " • ".join(meta_parts) if meta_parts else quality

    # Build plot / story text
    plot_parts = []
    if story_text:
        plot_parts.append(story_text)
    elif desc_text:
        plot_parts.append(desc_text)
    if cast_list:
        plot_parts.append("الممثلين: " + ", ".join(cast_list))
    plot = "\n\n".join(plot_parts)
    if not plot:
        og_desc = soup.find("meta", property="og:description")
        if og_desc and og_desc.get("content"):
            plot = clean_title(og_desc["content"])

    options = []
    seen_urls = set()

    # Case A: If user opens a series page directly in ItemDetailScreen, list seasons & episodes
    if "/series/" in clean_url:
        # Check seasons in <div id="getSeasonsBySeries">
        seasons_div = soup.find(id="getSeasonsBySeries")
        if seasons_div:
            for block in seasons_div.find_all("div", class_="block-post"):
                a = block.find("a")
                if not a or not a.get("href"):
                    continue
                s_url = _normalize_url(a["href"])
                s_name_el = block.find("div", class_="seasonNum")
                s_title = clean_title(s_name_el.get_text(strip=True)) if s_name_el else ""
                if not s_title:
                    s_title = clean_title(a.get("title") or a.get_text(strip=True))
                s_title = re.sub(r"^\d+(?:\.\d+)?", "", s_title).strip()
                if s_url and s_url not in seen_urls:
                    seen_urls.add(s_url)
                    options.append({
                        "label": f"[SEASON] {s_title}",
                        "title": f"[الموسم] {s_title}",
                        "action": "watch",
                        "watch_url": f"{s_url}?season_view=1",
                        "url": f"{s_url}?season_view=1",
                        "server": s_title,
                        "host": s_title,
                        "server_name": s_title,
                        "quality": quality,
                        "size": "",
                        "type": "stream",
                    })

        # Check episodes in <ul class="list-episodes">
        ep_ul = soup.find("ul", class_=lambda c: c and "list-episodes" in c)
        if ep_ul:
            for a in ep_ul.find_all("a"):
                raw_href = a.get("href", "")
                if not raw_href or "/episodes/" not in raw_href:
                    continue
                ep_url = _normalize_url(raw_href)
                if ep_url in seen_urls:
                    continue
                seen_urls.add(ep_url)
                ep_title = clean_title(a.get("title") or a.get_text(strip=True))
                ep_title = re.sub(r"^\d+(?:\.\d+)?", "", ep_title).strip()
                options.append({
                    "label": f"[EPISODE] {ep_title}",
                    "title": f"[حلقة] {ep_title}",
                    "action": "watch",
                    "watch_url": ep_url,
                    "url": ep_url,
                    "server": ep_title,
                    "host": ep_title,
                    "server_name": ep_title,
                    "quality": quality,
                    "size": "",
                    "type": "stream",
                })

        write_log(f"HwnaTurkya loaded {len(options)} series navigation options for: {title}")
        return {
            "title": title,
            "original_title": title,
            "url": clean_url,
            "poster": poster,
            "backdrop": backdrop,
            "plot": plot,
            "description": plot,
            "story": story_text or desc_text,
            "meta": meta,
            "year": year,
            "quality": quality,
            "genre": ", ".join(genre_list),
            "genres": genre_list,
            "cast": cast_list,
            "series_name": series_name,
            "season_name": season_name,
            "category": category,
            "options": options,
            "type": "series",
        }

    # Case B: Movie or Episode page
    # 1. Direct download links on the page (ul.download a.server)
    for a in soup.find_all("a", class_=lambda c: c and "server" in c):
        href = a.get("href", "")
        if href and href.startswith("http") and "#" not in href:
            srv_title = clean_title(a.get_text(strip=True)) or _extract_host_name(href)
            norm_href = _clean_server_url(href)
            if norm_href not in seen_urls:
                seen_urls.add(norm_href)
                options.append({
                    "label": f"[DOWNLOAD] {srv_title}",
                    "title": f"[تحميل] {srv_title}",
                    "action": "download",
                    "download_url": norm_href,
                    "url": norm_href,
                    "server": srv_title,
                    "host": srv_title,
                    "server_name": srv_title,
                    "quality": quality,
                    "size": "",
                    "type": "download",
                })

    # 2. Watch page URL
    watch_url = None
    btn_watch = soup.find("a", class_="btn-servView")
    if btn_watch and btn_watch.get("href"):
        watch_url = _normalize_url(btn_watch["href"])
    elif "/episodes/" in clean_url:
        watch_url = clean_url.replace("/episodes/", "/watch_episodes/")
    elif "/movies/" in clean_url:
        watch_url = clean_url.replace("/movies/", "/watch_movies/")

    # 3. Fetch watch page to extract servers
    if watch_url:
        w_resp = _request_get(watch_url, referer=clean_url)
        if w_resp:
            w_soup = BeautifulSoup(w_resp.text, "html.parser")
            for ifr in w_soup.find_all("iframe"):
                src = ifr.get("src") or ifr.get("data-src")
                if (
                    src
                    and not src.startswith("about:")
                    and "effectivecpm" not in src
                    and "highperformanceformat" not in src
                ):
                    src = _clean_server_url(src)
                    if src not in seen_urls:
                        seen_urls.add(src)
                        host = _extract_host_name(src)
                        options.append({
                            "label": f"[WATCH] {host}",
                            "title": f"[مشاهدة] {host}",
                            "action": "watch",
                            "watch_url": src,
                            "url": src,
                            "server": host,
                            "host": host,
                            "server_name": host,
                            "quality": quality,
                            "size": "",
                            "type": "stream",
                        })

            m_post = re.search(r'postID\s*=\s*["\'](\d+)["\']', w_resp.text)
            post_id = m_post.group(1) if m_post else None

            m_base = re.search(r'baseUrl\s*=\s*["\'](https?://[^"\']+)["\']', w_resp.text)
            ajax_base = m_base.group(1).rstrip("/") if m_base else BASE_URL

            srv_items = []
            srv_container = w_soup.find("div", class_="servers")
            if srv_container:
                for li in srv_container.find_all("li"):
                    onclick = li.get("onclick", "")
                    m_clk = re.search(r"getPlayer\(['\"]([^'\"]+)['\"]\)", onclick)
                    if m_clk:
                        srv_items.append(m_clk.group(1))

            if not srv_items:
                for match in re.finditer(r"getPlayer\(['\"]([^'\"]+)['\"]\)", w_resp.text):
                    if match.group(1) not in srv_items:
                        srv_items.append(match.group(1))

            if post_id and srv_items:
                ajax_url = f"{ajax_base}/ajax/getPlayer"
                ajax_headers = get_headers(referer=watch_url)
                ajax_headers["X-Requested-With"] = "XMLHttpRequest"
                ajax_headers["Content-Type"] = "application/x-www-form-urlencoded; charset=UTF-8"

                for serv_name in srv_items:
                    try:
                        p_data = {
                            "server": serv_name,
                            "postID": post_id,
                            "Ajax": "1",
                        }
                        p_resp = session.post(
                            ajax_url, data=p_data, headers=ajax_headers, timeout=8
                        )
                        if p_resp.status_code == 200 and p_resp.text:
                            m_src = re.search(
                                r"""<iframe[^>]+src=['"]([^'"]+)['"]""",
                                p_resp.text,
                                re.I,
                            )
                            if m_src:
                                embed_url = _clean_server_url(m_src.group(1))
                                if embed_url and embed_url not in seen_urls:
                                    seen_urls.add(embed_url)
                                    host = _extract_host_name(embed_url)
                                    options.append({
                                        "label": f"[WATCH] {host} ({serv_name})",
                                        "title": f"[مشاهدة] {host} ({serv_name})",
                                        "action": "watch",
                                        "watch_url": embed_url,
                                        "url": embed_url,
                                        "server": host,
                                        "host": host,
                                        "server_name": serv_name,
                                        "quality": quality,
                                        "size": "",
                                        "type": "stream",
                                    })
                    except Exception as e:
                        write_log(
                            f"HwnaTurkya error fetching player for {serv_name}: {e}"
                        )

    write_log(f"HwnaTurkya loaded {len(options)} options for: {title}")
    return {
        "title": title,
        "original_title": title,
        "url": clean_url,
        "poster": poster,
        "backdrop": backdrop,
        "plot": plot,
        "description": plot,
        "story": story_text or desc_text,
        "meta": meta,
        "year": year,
        "quality": quality,
        "genre": ", ".join(genre_list),
        "genres": genre_list,
        "cast": cast_list,
        "series_name": series_name,
        "season_name": season_name,
        "category": category,
        "options": options,
        "type": "episode" if "/episodes/" in clean_url else "movie",
    }


def get_video_stream_url(watch_url):
    """Resolve embed stream URL to playable media stream."""
    write_log(f"HwnaTurkya resolving watch link: {watch_url}")
    return url_parser.resolve(watch_url, referer=BASE_URL)


def get_direct_file_url(download_url):
    """Resolve download URL to direct file link."""
    write_log(f"HwnaTurkya resolving download link: {download_url}")
    return url_parser.resolve(download_url, referer=BASE_URL)


def search(query):
    """Search HwnaTurkya for movies and series."""
    if not query:
        return []

    write_log(f"HwnaTurkya searching for: {query}")
    resp = _request_get(BASE_URL)
    if not resp:
        return []

    soup = BeautifulSoup(resp.text, "html.parser")
    csrf_inp = soup.find("input", {"name": "csrf_VideoOnline"})
    csrf_token = csrf_inp["value"] if csrf_inp else ""

    search_url = f"{BASE_URL}/filtering.html"
    s_headers = get_headers(referer=BASE_URL)
    s_headers["Content-Type"] = "application/x-www-form-urlencoded"

    s_data = {
        "csrf_VideoOnline": csrf_token,
        "search": query,
        "btn-search": "البحث",
    }

    try:
        p_resp = session.post(
            search_url, data=s_data, headers=s_headers, timeout=12
        )
        if p_resp.status_code != 200:
            return []

        s_soup = BeautifulSoup(p_resp.text, "html.parser")
        items = []
        seen = set()

        cards = s_soup.find_all(
            "div",
            class_=lambda c: c and any(
                k in str(c) for k in ["block-post", "block-movie", "slide-movies"]
            ),
        )
        if not cards:
            cards = s_soup.find_all("div", class_="hover")

        for card in cards:
            a = card.find("a")
            if not a:
                parent = card.parent
                if parent and parent.name == "a":
                    a = parent
                else:
                    a = card.find_parent("div", class_="block-post")
                    if a:
                        a = a.find("a")
            if not a or not a.get("href"):
                continue

            raw_href = a.get("href", "")
            item_url = _normalize_url(raw_href)
            if not item_url or item_url in seen:
                continue
            if not any(k in item_url for k in ["/movies/", "/series/", "/episodes/"]):
                continue

            title = a.get("title") or ""
            if not title:
                h_tag = card.find(["h1", "h2", "h3", "h4"])
                if h_tag:
                    title = h_tag.get_text(strip=True)
            if not title:
                title = a.get_text(strip=True)

            title = clean_title(title)
            title = re.sub(r"^\d+(?:\.\d+)?", "", title).strip()
            if not title:
                continue

            img = card.find("img") or (card.parent.find("img") if card.parent else None)
            poster = ""
            if img:
                poster = img.get("data-original") or img.get("data-src") or img.get("src") or ""
                if "grey.gif" in poster:
                    poster = img.get("data-original") or img.get("data-src") or ""
            poster = _normalize_url(poster)

            year, quality = _extract_year_and_quality(title)
            is_series = ("/series/" in item_url)
            item_type = "series" if is_series else "movie"

            seen.add(item_url)
            items.append({
                "title": title,
                "url": item_url,
                "poster": poster,
                "type": item_type,
                "is_series": is_series,
                "year": year,
                "quality": quality,
            })

        write_log(f"HwnaTurkya search returned {len(items)} results for '{query}'")
        return items
    except Exception as e:
        write_log(f"HwnaTurkya search error: {e}")
        return []
