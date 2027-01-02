import base64
import json
import re
import urllib.parse
from bs4 import BeautifulSoup
import requests
import urllib3

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

BASE_URL = "https://moviztime.world"

session = requests.Session()
session.verify = False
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
    ref = referer or f"{BASE_URL}/"
    try:
        ref = urllib.parse.quote(urllib.parse.unquote(ref), safe=":/?&=#%")
    except Exception:
        ref = f"{BASE_URL}/"
    return {
        "User-Agent": get_current_user_agent(),
        "Referer": ref,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "ar,en-US;q=0.7,en;q=0.3",
    }


def _normalize_url(url, base=None):
    if not url:
        return ""
    u = str(url).strip()
    target_base = base or BASE_URL
    if u.startswith("//"):
        u = "https:" + u
    elif not u.startswith(("http://", "https://")):
        u = urllib.parse.urljoin(f"{target_base.rstrip('/')}/", u)
    try:
        return urllib.parse.quote(urllib.parse.unquote(u), safe=":/?&=#%")
    except Exception:
        return u


def _request_get(url, referer=None, timeout=12):
    global BASE_URL
    norm_url = _normalize_url(url)
    try:
        resp = session.get(norm_url, headers=get_headers(referer=referer), timeout=timeout)
        if resp.status_code == 200:
            if resp.url and resp.url.startswith(("http://", "https://")):
                live_origin = _get_origin(resp.url)
                if live_origin and "moviztime" in live_origin.lower() and live_origin != BASE_URL:
                    BASE_URL = live_origin
            return resp
        write_log(f"MovizTime _request_get status {resp.status_code} for {norm_url}")
    except Exception as e:
        write_log(f"MovizTime _request_get error on {norm_url}: {e}")
    return None


def clean_title(title):
    if not title:
        return ""
    t = str(title).strip()
    t = re.sub(r"[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def get_categories():
    """Return categorized navigation for MovizTime."""
    write_log("MovizTime fetching categories")
    return [
        {
            "title": "أحدث الإضافات (Latest Releases)",
            "url": f"{BASE_URL}/",
            "icon": "cat_latest.png",
        },
        {
            "title": "IMDb Top 250",
            "url": f"{BASE_URL}/category/imdb-top-250/",
            "icon": "cat_movies.png",
        },
        {
            "title": "أفلام أجنبية (Foreign Movies)",
            "url": f"{BASE_URL}/category/%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d8%a3%d8%ac%d9%86%d8%a8%d9%8a%d8%a9/",
            "icon": "cat_movies.png",
        },
        {
            "title": "أفلام 2026 (2026 Movies)",
            "url": f"{BASE_URL}/category/%d8%a3%d9%81%d9%84%d8%a7%d9%85-2026/",
            "icon": "cat_movies.png",
        },
        {
            "title": "أفلام 2025 (2025 Movies)",
            "url": f"{BASE_URL}/category/%d8%a3%d9%81%d9%84%d8%a7%d9%85-2025/",
            "icon": "cat_movies.png",
        },
        {
            "title": "أفلام 2024 (2024 Movies)",
            "url": f"{BASE_URL}/category/%d8%a3%d9%81%d9%84%d8%a7%d9%85-2024/",
            "icon": "cat_movies.png",
        },
        {
            "title": "اكشن (Action)",
            "url": f"{BASE_URL}/category/%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d8%a3%d8%ac%d9%86%d8%a8%d9%8a%d8%a9/action/",
            "icon": "cat_movies.png",
        },
        {
            "title": "دراما (Drama)",
            "url": f"{BASE_URL}/category/%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d8%a3%d8%ac%d9%86%d8%a8%d9%8a%d8%a9/drama/",
            "icon": "cat_movies.png",
        },
        {
            "title": "رعب (Horror)",
            "url": f"{BASE_URL}/category/%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d8%a3%d8%ac%d9%86%d8%a8%d9%8a%d8%a9/%d8%b1%d8%b9%d8%a8-%d9%85%d8%aa%d8%b1%d8%ac%d9%85/",
            "icon": "cat_movies.png",
        },
        {
            "title": "كوميدي (Comedy)",
            "url": f"{BASE_URL}/category/%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d8%a3%d8%ac%d9%86%d8%a8%d9%8a%d8%a9/comedy/",
            "icon": "cat_movies.png",
        },
        {
            "title": "رومانسي (Romance)",
            "url": f"{BASE_URL}/category/%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d8%a3%d8%ac%d9%86%d8%a8%d9%8a%d8%a9/%d8%b1%d9%88%d9%85%d8%a7%d9%86%d8%b3%d9%8a/",
            "icon": "cat_movies.png",
        },
        {
            "title": "أفلام آسيوية (Asian Movies)",
            "url": f"{BASE_URL}/category/%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d8%a2%d8%b3%d9%8a%d9%88%d9%8a%d8%a9-%d9%85%d8%aa%d8%b1%d8%ac%d9%85%d8%a9/",
            "icon": "cat_movies.png",
        },
        {
            "title": "أفلام هندية (Indian Movies)",
            "url": f"{BASE_URL}/category/%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d9%87%d9%86%d8%af%d9%8a%d8%a9/",
            "icon": "cat_movies.png",
        },
        {
            "title": "أفلام تركية (Turkish Movies)",
            "url": f"{BASE_URL}/category/%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d8%aa%d8%b1%d9%83%d9%8a%d8%a9/",
            "icon": "cat_movies.png",
        },
        {
            "title": "أنيميشن (Animation)",
            "url": f"{BASE_URL}/category/%d8%a3%d9%86%d9%8a%d9%85%d9%8a%d8%b4%d9%86/",
            "icon": "cat_anime.png",
        },
        {
            "title": "أفلام وثائقية (Documentaries)",
            "url": f"{BASE_URL}/category/%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d9%88%d8%ab%d8%a7%d8%a6%d9%82%d9%8a%d8%a9/",
            "icon": "cat_movies.png",
        },
        {
            "title": "مسلسلات أجنبية (Foreign Series)",
            "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a3%d8%ac%d9%86%d8%a8%d9%8a%d8%a9-%d9%85%d8%aa%d8%b1%d8%ac%d9%85%d8%a9-e/",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "مسلسلات كورية (Korean Series)",
            "url": f"{BASE_URL}/category/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d9%83%d9%88%d8%b1%d9%8a%d8%a9/",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "أفلام أنمي (Anime Movies)",
            "url": f"{BASE_URL}/category/%d9%82%d8%a7%d8%a6%d9%85%d8%a9-%d8%a7%d9%84%d8%a3%d9%86%d9%85%d9%8a-b/%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d8%a3%d9%86%d9%85%d9%8a/",
            "icon": "cat_anime.png",
        },
        {
            "title": "مسلسلات أنمي (Anime Series)",
            "url": f"{BASE_URL}/category/%d9%82%d8%a7%d8%a6%d9%85%d8%a9-%d8%a7%d9%84%d8%a3%d9%86%d9%85%d9%8a-b/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a3%d9%86%d9%85%d9%8a/",
            "icon": "cat_anime.png",
        },
        {
            "title": "برامج تلفزيونية (TV Programs)",
            "url": f"{BASE_URL}/category/%d8%a8%d8%b1%d8%a7%d9%85%d8%ac-%d8%aa%d9%84%d9%81%d8%b2%d9%8a%d9%88%d9%86%d9%8a%d8%a9/",
            "icon": "cat_tvshow.png",
        },
    ]


def _extract_year(title):
    if not title:
        return ""
    m = re.search(r"\b(19\d{2}|20\d{2})\b", title)
    return m.group(1) if m else ""


def get_items_list(category_url):
    """Parse list of movies/series from category, homepage, or search results."""
    write_log(f"MovizTime fetching items: {category_url}")
    items = []

    resp = _request_get(category_url)
    if not resp:
        return items

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        page_origin = _get_origin(resp.url or category_url)
        seen_urls = set()

        # Both movie (.post) and series (.type-series) cards live inside article.pinbox or div.post
        cards = soup.select("article.pinbox")
        if not cards:
            cards = soup.select("div.post, div.type-series")

        for card in cards:
            a_tag = card.select_one("p.thumb a[href], h2.title-2 a[href], a[href]")
            if not a_tag:
                continue

            full_url = _normalize_url(a_tag["href"], page_origin)
            if not full_url or full_url in seen_urls or "/category/" in full_url:
                continue
            seen_urls.add(full_url)

            title_el = card.select_one("h2.title-2 a, .title a")
            title = clean_title(
                (title_el.get_text(" ", strip=True) if title_el else "")
                or a_tag.get("title")
                or a_tag.get_text(" ", strip=True)
            )
            if not title:
                continue

            img = card.find("img")
            poster = ""
            if img:
                poster = _normalize_url(
                    img.get("data-src") or img.get("data-lazy-src") or img.get("src") or "",
                    page_origin,
                )

            q_tag = card.select_one("._quality_tag")
            quality = clean_title(q_tag.get_text(" ", strip=True)) if q_tag else "HD"

            is_series = (
                "/series/" in full_url
                or bool(card.select_one(".type-series"))
                or any(kw in title for kw in ["مسلسل", "الموسم"])
            )

            items.append({
                "title": title,
                "original_title": title,
                "url": full_url,
                "poster": poster,
                "backdrop": poster,
                "year": _extract_year(title),
                "quality": quality or "HD",
                "rating": "HD",
                "type": "series" if is_series else "movie",
            })

        # Pagination (.posts-navigation a)
        pag = soup.select_one(".posts-navigation, .pagination, .nav-links")
        if pag:
            for p_a in pag.find_all("a", href=True):
                p_txt = p_a.get_text(" ", strip=True)
                p_href = p_a["href"]
                if any(k in p_txt for k in ["الصفحة التالية", "التالي", "Next", "»"]):
                    next_url = _normalize_url(p_href, page_origin)
                    if next_url and next_url not in seen_urls:
                        items.append({
                            "title": "الصفحة التالية",
                            "url": next_url,
                            "type": "pagination",
                            "direction": "next",
                        })
                    break

    except Exception as e:
        write_log(f"MovizTime get_items_list error: {e}")

    write_log(f"MovizTime loaded {len(items)} items from {category_url}")
    return items


def _decode_embed_url(raw_val, page_origin=None):
    """Decode moviztime.world data-embed (raw or Base64 URL / <iframe src="...">)."""
    if not raw_val:
        return ""
    s = str(raw_val).strip()
    if not s:
        return ""
    candidates = [s]
    if not s.startswith(("http://", "https://", "//", "<")):
        try:
            padded = s + ("=" * (-len(s) % 4))
            decoded = base64.b64decode(padded).decode("utf-8", "ignore").strip()
            if decoded:
                candidates.insert(0, decoded)
        except Exception:
            pass
    for cand in candidates:
        m_src = re.search(r'src=["\']([^"\']+)["\']', cand, re.I)
        if m_src:
            return _normalize_url(m_src.group(1), page_origin)
        if cand.startswith(("http://", "https://", "//")):
            return _normalize_url(cand, page_origin)
        m_url = re.search(r"(https?://[^\s\"'<>]+)", cand, re.I)
        if m_url:
            return _normalize_url(m_url.group(1), page_origin)
    return ""


def _parse_series_blocks(soup, page_origin):
    """Extract ordered episodes and their server links from .servers-block sections."""
    episodes_map = {}
    episode_order = []

    for block in soup.select(".servers-block"):
        srv_title_el = block.select_one(".title")
        srv_name = clean_title(srv_title_el.get_text(" ", strip=True)) if srv_title_el else "السيرفر"
        for btn in block.select(".ep-item"):
            ep_title = clean_title(btn.get_text(" ", strip=True))
            if not ep_title:
                continue
            embed_url = _decode_embed_url(btn.get("data-embed"), page_origin)
            if not embed_url:
                onclick = btn.get("onclick") or ""
                m_url = re.search(r"location\.href\s*=\s*['\"]([^'\"]+)['\"]", onclick)
                if m_url:
                    embed_url = _normalize_url(m_url.group(1), page_origin)
            if not embed_url:
                raw_fallback = btn.get("data-url") or btn.get("data-src") or btn.get("href") or ""
                if raw_fallback:
                    embed_url = _normalize_url(raw_fallback, page_origin)
            if not embed_url:
                continue
            if ep_title not in episodes_map:
                episodes_map[ep_title] = []
                episode_order.append(ep_title)
            episodes_map[ep_title].append((srv_name, embed_url))

    return episode_order, episodes_map


def _extract_ep_num(title, fallback=1):
    m = re.search(r"(\d+)", title or "")
    return int(m.group(1)) if m else fallback


def get_series_episodes(series_url):
    """Extract episodes for a MovizTime series page."""
    write_log(f"MovizTime fetching series episodes: {series_url}")
    episodes = []

    resp = _request_get(series_url)
    if not resp:
        return episodes

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        page_origin = _get_origin(resp.url or series_url)

        poster_img = soup.select_one(".__movies_details_box img.post__thumb, .post__thumb")
        series_poster = _normalize_url(poster_img.get("src") or "", page_origin) if poster_img else ""

        plot = ""
        for p in soup.select("p.movie_details_section"):
            ttl = p.select_one(".ttl")
            cntt = p.select_one(".cntt")
            if ttl and cntt and "قصة" in ttl.get_text():
                plot = clean_title(cntt.get_text(" ", strip=True))
                break

        episode_order, episodes_map = _parse_series_blocks(soup, page_origin)
        for idx, ep_title in enumerate(episode_order, start=1):
            srvs = episodes_map[ep_title]
            # Encode series_url#ep=<title> so get_movie_details returns all servers for this episode
            ep_url = f"{series_url.split('#')[0]}#ep={urllib.parse.quote(ep_title)}"
            episodes.append({
                "title": ep_title,
                "original_title": ep_title,
                "url": ep_url,
                "poster": series_poster,
                "backdrop": series_poster,
                "plot": plot,
                "season": 1,
                "episode": _extract_ep_num(ep_title, idx),
                "type": "episode",
            })

    except Exception as e:
        write_log(f"MovizTime get_series_episodes error: {e}")

    write_log(f"MovizTime loaded {len(episodes)} episodes from {series_url}")
    return episodes


def _extract_host_name(url):
    if not url:
        return "Server"
    try:
        domain = urllib.parse.urlparse(url).netloc.replace("www.", "").lower()
        if "vidhls" in domain:
            return "VidHLS"
        parts = domain.split(".")
        return parts[-2].capitalize() if len(parts) >= 2 else domain.capitalize()
    except Exception:
        return "Server"


def get_movie_details(movie_url):
    """Fetch movie or episode details and streaming server options."""
    details = {
        "title": "",
        "original_title": "",
        "url": movie_url,
        "poster": "",
        "backdrop": "",
        "plot": "",
        "rating": "HD",
        "year": "",
        "genre": "",
        "quality": "HD",
        "options": [],
        "type": "movie",
    }

    try:
        write_log(f"MovizTime fetching movie details: {movie_url}")
        target_ep = None
        fetch_url = movie_url
        if "#ep=" in movie_url:
            fetch_url, ep_frag = movie_url.split("#ep=", 1)
            target_ep = urllib.parse.unquote(ep_frag)

        resp = _request_get(fetch_url)
        if not resp:
            return details

        soup = BeautifulSoup(resp.text, "html.parser")
        page_origin = _get_origin(resp.url or fetch_url)

        h1 = soup.select_one("h1.title-3, h1")
        title = clean_title(h1.get_text(" ", strip=True)) if h1 else ""
        if target_ep and title:
            title = f"{title} - {target_ep}"
        details["title"] = title
        details["original_title"] = title

        poster_img = soup.select_one(".__movies_details_box img.post__thumb, .post__thumb")
        if poster_img:
            details["poster"] = _normalize_url(
                poster_img.get("data-src") or poster_img.get("src") or "",
                page_origin,
            )
            details["backdrop"] = details["poster"]

        for p in soup.select("p.movie_details_section"):
            ttl = p.select_one(".ttl")
            cntt = p.select_one(".cntt")
            if not ttl or not cntt:
                continue
            label = ttl.get_text(" ", strip=True)
            val = clean_title(cntt.get_text(" ", strip=True))
            if "سنة" in label:
                details["year"] = val
            elif "نوع" in label:
                details["genre"] = val
            elif "جودة" in label:
                details["quality"] = val or "HD"
            elif "تقييم" in label and val:
                details["rating"] = val
            elif "قصة" in label:
                details["plot"] = val

        if not details["year"]:
            details["year"] = _extract_year(title)

        options = []
        seen_urls = set()

        # Case 1: Episode from a series page (#ep=...)
        if target_ep:
            _, episodes_map = _parse_series_blocks(soup, page_origin)
            for srv_name, embed_url in episodes_map.get(target_ep, []):
                if embed_url in seen_urls:
                    continue
                seen_urls.add(embed_url)
                host_name = _extract_host_name(embed_url)
                options.append({
                    "title": f"[مشاهدة] - {host_name} ({srv_name})",
                    "action": "watch",
                    "watch_url": embed_url,
                    "server": host_name,
                    "host": host_name,
                    "server_name": srv_name,
                    "quality": details["quality"] or "HD",
                    "size": "",
                })
        else:
            # Case 2: Movie page (#servers_tabs)
            btn_names = {}
            for btn in soup.select("#servers_tabs .tabs_btns .server_btn"):
                t_id = btn.get("data-target-tab")
                if t_id:
                    btn_names[t_id] = clean_title(btn.get_text(" ", strip=True))

            for tab in soup.select("#servers_tabs .tabs_content .single_tab"):
                t_id = tab.get("data-tab-id", "")
                srv_name = btn_names.get(t_id) or "السيرفر"
                ifr_src = _decode_embed_url(tab.get("data-embed"), page_origin)
                if not ifr_src:
                    ifr = tab.find("iframe")
                    if ifr:
                        ifr_src = _normalize_url(ifr.get("data-src") or ifr.get("src") or "", page_origin)
                if not ifr_src or ifr_src in seen_urls:
                    continue
                seen_urls.add(ifr_src)
                host_name = _extract_host_name(ifr_src)
                options.append({
                    "title": f"[مشاهدة] - {host_name} ({srv_name})",
                    "action": "watch",
                    "watch_url": ifr_src,
                    "server": host_name,
                    "host": host_name,
                    "server_name": srv_name,
                    "quality": details["quality"] or "HD",
                    "size": "",
                })

            # Fallback: any standalone [data-embed] or iframe with vidhls/embed
            if not options:
                for el in soup.select("[data-embed]"):
                    ifr_src = _decode_embed_url(el.get("data-embed"), page_origin)
                    if not ifr_src or ifr_src in seen_urls or any(k in ifr_src for k in ("facebook", "twitter", "ads")):
                        continue
                    seen_urls.add(ifr_src)
                    host_name = _extract_host_name(ifr_src)
                    options.append({
                        "title": f"[مشاهدة] - {host_name}",
                        "action": "watch",
                        "watch_url": ifr_src,
                        "server": host_name,
                        "host": host_name,
                        "server_name": host_name,
                        "quality": details["quality"] or "HD",
                        "size": "",
                    })
            if not options:
                for ifr in soup.find_all("iframe"):
                    ifr_src = _normalize_url(ifr.get("data-src") or ifr.get("src") or "", page_origin)
                    if not ifr_src or ifr_src in seen_urls or any(k in ifr_src for k in ("facebook", "twitter", "ads")):
                        continue
                    seen_urls.add(ifr_src)
                    host_name = _extract_host_name(ifr_src)
                    options.append({
                        "title": f"[مشاهدة] - {host_name}",
                        "action": "watch",
                        "watch_url": ifr_src,
                        "server": host_name,
                        "host": host_name,
                        "server_name": host_name,
                        "quality": details["quality"] or "HD",
                        "size": "",
                    })

        details["options"] = options

    except Exception as e:
        write_log(f"MovizTime get_movie_details error: {e}")

    write_log(f"MovizTime loaded {len(details['options'])} options for: {details['title']}")
    return details


def _resolve_vidhls(player_url):
    """Resolve vidhls.com FirePlayer embed to an HLS stream URL."""
    try:
        parsed = urllib.parse.urlparse(player_url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        ua = get_current_user_agent()
        resp = session.get(
            player_url,
            headers={"User-Agent": ua, "Referer": f"{BASE_URL}/"},
            timeout=12,
        )
        if resp.status_code != 200:
            return None

        m_fp = re.search(r"FirePlayer\([^,]+,\s*(\{.*?\}),\s*(?:true|false)\);", resp.text, re.DOTALL)
        if m_fp:
            fp_data = json.loads(m_fp.group(1))
            video_url = (fp_data.get("videoUrl") or "").replace("\\/", "/")
            video_server = str(fp_data.get("videoServer") or "")
            host_list = fp_data.get("hostList") or {}

            if video_url and video_server and video_server in host_list:
                # FirePlayer JS uses window.location.hostname + videoUrl + '?s=' + videoServer
                hls_url = f"{origin}{video_url}?s={video_server}"
                variants = LiteUrlParser(session=session).get_direct_m3u8_playlist(
                    hls_url,
                    headers={"User-Agent": ua, "Referer": f"{origin}/"},
                )
                if variants and variants[0].get("url"):
                    hls_url = variants[0]["url"]
                return {
                    "type": "hls",
                    "stream_url": hls_url,
                    "referer": f"{origin}/",
                    "user_agent": ua,
                }

            for src in fp_data.get("videoData", {}).get("videoSources", []):
                f_url = (src.get("file") or "").replace("\\/", "/")
                if f_url.startswith("http"):
                    return {
                        "type": "hls" if "hls" in str(src.get("type", "")).lower() or ".m3u8" in f_url else "mp4",
                        "stream_url": f_url,
                        "referer": f"{origin}/",
                        "user_agent": ua,
                    }
    except Exception as e:
        write_log(f"MovizTime _resolve_vidhls error: {e}")
    return None


def get_video_stream_url(watch_url):
    """Resolve MovizTime / VidHLS embed URL to a playable stream."""
    write_log(f"MovizTime resolving stream URL: {watch_url}")
    if not watch_url:
        return None

    try:
        parser = LiteUrlParser(session=session)
        res = parser.resolve(watch_url, referer=f"{BASE_URL}/")
        if res:
            return res
    except Exception as e:
        write_log(f"MovizTime get_video_stream_url error: {e}")

    if "vidhls." in watch_url.lower() or "/player/index.php" in watch_url.lower():
        res = _resolve_vidhls(watch_url)
        if res:
            return res

    return None


def get_direct_file_url(download_url):
    return get_video_stream_url(download_url)


def get_search_url(query):
    if not query:
        return ""
    return f"{BASE_URL}/?s={urllib.parse.quote_plus(str(query).strip())}"


def search(query):
    """Search MovizTime for movies and series."""
    write_log(f"MovizTime searching for: {query}")
    if not query:
        return []
    return get_items_list(get_search_url(query))
