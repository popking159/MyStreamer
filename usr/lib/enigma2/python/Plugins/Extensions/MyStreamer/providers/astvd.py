import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://astvdrama.net"
API_URL = "https://asiawiki.me/wp-admin/admin-ajax.php"
WORKER_PROXY = "https://a.ahmed3311154.workers.dev/?url="

session = requests.Session()
adapter = requests.adapters.HTTPAdapter(
    pool_connections=10, pool_maxsize=10, max_retries=3
)
session.mount("http://", adapter)
session.mount("https://", adapter)


def clean_title(title):
    if not title:
        return ""
    t = str(title).strip()
    t = re.sub(
        r"[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]",
        " ",
        t,
    )
    t = re.sub(
        r"[\s\-–—|_]*(?:موقع\s+)?"
        r"(?:اسيا\s*دراما|اسيا\s*TV\s*دراما|Asia\s*Tv\s*Drama"
        r"|Asia\s*Drama|astvd).*$",
        "",
        t,
        flags=re.IGNORECASE,
    ).strip()
    t = re.sub(r"\s+", " ", t).strip()
    return t


def get_headers(referer=None):
    ref = referer or f"{BASE_URL}/"
    if ref:
        try:
            ref = urllib.parse.quote(ref, safe=":/?&=#%")
        except Exception:
            ref = f"{BASE_URL}/"
    return {
        "User-Agent": get_current_user_agent(),
        "Referer": ref,
        "Accept": (
            "text/html,application/xhtml+xml,application/xml;q=0.9,"
            "image/avif,image/webp,*/*;q=0.8"
        ),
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
    try:
        return urllib.parse.quote(u, safe=":/?&=#%")
    except Exception:
        return u


def _to_proxy_url(url):
    return f"{WORKER_PROXY}{urllib.parse.quote(url, safe=':/?&=#')}"


def _clean_soup(soup):
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()


def _request_get(url, referer=None, timeout=12):
    norm_url = _normalize_url(url)
    try:
        resp = session.get(
            norm_url, headers=get_headers(referer=referer), timeout=timeout
        )
        if resp.status_code == 200 and resp.text:
            return resp
        if resp.status_code in [403, 503]:
            proxy_url = _to_proxy_url(norm_url)
            resp2 = session.get(
                proxy_url,
                headers=get_headers(referer=referer),
                timeout=timeout + 5,
            )
            if resp2.status_code == 200 and resp2.text:
                return resp2
        write_log(f"Astvd request status {resp.status_code} for {norm_url}")
    except Exception as e:
        write_log(
            f"Astvd request direct failed ({e}), trying proxy: {norm_url}"
        )
        try:
            proxy_url = _to_proxy_url(norm_url)
            resp2 = session.get(
                proxy_url,
                headers=get_headers(referer=referer),
                timeout=timeout + 5,
            )
            if resp2.status_code == 200 and resp2.text:
                return resp2
        except Exception as ep:
            write_log(f"Astvd proxy failed ({ep})")
    return None


def get_categories():
    return [
        {
            "id": "latest_episodes",
            "title": "الحلقات الجديدة",
            "url": (
                f"{BASE_URL}/"
                "%d8%a7%d9%84%d8%ad%d9%84%d9%82%d8%a7%d8%aa-"
                "%d8%a7%d9%84%d8%ac%d8%af%d9%8a%d8%af%d8%a9/"
            ),
            "type": "episodes",
        },
        {
            "id": "korean_drama",
            "title": "الدراما الكورية",
            "url": (
                f"{BASE_URL}/types/"
                "%d8%a7%d9%84%d8%af%d8%b1%d8%a7%d9%85%d8%a7-"
                "%d8%a7%d9%84%d9%83%d9%88%d8%b1%d9%8a%d8%a9/"
            ),
            "type": "series",
        },
        {
            "id": "chinese_drama",
            "title": "الدراما الصينية",
            "url": (
                f"{BASE_URL}/types/"
                "%d8%a7%d9%84%d8%af%d8%b1%d8%a7%d9%85%d8%a7-"
                "%d8%a7%d9%84%d8%b5%d9%8a%d9%86%d9%8a%d8%a9/"
            ),
            "type": "series",
        },
        {
            "id": "thai_drama",
            "title": "الدراما التايلاندية",
            "url": (
                f"{BASE_URL}/types/"
                "%d8%a7%d9%84%d8%af%d8%b1%d8%a7%d9%85%d8%a7-"
                "%d8%a7%d9%84%d8%aa%d8%a7%d9%8a%d9%84%d9%86"
                "%d8%af%d9%8a%d8%a9/"
            ),
            "type": "series",
        },
        {
            "id": "taiwanese_drama",
            "title": "الدراما التايوانية",
            "url": (
                f"{BASE_URL}/types/"
                "%d8%a7%d9%84%d8%af%d8%b1%d8%a7%d9%85%d8%a7-"
                "%d8%a7%d9%84%d8%aa%d8%a7%d9%8a%d9%88%d9%86"
                "%d9%8a%d8%a9/"
            ),
            "type": "series",
        },
        {
            "id": "japanese_drama",
            "title": "الدراما اليابانية",
            "url": (
                f"{BASE_URL}/types/"
                "%d8%a7%d9%84%d8%af%d8%b1%d8%a7%d9%85%d8%a7-"
                "%d8%a7%d9%84%d9%8a%d8%a7%d8%a8%d8%a7%d9%86"
                "%d9%8a%d8%a9/"
            ),
            "type": "series",
        },
        {
            "id": "asian_movies",
            "title": "أفلام آسيوية",
            "url": (
                f"{BASE_URL}/types/"
                "%d8%a7%d9%81%d9%84%d8%a7%d9%85-"
                "%d8%a7%d8%b3%d9%8a%d9%88%d9%8a%d8%a9/"
            ),
            "type": "movies",
        },
        {
            "id": "airing_drama",
            "title": "دراما تبث حالياً",
            "url": (
                f"{BASE_URL}/"
                "%d8%af%d8%b1%d8%a7%d9%85%d8%a7-"
                "%d8%aa%d8%a8%d8%ab-%d8%ad%d8%a7%d9%84%d9%8a%d8%a7/"
            ),
            "type": "series",
        },
        {
            "id": "completed_drama",
            "title": "دراما مكتملة",
            "url": (
                f"{BASE_URL}/"
                "%d8%af%d8%b1%d8%a7%d9%85%d8%a7-"
                "%d9%85%d9%83%d8%aa%d9%85%d9%84%d8%a9/"
            ),
            "type": "series",
        },
        {
            "id": "top_rated_drama",
            "title": "الدراما الأكثر تقييماً",
            "url": (
                f"{BASE_URL}/"
                "%d8%a7%d9%84%d8%af%d8%b1%d8%a7%d9%85%d8%a7-"
                "%d8%a7%d9%84%d8%a7%d9%83%d8%ab%d8%b1-"
                "%d8%aa%d9%82%d9%8a%d9%8a%d9%85%d8%a7/"
            ),
            "type": "series",
        },
    ]


def _extract_poster(card):
    if not card:
        return ""
    for el in card.find_all(attrs={"data-img": True}):
        img_url = el["data-img"].strip()
        if img_url and not img_url.startswith("data:"):
            return _normalize_url(img_url)

    img = card.find("img")
    if img:
        src = (
            img.get("data-img")
            or img.get("data-src")
            or img.get("src")
            or ""
        )
        is_placeholder = "grey.gif" in src or "load.gif" in src
        if src and not src.startswith("data:") and not is_placeholder:
            return _normalize_url(src)

    for el in card.find_all(attrs={"style": True}):
        st = el["style"]
        m = re.search(r"url\(['\"]?(.*?)['\"]?\)", st)
        if m:
            bg_url = m.group(1).strip()
            is_placeholder = "load.gif" in bg_url or "grey.gif" in bg_url
            if bg_url and not is_placeholder:
                return _normalize_url(bg_url)
    return ""


def _parse_card(card, current_url=""):
    a_tag = card.find("a", href=True)
    if not a_tag:
        return None

    raw_href = a_tag["href"]
    if not raw_href or raw_href.startswith("#"):
        return None
    href = _normalize_url(raw_href)

    title_el = (
        card.find(class_=lambda c: c and "title" in str(c).lower())
        or a_tag
    )
    raw_title = (
        title_el.get_text(" ", strip=True)
        or a_tag.get("title")
        or ""
    )
    clean_t = clean_title(raw_title)
    if not clean_t:
        return None

    poster = _extract_poster(card)

    year = ""
    m_year = re.search(r"\b(19\d{2}|20\d{2})\b", clean_t)
    if m_year:
        year = m_year.group(1)

    is_movie = (
        "افلام" in current_url
        or "فيلم" in clean_t
        or "/movie/" in href
    )
    is_episode = (
        "/episodes/" in href
        or "الحلقة" in clean_t
        or re.search(r"\bح\d+\b", clean_t)
    )

    if is_movie or is_episode:
        item_type = "movie"
    else:
        item_type = "series"

    return {
        "title": clean_t,
        "original_title": clean_t,
        "url": href,
        "poster": poster,
        "backdrop": poster,
        "year": year,
        "duration": "",
        "quality": "HD",
        "rating": "HD",
        "type": item_type,
    }


def get_items_list(page_url):
    write_log(f"Astvd fetching items: {page_url}")
    items = []
    resp = _request_get(page_url)
    if not resp:
        return items

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        _clean_soup(soup)

        articles = soup.find_all("article")
        if not articles:
            articles = soup.select(".block-post, .block-post2")

        seen_urls = set()
        for art in articles:
            parsed = _parse_card(art, current_url=page_url)
            if not parsed or parsed["url"] in seen_urls:
                continue
            seen_urls.add(parsed["url"])
            items.append(parsed)

        # Pagination handling
        next_url = None
        nav = soup.find(class_=lambda c: c and "navigation" in c)
        if nav:
            a_next = nav.find("a", class_=lambda c: c and "next" in c)
            if a_next and a_next.get("href"):
                next_url = _normalize_url(a_next["href"])

            if not next_url:
                cur_span = nav.find(
                    ["span", "a"],
                    class_=lambda c: c and any(
                        k in str(c) for k in ["current", "active"]
                    ),
                )
                if cur_span:
                    next_a = cur_span.find_next_sibling("a")
                    if next_a and next_a.get("href"):
                        next_url = _normalize_url(next_a["href"])

        if not next_url:
            cur_page = 1
            m_p = re.search(r"/page/(\d+)/?", page_url)
            if m_p:
                cur_page = int(m_p.group(1))
            target_next = f"/page/{cur_page + 1}/"
            for a in soup.find_all("a", href=True):
                if target_next in a["href"]:
                    next_url = _normalize_url(a["href"])
                    break

        if next_url and next_url not in seen_urls:
            items.append({
                "title": "الصفحة التالية (Next Page) >>>",
                "original_title": "Next Page",
                "url": next_url,
                "poster": "next.png",
                "backdrop": "next.png",
                "year": "",
                "duration": "",
                "quality": "",
                "rating": "",
                "type": "pagination",
                "direction": "next",
                "icon": "next.png",
            })

    except Exception as e:
        write_log(f"Astvd get_items_list error: {e}")

    write_log(f"Astvd loaded {len(items)} items from {page_url}")
    return items


def get_series_episodes(series_url):
    write_log(f"Astvd fetching series episodes: {series_url}")
    episodes = []
    resp = _request_get(series_url)
    if not resp:
        return episodes

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        _clean_soup(soup)

        seen_urls = set()

        # 1. Check for episode list directly on the page
        ep_container = (
            soup.find("ul", class_=lambda c: c and "list-eps" in c)
            or soup.find(class_="eplist2")
        )

        # 2. If not found, check for season links and fetch season
        if not ep_container:
            seasons_ul = soup.find("ul", class_="list-seasons")
            if seasons_ul:
                first_season_a = seasons_ul.find("a", href=True)
                if first_season_a:
                    s_resp = _request_get(
                        first_season_a["href"], referer=series_url
                    )
                    if s_resp:
                        s_soup = BeautifulSoup(s_resp.text, "html.parser")
                        _clean_soup(s_soup)
                        ep_container = (
                            s_soup.find(
                                "ul", class_=lambda c: c and "list-eps" in c
                            )
                            or s_soup.find(class_="eplist2")
                        )

        if ep_container:
            for a in ep_container.find_all("a", href=True):
                ep_href = _normalize_url(a["href"])
                if not ep_href or ep_href in seen_urls:
                    continue
                seen_urls.add(ep_href)

                raw_title = a.get_text(" ", strip=True)
                clean_t = clean_title(raw_title)
                if not clean_t:
                    clean_t = "الحلقة"

                episodes.append({
                    "title": clean_t,
                    "original_title": clean_t,
                    "url": ep_href,
                    "poster": "",
                    "backdrop": "",
                    "year": "",
                    "duration": "45'",
                    "quality": "HD",
                    "rating": "HD",
                    "type": "movie",
                })

        # Reverse so episodes appear in ascending order (Ep 1, Ep 2, ...)
        if episodes:
            episodes.reverse()

    except Exception as e:
        write_log(f"Astvd get_series_episodes error: {e}")

    write_log(f"Astvd loaded {len(episodes)} episodes from {series_url}")
    return episodes


def _format_host_name(server_name, url):
    try:
        netloc = urllib.parse.urlparse(url).netloc.replace("www.", "")
        if netloc:
            parts = netloc.split(".")
            domain_part = parts[-2] if len(parts) >= 2 else parts[0]
            clean_host = domain_part.capitalize()
            if server_name and server_name.lower() in clean_host.lower():
                return server_name.capitalize()
            return clean_host
    except Exception:
        pass
    return (server_name or "Server").capitalize()


def get_movie_details(url):
    write_log(f"Astvd fetching details: {url}")
    details = {
        "title": "",
        "original_title": "",
        "url": url,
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

    target_url = url
    resp = _request_get(target_url)
    if not resp:
        return details

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        _clean_soup(soup)

        # Title
        h1 = soup.find("h1")
        raw_title = h1.get_text(strip=True) if h1 else ""
        if not raw_title and soup.title:
            raw_title = soup.title.get_text(strip=True).split("-")[0].strip()
        details["title"] = clean_title(raw_title)
        details["original_title"] = details["title"]

        # Poster
        og_img = soup.find("meta", property="og:image")
        if og_img and og_img.get("content"):
            details["poster"] = _normalize_url(og_img["content"])
            details["backdrop"] = details["poster"]
        else:
            img = soup.select_one(".poster img, .imgLoaded, img")
            if img:
                details["poster"] = _normalize_url(
                    img.get("data-img") or img.get("src") or ""
                )
                details["backdrop"] = details["poster"]

        # Description / Plot
        og_desc = soup.find("meta", property="og:description") or soup.find(
            "meta", attrs={"name": "description"}
        )
        if og_desc and og_desc.get("content"):
            details["plot"] = clean_title(og_desc["content"])
        else:
            desc_el = (
                soup.find(class_="description")
                or soup.find(id="description")
            )
            if desc_el:
                details["plot"] = clean_title(
                    desc_el.get_text(" ", strip=True)
                )

        # Year
        m_year = re.search(r"\b(19\d{2}|20\d{2})\b", details["title"])
        if m_year:
            details["year"] = m_year.group(1)

        # Extract epwatch ID from episode form
        epwatch = None
        m_epwatch = re.search(
            r'name=["\']epwatch["\']\s+value=["\'](\d+)["\']', resp.text
        ) or re.search(
            r'value=["\'](\d+)["\']\s+name=["\']epwatch["\']', resp.text
        )
        if m_epwatch:
            epwatch = m_epwatch.group(1)

        # If this is a movie or drama landing page that points to an episode
        if not epwatch:
            ep_link = soup.select_one(
                "ul.list-eps a[href], ul.eplist2 a[href]"
            )
            if ep_link:
                ep_url = _normalize_url(ep_link["href"])
                ep_resp = _request_get(ep_url, referer=target_url)
                if ep_resp:
                    m_ep = re.search(
                        r'name=["\']epwatch["\']\s+value=["\'](\d+)["\']',
                        ep_resp.text,
                    ) or re.search(
                        r'value=["\'](\d+)["\']\s+name=["\']epwatch["\']',
                        ep_resp.text,
                    )
                    if m_ep:
                        epwatch = m_ep.group(1)

        options = []
        seen_server_names = set()

        # Query AsiaWiki API for video servers
        if epwatch:
            api_req_url = f"{API_URL}?action=fetch_episode&id={epwatch}"
            api_headers = {
                "User-Agent": get_current_user_agent(),
                "Referer": "https://asiawiki.me/",
            }
            try:
                api_resp = session.get(
                    api_req_url, headers=api_headers, timeout=10
                )
                if api_resp.status_code == 200 and api_resp.text:
                    api_data = api_resp.json()

                    # 1. Video servers
                    servers_dict = api_data.get("servers", {})
                    if isinstance(servers_dict, dict):
                        for s_name, s_markup in servers_dict.items():
                            m_src = re.search(
                                r'src=["\']([^"\']+)["\']', s_markup
                            )
                            if not m_src:
                                continue
                            embed_url = m_src.group(1).strip()
                            if embed_url.startswith("//"):
                                embed_url = "https:" + embed_url
                            if not embed_url.startswith("http"):
                                continue

                            host = _format_host_name(s_name, embed_url)
                            opt_key = f"watch_{s_name}_{host}"
                            if opt_key in seen_server_names:
                                continue
                            seen_server_names.add(opt_key)

                            options.append({
                                "title": f"[مشاهدة] {s_name} ({host})",
                                "action": "watch",
                                "watch_url": embed_url,
                                "server": s_name,
                                "host": host,
                                "quality": "HD",
                                "size": "LIVE",
                            })

                    # 2. Download links
                    downloads_dict = api_data.get("downloads", {})
                    if isinstance(downloads_dict, dict):
                        for d_name, d_url in downloads_dict.items():
                            dl_url = str(d_url).strip()
                            if not dl_url.startswith("http"):
                                continue

                            host = _format_host_name(d_name, dl_url)
                            opt_key = f"dl_{d_name}_{host}"
                            if opt_key in seen_server_names:
                                continue
                            seen_server_names.add(opt_key)

                            options.append({
                                "title": f"[تحميل] {d_name} ({host})",
                                "action": "download",
                                "download_url": dl_url,
                                "server": d_name,
                                "host": host,
                                "quality": "HD",
                                "size": "",
                            })

            except Exception as e_api:
                write_log(
                    f"Astvd API fetch error for epwatch={epwatch}: {e_api}"
                )

        details["options"] = options

    except Exception as e:
        write_log(f"Astvd get_movie_details error: {e}")

    write_log(
        f"Astvd loaded details for '{details['title']}' with "
        f"{len(details['options'])} options"
    )
    return details


def get_video_stream_url(watch_url):
    write_log(f"Astvd resolving stream: {watch_url}")
    if not watch_url:
        return None

    if any(ext in watch_url.lower() for ext in [".m3u8", ".mp4", ".mkv"]):
        return watch_url

    try:
        resolved = LiteUrlParser().resolve(watch_url)
        if resolved:
            if isinstance(resolved, dict):
                return resolved.get("stream_url") or resolved.get("url")
            return resolved
    except Exception as e:
        write_log(f"Astvd LiteUrlParser resolution failed ({e}): {watch_url}")

    return watch_url


def get_direct_file_url(download_url):
    write_log(f"Astvd resolving direct file: {download_url}")
    if not download_url:
        return None

    try:
        resolved = LiteUrlParser().resolve(download_url)
        if resolved:
            if isinstance(resolved, dict):
                return resolved.get("stream_url") or resolved.get("url")
            return resolved
    except Exception as e:
        write_log(
            f"Astvd LiteUrlParser file failed ({e}): {download_url}"
        )

    return download_url


def search(query):
    write_log(f"Astvd searching for: {query}")
    if not query:
        return []
    search_url = f"{BASE_URL}/?s={urllib.parse.quote(query)}"
    return get_items_list(search_url)

