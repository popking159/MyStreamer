import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://cimawbs.best"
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
        r"[\s\-–—|_]*(?:موقع\s+)?(?:سيما\s*وبس|دراما\s*كافيه).*$",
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
        write_log(f"CimaWbs request status {resp.status_code} for {norm_url}")
    except Exception as e:
        write_log(
            f"CimaWbs request direct failed ({e}), trying proxy: {norm_url}"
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
            write_log(f"CimaWbs proxy failed ({ep})")
    return None


def get_categories():
    return [
        # Movies
        {
            "id": "latest_movies",
            "title": "أحدث الأفلام",
            "url": f"{BASE_URL}/movies.php",
            "type": "movies",
        },
        {
            "id": "arabic_movies",
            "title": "أفلام عربي",
            "url": f"{BASE_URL}/category.php?cat=aflam-arbe",
            "type": "movies",
        },
        {
            "id": "foreign_movies",
            "title": "أفلام أجنبي",
            "url": f"{BASE_URL}/category.php?cat=aflam-ajnbe",
            "type": "movies",
        },
        {
            "id": "turkish_movies",
            "title": "أفلام تركي",
            "url": f"{BASE_URL}/category.php?cat=aflam-trke",
            "type": "movies",
        },
        {
            "id": "indian_movies",
            "title": "أفلام هندي",
            "url": f"{BASE_URL}/category.php?cat=aflam-hnde",
            "type": "movies",
        },
        {
            "id": "asian_movies",
            "title": "أفلام آسيوية",
            "url": f"{BASE_URL}/category.php?cat=aflam-aseweh",
            "type": "movies",
        },
        {
            "id": "cartoon_movies",
            "title": "أفلام كرتون",
            "url": f"{BASE_URL}/category.php?cat=aflam-krtwn",
            "type": "movies",
        },
        {
            "id": "dubbed_movies",
            "title": "أفلام مدبلجة",
            "url": f"{BASE_URL}/category.php?cat=aflam-mdbljh",
            "type": "movies",
        },
        {
            "id": "plays",
            "title": "مسرحيات",
            "url": f"{BASE_URL}/category.php?cat=msrheat",
            "type": "movies",
        },
        # Series
        {
            "id": "latest_series",
            "title": "أحدث المسلسلات",
            "url": f"{BASE_URL}/all-series.php",
            "type": "series",
        },
        {
            "id": "ramadan_series",
            "title": "مسلسلات رمضان",
            "url": f"{BASE_URL}/category.php?cat=mslslat-rmdtan",
            "type": "series",
        },
        {
            "id": "arabic_series",
            "title": "مسلسلات عربية",
            "url": f"{BASE_URL}/category.php?cat=mslslat-arbeh",
            "type": "series",
        },
        {
            "id": "foreign_series",
            "title": "مسلسلات أجنبية",
            "url": f"{BASE_URL}/category.php?cat=mslslat-ajnbeh",
            "type": "series",
        },
        {
            "id": "turkish_series",
            "title": "مسلسلات تركية",
            "url": f"{BASE_URL}/category.php?cat=mslslat-trkeh",
            "type": "series",
        },
        {
            "id": "asian_series",
            "title": "مسلسلات آسيوية",
            "url": f"{BASE_URL}/category.php?cat=mslslat-aseweh",
            "type": "series",
        },
        {
            "id": "anime_series",
            "title": "مسلسلات أنمي وكرتون",
            "url": f"{BASE_URL}/category.php?cat=mslslat-anme",
            "type": "series",
        },
        {
            "id": "dubbed_series",
            "title": "مسلسلات مدبلجة",
            "url": f"{BASE_URL}/category.php?cat=mslslat-mdbljh",
            "type": "series",
        },
        {
            "id": "tv_programs",
            "title": "برامج تلفزيونية",
            "url": f"{BASE_URL}/category.php?cat=bramj-tlfzewneh",
            "type": "series",
        },
    ]


def _extract_poster(card):
    if not card:
        return ""
    img = card.find("img")
    if img:
        src = (
            img.get("data-echo")
            or img.get("data-src")
            or img.get("src")
            or ""
        )
        if src and not src.startswith("data:"):
            return _normalize_url(src)
    return ""


def _parse_card(card, current_url=""):
    a_tag = None
    h3 = card.find("h3")
    if h3:
        a_tag = h3.find("a", href=True)
    if not a_tag:
        for a in card.find_all("a", href=True):
            href = a.get("href", "")
            if "watch.php" in href:
                a_tag = a
                break

    if not a_tag:
        return None

    raw_href = a_tag["href"]
    if not raw_href or raw_href.startswith("#"):
        return None
    href = _normalize_url(raw_href)

    raw_title = a_tag.get("title") or a_tag.get_text(" ", strip=True)
    clean_t = clean_title(raw_title)
    if not clean_t:
        return None

    poster = _extract_poster(card)

    year = ""
    m_year = re.search(r"\b(19\d{2}|20\d{2})\b", clean_t)
    if m_year:
        year = m_year.group(1)

    ep_badge = ""
    ep_el = card.find(class_="ep")
    if ep_el:
        ep_badge = ep_el.get_text(" ", strip=True)

    has_ep = bool(re.search(r"الحلقة\s*\d+", clean_t) or ep_badge)
    is_series_container = (
        (
            "مسلسل" in clean_t
            or "جميع الحلقات" in clean_t
            or "all-series" in current_url
        )
        and not has_ep
        and "movies.php" not in current_url
    )

    item_type = "series" if is_series_container else "movie"

    duration = ""
    dur_el = card.find(class_="pm-label-duration")
    if dur_el:
        duration = dur_el.get_text(" ", strip=True)

    return {
        "title": clean_t,
        "original_title": clean_t,
        "url": href,
        "poster": poster,
        "backdrop": poster,
        "year": year,
        "duration": duration,
        "quality": "HD",
        "rating": "HD",
        "type": item_type,
    }


def get_items_list(page_url):
    write_log(f"CimaWbs fetching items: {page_url}")
    items = []
    resp = _request_get(page_url)
    if not resp:
        return items

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        _clean_soup(soup)

        cards = soup.select("ul.pm-ul-browse-videos > li")
        if not cards:
            cards = soup.select("div.thumbnail")

        seen_urls = set()
        for c in cards:
            parsed = _parse_card(c, current_url=page_url)
            if not parsed or parsed["url"] in seen_urls:
                continue
            seen_urls.add(parsed["url"])
            items.append(parsed)

        # Pagination handling
        next_url = None
        pag = soup.find("ul", class_="pagination")
        if pag:
            active_li = pag.find("li", class_="active")
            if active_li:
                next_sibling = active_li.find_next_sibling("li")
                if next_sibling:
                    a_next = next_sibling.find("a", href=True)
                    if a_next and a_next["href"] != "#":
                        next_url = _normalize_url(a_next["href"])

            if not next_url:
                for a in pag.find_all("a", href=True):
                    txt = a.get_text(strip=True)
                    href = a["href"]
                    matches_next = (
                        txt in ["»", "›", "التالي", "Next", ">"]
                        or "التالي" in txt
                    )
                    if href != "#" and matches_next:
                        next_url = _normalize_url(href)
                        break

        if not next_url:
            cur_page = 1
            m_p = re.search(r"[?&]page=(\d+)", page_url)
            if m_p:
                cur_page = int(m_p.group(1))
            target_next = f"page={cur_page + 1}"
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
        write_log(f"CimaWbs get_items_list error: {e}")

    write_log(f"CimaWbs loaded {len(items)} items from {page_url}")
    return items


def get_series_episodes(series_url):
    write_log(f"CimaWbs fetching series episodes: {series_url}")
    episodes = []
    resp = _request_get(series_url)
    if not resp:
        return episodes

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        _clean_soup(soup)

        ep_container = (
            soup.find(class_="SeasonsEpisodesMain")
            or soup.find(id="episodes")
        )
        if ep_container:
            seen_urls = set()
            for a in ep_container.find_all("a", href=True):
                ep_href = _normalize_url(a["href"])
                if not ep_href or ep_href in seen_urls:
                    continue
                seen_urls.add(ep_href)

                raw_title = a.get("title") or a.get_text(" ", strip=True)
                clean_t = clean_title(raw_title)
                if not clean_t or clean_t.isdigit():
                    clean_t = f"الحلقة {a.get_text(' ', strip=True)}"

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

    except Exception as e:
        write_log(f"CimaWbs get_series_episodes error: {e}")

    write_log(f"CimaWbs loaded {len(episodes)} episodes from {series_url}")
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
    write_log(f"CimaWbs fetching details: {url}")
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

    resp = _request_get(url)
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
            img = soup.select_one(".pm-video-thumb img, .thumbnail img")
            if img:
                details["poster"] = _normalize_url(
                    img.get("src") or img.get("data-src") or ""
                )
                details["backdrop"] = details["poster"]

        # Description / Plot
        desc_el = (
            soup.find(class_="pm-video-description")
            or soup.find(class_="pm-series-description")
        )
        if desc_el:
            raw_desc = desc_el.get_text(" ", strip=True)
            m_story = re.search(
                r"قصة\s*(?:فيلم|مسلسل).*?يحكي\s*(.*?)"
                r"(?:ابطال|الاقسام|الكلمات المفتاحية|$)",
                raw_desc,
            )
            if m_story:
                details["plot"] = clean_title(m_story.group(0))
            else:
                details["plot"] = clean_title(raw_desc)

        # Genre
        genre_el = soup.find(class_="video-genres-data")
        if genre_el:
            details["genre"] = genre_el.get_text(" ", strip=True)

        # Year
        desc_text = desc_el.get_text(" ", strip=True) if desc_el else ""
        m_year = re.search(
            r"سنة الإنتاج\s*:\s*(\d{4})", desc_text
        ) or re.search(
            r"\b(19\d{2}|20\d{2})\b", details["title"]
        )
        if m_year:
            details["year"] = m_year.group(1)

        # Rating
        m_rate = re.search(r"التقييم\s*([\d\.]+)\s*من\s*10", desc_text)
        if m_rate:
            details["rating"] = m_rate.group(1)

        # Extract vid
        m_vid = re.search(r"[?&]vid=([a-zA-Z0-9]+)", url)
        vid = m_vid.group(1) if m_vid else None

        options = []
        seen_server_names = set()

        # 1. Fetch Streaming Servers from play.php
        if vid:
            play_url = f"{BASE_URL}/play.php?vid={vid}"
            p_resp = _request_get(play_url, referer=url)
            if p_resp:
                p_soup = BeautifulSoup(p_resp.text, "html.parser")
                _clean_soup(p_soup)

                server_items = p_soup.find_all(
                    "li", attrs={"data-embed": True}
                )
                for s_li in server_items:
                    raw_embed = s_li.get("data-embed", "")
                    if not raw_embed:
                        continue

                    m_src = re.search(r"src=['\"]([^'\"]+)['\"]", raw_embed)
                    embed_url = m_src.group(1) if m_src else raw_embed.strip()
                    if not embed_url.startswith("http"):
                        continue

                    srv_text = s_li.get_text(" ", strip=True) or "سيرفر"
                    host = _format_host_name(srv_text, embed_url)

                    opt_key = f"watch_{srv_text}_{host}"
                    if opt_key in seen_server_names:
                        continue
                    seen_server_names.add(opt_key)

                    options.append({
                        "title": f"[مشاهدة] {srv_text} ({host})",
                        "action": "watch",
                        "watch_url": embed_url,
                        "server": srv_text,
                        "host": host,
                        "quality": "HD",
                        "size": "LIVE",
                    })

        # 2. Fetch Downloads from downloads.php
        if vid:
            down_url = f"{BASE_URL}/downloads.php?vid={vid}"
            d_resp = _request_get(down_url, referer=url)
            if d_resp:
                d_soup = BeautifulSoup(d_resp.text, "html.parser")
                _clean_soup(d_soup)

                down_links = d_soup.select("ul.downList li a[href]")
                for d_a in down_links:
                    dl_href = _normalize_url(d_a["href"])
                    if not dl_href or dl_href.startswith("#"):
                        continue

                    spans = [
                        s.get_text(strip=True)
                        for s in d_a.find_all("span")
                        if s.get_text(strip=True)
                        and "اضغط هنا" not in s.get_text(strip=True)
                    ]
                    if spans:
                        dl_name = spans[0]
                    else:
                        raw_a_text = d_a.get_text(" ", strip=True)
                        dl_name = raw_a_text.replace(
                            "اضغط هنا للتحميل", ""
                        ).strip() or "تحميل"
                    host = _format_host_name(dl_name, dl_href)

                    opt_key = f"dl_{dl_name}_{host}"
                    if opt_key in seen_server_names:
                        continue
                    seen_server_names.add(opt_key)

                    options.append({
                        "title": f"[تحميل] {dl_name} ({host})",
                        "action": "download",
                        "download_url": dl_href,
                        "server": dl_name,
                        "host": host,
                        "quality": "HD",
                        "size": "",
                    })

        details["options"] = options

    except Exception as e:
        write_log(f"CimaWbs get_movie_details error: {e}")

    write_log(
        f"CimaWbs loaded details for '{details['title']}' with "
        f"{len(details['options'])} options"
    )
    return details


def get_video_stream_url(watch_url):
    write_log(f"CimaWbs resolving stream: {watch_url}")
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
        write_log(
            f"CimaWbs LiteUrlParser resolution failed ({e}): {watch_url}"
        )

    return watch_url


def get_direct_file_url(download_url):
    write_log(f"CimaWbs resolving direct file: {download_url}")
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
            f"CimaWbs LiteUrlParser file failed ({e}): {download_url}"
        )

    return download_url


def search(query):
    write_log(f"CimaWbs searching for: {query}")
    if not query:
        return []
    search_url = f"{BASE_URL}/search.php?keywords={urllib.parse.quote(query)}"
    return get_items_list(search_url)
