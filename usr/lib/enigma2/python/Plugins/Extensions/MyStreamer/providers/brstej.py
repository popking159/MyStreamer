import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://brstej0.hair"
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
        r"[\s\-–—|_]*(?:موقع\s+)?(?:برستيج|brstej).*$",
        "",
        t,
        flags=re.IGNORECASE,
    ).strip()
    t = re.sub(r"^(?:مشاهدة\s+وتحميل\s+|مشاهدة\s+|تحميل\s+)", "", t).strip()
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
        write_log(f"Brstej request status {resp.status_code} for {norm_url}")
    except Exception as e:
        write_log(
            f"Brstej request direct failed ({e}), trying proxy: {norm_url}"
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
            write_log(f"Brstej proxy failed ({ep})")
    return None


def get_categories():
    return [
        # Movies
        {
            "id": "arabic_movies",
            "title": "أفلام عربية",
            "url": f"{BASE_URL}/cat03.php?cat=aflam02-2024",
            "type": "movies",
        },
        {
            "id": "foreign_movies",
            "title": "أفلام أجنبية",
            "url": f"{BASE_URL}/cat03.php?cat=aflamajnby3-2024",
            "type": "movies",
        },
        {
            "id": "turkish_movies",
            "title": "أفلام تركية",
            "url": f"{BASE_URL}/cat03.php?cat=turkish3-movies2024",
            "type": "movies",
        },
        {
            "id": "indian_movies",
            "title": "أفلام هندية",
            "url": f"{BASE_URL}/cat03.php?cat=hindi1-moviess",
            "type": "movies",
        },
        {
            "id": "anime_movies",
            "title": "أفلام أنمي",
            "url": f"{BASE_URL}/cat03.php?cat=anime1",
            "type": "movies",
        },
        # Series
        {
            "id": "prestige_series",
            "title": "مسلسلات برستيج",
            "url": f"{BASE_URL}/cat03.php?cat=prss7-2025",
            "type": "series",
        },
        {
            "id": "ramadan_series_2026",
            "title": "مسلسلات رمضان 2026",
            "url": f"{BASE_URL}/cat03.php?cat=ramdan2026",
            "type": "series",
        },
        {
            "id": "ramadan_series_2025",
            "title": "مسلسلات رمضان 2025",
            "url": f"{BASE_URL}/cat03.php?cat=ramadan2-2025",
            "type": "series",
        },
        {
            "id": "arabic_series",
            "title": "مسلسلات عربية",
            "url": f"{BASE_URL}/cat03.php?cat=arab8-2025",
            "type": "series",
        },
        {
            "id": "egyptian_series",
            "title": "مسلسلات مصرية",
            "url": f"{BASE_URL}/cat03.php?cat=eg8-2025",
            "type": "series",
        },
        {
            "id": "syrian_series",
            "title": "مسلسلات شامية",
            "url": f"{BASE_URL}/cat03.php?cat=syy5-2025",
            "type": "series",
        },
        {
            "id": "gulf_series",
            "title": "مسلسلات خليجية",
            "url": f"{BASE_URL}/cat03.php?cat=5a7-2024",
            "type": "series",
        },
        {
            "id": "turkish_series",
            "title": "مسلسلات تركية",
            "url": f"{BASE_URL}/cat03.php?cat=ty9-2025",
            "type": "series",
        },
        {
            "id": "indian_series",
            "title": "مسلسلات هندية",
            "url": f"{BASE_URL}/cat03.php?cat=2ind2-2025",
            "type": "series",
        },
        {
            "id": "asian_series",
            "title": "مسلسلات آسيوية",
            "url": f"{BASE_URL}/cat03.php?cat=asia",
            "type": "series",
        },
        {
            "id": "foreign_series",
            "title": "مسلسلات أجنبية",
            "url": f"{BASE_URL}/cat03.php?cat=english1-2025",
            "type": "series",
        },
        {
            "id": "anime_series",
            "title": "مسلسلات أنمي",
            "url": f"{BASE_URL}/cat03.php?cat=anmei",
            "type": "series",
        },
        {
            "id": "tv_programs",
            "title": "برامج تلفزيونية",
            "url": f"{BASE_URL}/cat03.php?cat=tv4-2024",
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
    source = card.find("source")
    if source and source.get("srcset"):
        srcset = source["srcset"].split(",")
        if srcset:
            last_item = srcset[-1].strip().split()[0]
            if last_item:
                return _normalize_url(last_item)
    return ""


def _parse_card(card, current_url=""):
    a_tag = None
    h3 = card.find(["h3", "h4", "h2"])
    if h3:
        a_tag = h3.find("a", href=True)
    if not a_tag:
        for a in card.find_all("a", href=True):
            href = a.get("href", "")
            if "video.php" in href or "series1.php" in href:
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

    has_ep = bool(re.search(r"الحلقة\s*\d+", clean_t))
    is_movie_section = (
        "aflam" in current_url
        or "movies" in current_url
        or "فيلم" in clean_t
    )
    is_series_container = (
        (
            "مسلسل" in clean_t
            or "جميع الحلقات" in clean_t
            or "series1.php" in href
        )
        and not has_ep
        and not is_movie_section
    )

    item_type = "series" if is_series_container else "movie"

    duration = ""
    dur_el = (
        card.find(class_="pm-label-duration")
        or card.find(class_="pmc-duration")
        or card.find(class_="prs-duration")
    )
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
    write_log(f"Brstej fetching items: {page_url}")
    items = []
    resp = _request_get(page_url)
    if not resp:
        return items

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        _clean_soup(soup)

        cards = soup.select(
            ".pcg-card, article.pmc-card, article.prs-card, "
            ".thumbnail, ul.pm-ul-browse-videos > li"
        )

        seen_urls = set()
        for c in cards:
            parsed = _parse_card(c, current_url=page_url)
            if not parsed or parsed["url"] in seen_urls:
                continue
            seen_urls.add(parsed["url"])
            items.append(parsed)

        # Pagination handling
        next_url = None
        pag = soup.find("ul", class_=lambda c: c and "pagination" in c)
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
                        or a.get("aria-label") == "الصفحة التالية"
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
        write_log(f"Brstej get_items_list error: {e}")

    write_log(f"Brstej loaded {len(items)} items from {page_url}")
    return items


def get_series_episodes(series_url):
    write_log(f"Brstej fetching series episodes: {series_url}")
    episodes = []
    resp = _request_get(series_url)
    if not resp:
        return episodes

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        _clean_soup(soup)

        seen_urls = set()

        # 1. Look for episode links in pwr-episode-grid
        grid = soup.find(class_="pwr-episode-grid") or soup.find(
            class_="pwr-seasons"
        )
        if grid:
            for a in grid.find_all("a", href=True):
                ep_href = _normalize_url(a["href"])
                if (
                    not ep_href
                    or ep_href in seen_urls
                    or "video.php?vid=" not in ep_href
                ):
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

        # 2. Look for episodes in series table/panel
        if not episodes:
            for a in soup.find_all(
                "a", href=lambda h: h and "video.php?vid=" in h
            ):
                ep_href = _normalize_url(a["href"])
                if not ep_href or ep_href in seen_urls:
                    continue
                seen_urls.add(ep_href)

                raw_title = a.get("title") or a.get_text(" ", strip=True)
                clean_t = clean_title(raw_title)
                if not clean_t or clean_t == "▶":
                    continue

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
        write_log(f"Brstej get_series_episodes error: {e}")

    write_log(f"Brstej loaded {len(episodes)} episodes from {series_url}")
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
    write_log(f"Brstej fetching details: {url}")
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
            img = soup.select_one(".pwu-poster-image, .pm-video-thumb img")
            if img:
                details["poster"] = _normalize_url(
                    img.get("src") or img.get("data-src") or ""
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
                soup.find(id="pwr-description-copy")
                or soup.find(class_="pwr-description")
                or soup.find(class_="pm-video-description")
            )
            if desc_el:
                details["plot"] = clean_title(
                    desc_el.get_text(" ", strip=True)
                )

        # Year
        m_year = re.search(r"\b(19\d{2}|20\d{2})\b", details["title"])
        if m_year:
            details["year"] = m_year.group(1)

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

                buttons = p_soup.find_all(
                    "button", class_=lambda c: c and "watchButton" in c
                )
                for b in buttons:
                    embed_url = b.get("data-embed-url", "")
                    if not embed_url or not embed_url.startswith("http"):
                        continue

                    srv_text = b.get_text(" ", strip=True) or "سيرفر"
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

                # Fallback to iframes if no watchButton found
                if not options:
                    for ifr in p_soup.find_all("iframe"):
                        src = ifr.get("src") or ifr.get("data-src") or ""
                        if src.startswith("http"):
                            host = _format_host_name("سيرفر", src)
                            opt_key = f"watch_iframe_{host}"
                            if opt_key not in seen_server_names:
                                seen_server_names.add(opt_key)
                                options.append({
                                    "title": f"[مشاهدة] سيرفر ({host})",
                                    "action": "watch",
                                    "watch_url": src,
                                    "server": "سيرفر",
                                    "host": host,
                                    "quality": "HD",
                                    "size": "LIVE",
                                })

        details["options"] = options

    except Exception as e:
        write_log(f"Brstej get_movie_details error: {e}")

    write_log(
        f"Brstej loaded details for '{details['title']}' with "
        f"{len(details['options'])} options"
    )
    return details


def get_video_stream_url(watch_url):
    write_log(f"Brstej resolving stream: {watch_url}")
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
        write_log(f"Brstej LiteUrlParser resolution failed ({e}): {watch_url}")

    return watch_url


def get_direct_file_url(download_url):
    write_log(f"Brstej resolving direct file: {download_url}")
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
            f"Brstej LiteUrlParser file failed ({e}): {download_url}"
        )

    return download_url


def search(query):
    write_log(f"Brstej searching for: {query}")
    if not query:
        return []
    search_url = f"{BASE_URL}/search.php?keywords={urllib.parse.quote(query)}"
    return get_items_list(search_url)
