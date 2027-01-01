import json
import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://shahid4u2.net"
WORKER_PROXY = "https://a.ahmed3311154.workers.dev/?url="

session = requests.Session()
adapter = requests.adapters.HTTPAdapter(pool_connections=10, pool_maxsize=10, max_retries=3)
session.mount("http://", adapter)
session.mount("https://", adapter)


def _get_origin(url):
    if url and url.startswith(("http://", "https://")):
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme and parsed.netloc and "workers.dev" not in parsed.netloc:
            return f"{parsed.scheme}://{parsed.netloc}"
    return BASE_URL


def get_headers(referer=None):
    ref = referer or f"{BASE_URL}/"
    if ref:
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
    elif not u.startswith("http://") and not u.startswith("https://"):
        u = urllib.parse.urljoin(f"{target_base.rstrip('/')}/", u)
    try:
        return urllib.parse.quote(urllib.parse.unquote(u), safe=":/?&=#%")
    except Exception:
        return u


def _to_proxy_url(url):
    return f"{WORKER_PROXY}{urllib.parse.quote(url, safe=':/?&=#')}"


def _request_get(url, referer=None, timeout=10):
    global BASE_URL
    norm_url = _normalize_url(url)
    try:
        resp = session.get(norm_url, headers=get_headers(referer=referer), timeout=timeout)
        if resp.status_code == 200:
            if resp.url and resp.url.startswith(("http://", "https://")):
                live_origin = _get_origin(resp.url)
                if live_origin and "shah" in live_origin.lower() and live_origin != BASE_URL:
                    BASE_URL = live_origin
            return resp
        if resp.status_code in [403, 503]:
            # Fallback to worker proxy when Cloudflare WAF challenges direct requests
            proxy_url = _to_proxy_url(norm_url)
            resp2 = session.get(proxy_url, headers=get_headers(referer=referer), timeout=timeout)
            if resp2.status_code == 200:
                return resp2
        write_log(f"Shaahid4U _request_get status {resp.status_code} for {norm_url}")
    except Exception as e:
        write_log(f"Shaahid4U _request_get error on {norm_url}: {e}, trying proxy...")
        try:
            proxy_url = _to_proxy_url(norm_url)
            resp2 = session.get(proxy_url, headers=get_headers(referer=referer), timeout=timeout)
            if resp2.status_code == 200:
                return resp2
        except Exception as e2:
            write_log(f"Shaahid4U _request_get proxy error: {e2}")
    return None


def clean_title(title):
    if not title:
        return ""
    t = str(title).strip()
    t = re.sub(r"[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def get_categories():
    write_log("Shaahid4U fetching categories")
    categories = [
        {
            "title": "أحدث الإضافات (Latest Releases)",
            "url": f"{BASE_URL}/",
            "icon": "cat_latest.png",
        },
        {
            "title": "افلام اجنبي (Foreign Movies)",
            "url": f"{BASE_URL}/category/افلام-اجنبي",
            "icon": "cat_movie.png",
        },
        {
            "title": "افلام عربي (Arabic Movies)",
            "url": f"{BASE_URL}/category/افلام-عربي",
            "icon": "cat_movie.png",
        },
        {
            "title": "افلام هندي (Indian Movies)",
            "url": f"{BASE_URL}/category/افلام-هندي",
            "icon": "cat_movie.png",
        },
        {
            "title": "افلام تركية (Turkish Movies)",
            "url": f"{BASE_URL}/category/افلام-تركية",
            "icon": "cat_movie.png",
        },
        {
            "title": "افلام اسيوية (Asian Movies)",
            "url": f"{BASE_URL}/category/افلام-اسيوية",
            "icon": "cat_movie.png",
        },
        {
            "title": "افلام انمي (Anime Movies)",
            "url": f"{BASE_URL}/category/افلام-انمي",
            "icon": "cat_anime.png",
        },
        {
            "title": "مسلسلات اجنبي (Foreign Series)",
            "url": f"{BASE_URL}/category/مسلسلات-اجنبي",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "مسلسلات عربي (Arabic Series)",
            "url": f"{BASE_URL}/category/مسلسلات-عربي",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "مسلسلات تركية (Turkish Series)",
            "url": f"{BASE_URL}/category/مسلسلات-تركية",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "مسلسلات اسيوية (Asian Series)",
            "url": f"{BASE_URL}/category/مسلسلات-اسيوية",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "مسلسلات مدبلجة (Dubbed Series)",
            "url": f"{BASE_URL}/category/مسلسلات-مدبلجة",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "مسلسلات هندية (Indian Series)",
            "url": f"{BASE_URL}/category/مسلسلات-هندية",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "مسلسلات انمي (Anime Series)",
            "url": f"{BASE_URL}/category/مسلسلات-انمي",
            "icon": "cat_anime.png",
        },
        {
            "title": "برامج تلفزيونية (TV Shows)",
            "url": f"{BASE_URL}/category/برامج-تلفزيونية",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "عروض مصارعة (Wrestling Shows)",
            "url": f"{BASE_URL}/category/عروض-مصارعة",
            "icon": "cat_mix.png",
        },
        {
            "title": "مسلسلات رمضان 2026 (Ramadan 2026)",
            "url": f"{BASE_URL}/category/مسلسلات-رمضان-2026",
            "icon": "cat_tvshow.png",
        },
    ]
    return categories


def _clean_soup(soup):
    """Decompose anti-scraper honeypot templates."""
    for t in soup.find_all("template"):
        t.decompose()
    return soup


def _extract_poster_from_element(el, base=None):
    if not el:
        return ""
    # 1. Check <img> tags inside or on element
    imgs = el.find_all("img") if hasattr(el, "find_all") else []
    if getattr(el, "name", None) == "img":
        imgs = [el] + imgs
    for img in imgs:
        for attr in ("data-src", "data-lazy-src", "data-original", "src"):
            val = (img.get(attr) or "").strip()
            if val and not val.startswith("data:") and "avatar.png" not in val:
                return _normalize_url(val, base)
        srcset = (img.get("srcset") or "").strip()
        if srcset:
            first_src = srcset.split(",")[0].strip().split(" ")[0]
            if first_src and not first_src.startswith("data:"):
                return _normalize_url(first_src, base)

    # 2. Check inline style url(...) on element or children (e.g. .poster --background-image-url: url(...))
    candidates = [el] + (el.find_all(style=True) if hasattr(el, "find_all") else [])
    for tag in candidates:
        style = (tag.get("style") or "") if hasattr(tag, "get") else ""
        if "url(" in style:
            m_bg = re.search(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)", style, re.I)
            if m_bg:
                val = m_bg.group(1).strip()
                if val and not val.startswith("data:") and "avatar.png" not in val:
                    return _normalize_url(val, base)
    return ""


def _parse_card(card, base=None):
    # Card is an <a> tag with class 'show-card' or contains one
    a_tag = card if card.name == "a" else card.find("a", href=True)
    if not a_tag:
        return None

    target_base = base or BASE_URL
    href = _normalize_url(a_tag.get("href") or "", target_base)
    if not href or href.rstrip("/") == target_base.rstrip("/"):
        return None

    # Title
    title_p = card.find(class_="title")
    img = card.find("img")
    title = ""
    if title_p:
        title = title_p.get_text(strip=True)
    elif img and img.get("alt"):
        title = img.get("alt").strip()
    elif a_tag.get("title"):
        title = a_tag.get("title").strip()

    title = clean_title(title)
    if not title:
        return None

    # Poster
    poster = _extract_poster_from_element(card, target_base)

    # Rating
    rate_el = card.find(class_="rate")
    rating = rate_el.get_text(strip=True) if rate_el else ""

    # Category / Quality
    categ_el = card.find(class_="categ")
    categ = categ_el.get_text(strip=True) if categ_el else ""

    # Extract Year from title
    year = ""
    m_year = re.search(r"\b(19\d\d|20\d\d)\b", title)
    if m_year:
        year = m_year.group(1)

    # Media type: movies vs series
    is_movie = "/film/" in href
    item_type = "movie" if is_movie else "series"

    return {
        "title": title,
        "original_title": title,
        "url": href,
        "poster": poster,
        "backdrop": poster,
        "year": year,
        "duration": categ or "120'",
        "quality": "HD",
        "rating": rating or "HD",
        "type": item_type,
    }


def get_items_list(url):
    write_log(f"Shaahid4U fetching items: {url}")
    items = []
    resp = _request_get(url)
    if not resp:
        return items

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        _clean_soup(soup)
        page_origin = _get_origin(resp.url or url)

        cards = soup.find_all(class_="show-card")
        seen_urls = set()

        for c in cards:
            parsed = _parse_card(c, page_origin)
            if not parsed or parsed["url"] in seen_urls:
                continue
            seen_urls.add(parsed["url"])
            items.append(parsed)

        # Pagination
        pag = soup.find(class_=lambda c: c and any(k in str(c).lower() for k in ["pagination", "pager", "page-item"]))
        next_url = None

        if pag:
            for a in pag.find_all("a", href=True):
                txt = a.get_text(" ", strip=True)
                if any(k in txt for k in ["التالية", "التالي", "»", ">", "Next"]):
                    next_url = _normalize_url(a["href"], page_origin)
                    break

        if not next_url:
            # Check current page param
            cur_page = 1
            m_p = re.search(r"[?&]page=(\d+)", url)
            if m_p:
                cur_page = int(m_p.group(1))

            target_next = f"page={cur_page + 1}"
            for a in soup.find_all("a", href=True):
                if target_next in a["href"]:
                    next_url = _normalize_url(a["href"], page_origin)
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
        write_log(f"Shaahid4U get_items_list error: {e}")

    write_log(f"Shaahid4U loaded {len(items)} items from {url}")
    return items


def _extract_page_poster(soup, base=None):
    if not soup:
        return ""
    poster_el = soup.select_one(".poster, .image, .single-poster")
    if poster_el:
        p = _extract_poster_from_element(poster_el, base)
        if p:
            return p
    og_img = soup.find("meta", property="og:image")
    if og_img and og_img.get("content"):
        return _normalize_url(og_img["content"], base)
    return ""


def get_series_episodes(series_url):
    write_log(f"Shaahid4U fetching series episodes: {series_url}")
    episodes = []
    resp = _request_get(series_url)
    if not resp:
        return episodes

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        _clean_soup(soup)
        page_origin = _get_origin(resp.url or series_url)
        series_poster = _extract_page_poster(soup, page_origin)

        desc_el = soup.find(class_="description")
        series_plot = clean_title(desc_el.get_text(" ", strip=True)) if desc_el else ""

        def _collect_eps_from_soup(sp, sp_origin, default_poster, season_label=""):
            found = []
            # Prefer a.epss episode buttons (excludes bottom 'show-card' related recommendations)
            ep_anchors = [a for a in sp.select("a.epss[href]") if "/episode/" in a.get("href", "")]
            if not ep_anchors:
                ep_anchors = [
                    a for a in sp.find_all("a", href=True)
                    if "/episode/" in a["href"] and "show-card" not in (a.get("class") or [])
                ]
            for a in ep_anchors:
                ep_title = clean_title(a.get_text(" ", strip=True))
                ep_url = _normalize_url(a["href"], sp_origin)
                if not ep_title or len(ep_title) < 2:
                    continue
                full_title = f"{season_label} - {ep_title}" if season_label and season_label not in ep_title else ep_title
                found.append({
                    "title": full_title,
                    "original_title": full_title,
                    "url": ep_url,
                    "poster": default_poster,
                    "backdrop": default_poster,
                    "plot": series_plot,
                    "year": "",
                    "duration": "45'",
                    "quality": "HD",
                    "rating": "HD",
                    "type": "episode",
                })
            return found

        # 1. Check if current page (episode or season page) already lists its own season's episodes
        direct_eps = _collect_eps_from_soup(soup, page_origin, series_poster)
        if direct_eps:
            seen_ep_urls = set()
            for ep in direct_eps:
                if ep["url"] not in seen_ep_urls:
                    seen_ep_urls.add(ep["url"])
                    episodes.append(ep)

        # 2. If this is a main /series/ page (no direct episode buttons), fetch episodes from its season links
        if not episodes:
            season_links = []
            for a in soup.find_all("a", href=True):
                if "/season/" in a["href"] and not a["href"].rstrip("/").endswith("/episodes"):
                    s_href = _normalize_url(a["href"], page_origin)
                    s_label = clean_title(a.get_text(" ", strip=True))
                    if not any(u == s_href for u, _ in season_links):
                        season_links.append((s_href, s_label))

            seen_ep_urls = set()
            multi_season = len(season_links) > 1
            for s_url, s_label in season_links:
                s_resp = _request_get(s_url, referer=series_url)
                if not s_resp:
                    continue
                s_soup = BeautifulSoup(s_resp.text, "html.parser")
                _clean_soup(s_soup)
                s_origin = _get_origin(s_resp.url or s_url)
                s_poster = _extract_page_poster(s_soup, s_origin) or series_poster
                s_eps = _collect_eps_from_soup(
                    s_soup, s_origin, s_poster, season_label=(s_label if multi_season else "")
                )
                for ep in s_eps:
                    if ep["url"] not in seen_ep_urls:
                        seen_ep_urls.add(ep["url"])
                        episodes.append(ep)

    except Exception as e:
        write_log(f"Shaahid4U get_series_episodes error: {e}")

    write_log(f"Shaahid4U loaded {len(episodes)} episodes for {series_url}")
    return episodes


def _extract_host_name(url):
    if not url:
        return "Server"
    try:
        domain = urllib.parse.urlparse(url).netloc.replace("www.", "").lower()
        if "voe" in domain:
            return "Voe"
        if "dood" in domain:
            return "Doodstream"
        if "uqload" in domain:
            return "Uqload"
        if "mixdrop" in domain or "m1xdrop" in domain:
            return "Mixdrop"
        if "ok.ru" in domain or "odnoklassniki" in domain:
            return "Ok.ru"
        if "vidmoly" in domain:
            return "Vidmoly"
        if "gofile" in domain:
            return "Gofile"
        if "megaup" in domain:
            return "Megaup"
        if "vikingfile" in domain:
            return "Vikingfile"
        if "usersdrive" in domain:
            return "Usersdrive"
        if "vinovo" in domain:
            return "Vinovo"
        if "earnvids" in domain:
            return "Earnvids"
        if "savefiles" in domain:
            return "Savefiles"
        if "fastvid" in domain:
            return "Fastvid"
        if "clicknupload" in domain:
            return "Clicknupload"
        parts = domain.split(".")
        if len(parts) >= 2:
            return parts[-2].capitalize()
        return domain.capitalize()
    except Exception:
        return "Server"


def get_movie_details(url):
    write_log(f"Shaahid4U fetching details: {url}")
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
        html = resp.text
        soup = BeautifulSoup(html, "html.parser")
        _clean_soup(soup)

        page_origin = _get_origin(resp.url or url)

        # Title
        h1 = soup.find("h1")
        raw_title = h1.get_text(strip=True) if h1 else ""
        if not raw_title and soup.title:
            raw_title = soup.title.get_text(strip=True).split("-")[0].strip()
        details["title"] = clean_title(raw_title)
        details["original_title"] = details["title"]

        # Plot
        desc_el = soup.find(class_="description")
        if desc_el:
            details["plot"] = clean_title(desc_el.get_text(" ", strip=True))

        # Poster (from .poster style="--background-image-url: url(...)" or img)
        details["poster"] = _extract_page_poster(soup, page_origin)
        details["backdrop"] = details["poster"]

        # Genres, Quality, Year
        genres = []
        for a in soup.find_all("a", href=True):
            h = a["href"]
            t = a.get_text(strip=True)
            if "/genre/" in h and t not in genres:
                genres.append(t)
            elif "/release-year/" in h:
                details["year"] = t
            elif "/quality/" in h:
                details["quality"] = t

        if genres:
            details["genre"] = ", ".join(genres)

        # Rating
        rate_el = soup.find(class_="rate")
        if rate_el:
            details["rating"] = rate_el.get_text(strip=True)

        # Check for Watch Page and Download Page links
        watch_url = None
        dl_url = None

        for a in soup.find_all("a", href=True):
            href = a["href"]
            if "/watch/" in href and not watch_url:
                watch_url = _normalize_url(href, page_origin)
            elif "/download/" in href and not dl_url:
                dl_url = _normalize_url(href, page_origin)

        # Fallback to current URL if it already is watch or download
        if "/watch/" in url:
            watch_url = _normalize_url(url, page_origin)
        if "/download/" in url:
            dl_url = _normalize_url(url, page_origin)

        options = []
        seen_server_names = set()

        # 1. Extract streaming servers from Watch Page
        if watch_url:
            w_resp = _request_get(watch_url, referer=url)
            if w_resp:
                w_html = w_resp.text
                w_origin = _get_origin(w_resp.url or watch_url)
                w_soup = BeautifulSoup(w_html, "html.parser")
                _clean_soup(w_soup)

                # Filter out anti-bot honeytoken buttons (data-honeytoken="watch")
                honeytokens = set()
                for h_btn in w_soup.find_all(attrs={"data-honeytoken": True}):
                    if h_btn.get("data-token"):
                        honeytokens.add(h_btn["data-token"].strip())

                visible_tokens = set()
                for v_btn in w_soup.select("#servers .items_container button.btn-server[data-token]"):
                    if not v_btn.get("data-honeytoken") and v_btn.get("data-token"):
                        visible_tokens.add(v_btn["data-token"].strip())

                m_servers = re.search(r"const\s+servers\s*=\s*(\[.*?\]);", w_html, re.DOTALL)
                m_key = re.search(r"const\s+watchResolveKey\s*=\s*[\"']([^\"']+)[\"']", w_html)
                m_csrf = re.search(r"const\s+csrfToken\s*=\s*[\"']([^\"']+)[\"']", w_html)

                if m_servers and m_key:
                    try:
                        servers_list = json.loads(m_servers.group(1))
                        key = m_key.group(1)
                        csrf = m_csrf.group(1) if m_csrf else ""

                        for s in servers_list:
                            s_name = s.get("name", "Server").strip()
                            s_token = s.get("resolve_token", "").strip()
                            if not s_token:
                                continue
                            if s_token in honeytokens:
                                continue
                            if visible_tokens and s_token not in visible_tokens:
                                continue
                            if s_name in seen_server_names:
                                continue
                            seen_server_names.add(s_name)

                            h_label = s_name.capitalize()
                            opt_url = (
                                f"{w_origin}/watch/resolve?key={key}&token={s_token}"
                                f"&csrf={csrf}&ref={urllib.parse.quote(watch_url, safe='')}"
                            )

                            options.append({
                                "title": f"[مشاهدة] - {h_label}",
                                "action": "watch",
                                "watch_url": opt_url,
                                "server": h_label,
                                "host": h_label,
                                "server_name": s_name,
                                "quality": details["quality"] or "HD",
                                "size": "LIVE",
                            })
                    except Exception as ej:
                        write_log(f"Shaahid4U servers json parse error: {ej}")

        # 2. Extract download servers from Download Page
        if dl_url:
            d_resp = _request_get(dl_url, referer=url)
            if d_resp:
                d_origin = _get_origin(d_resp.url or dl_url)
                d_soup = BeautifulSoup(d_resp.text, "html.parser")
                _clean_soup(d_soup)

                down_container = d_soup.find(class_="down-container") or d_soup
                for a in down_container.find_all("a", class_="btn-down", href=True):
                    if a.get("data-honeytoken") or a.get("id") == "download-primary-server":
                        continue
                    btn_text = a.get_text(" ", strip=True)
                    btn_href = _normalize_url(a["href"], d_origin)
                    if not btn_href or "/m/" not in btn_href:
                        continue

                    # Text format e.g.: 'vinovo 1080', 'mixdrop 720'
                    parts = btn_text.split()
                    if not parts or parts[0].lower() == "server":
                        continue
                    srv_name = parts[0].rstrip(".")
                    res = parts[1] if len(parts) > 1 else "HD"
                    h_label = srv_name.capitalize()

                    opt_key = f"{srv_name}_{res}"
                    if opt_key in seen_server_names:
                        continue
                    seen_server_names.add(opt_key)

                    options.append({
                        "title": f"[تحميل] - {h_label} ({res}p)",
                        "action": "watch",
                        "watch_url": f"{btn_href}#ref={urllib.parse.quote(dl_url, safe='')}",
                        "server": h_label,
                        "host": h_label,
                        "server_name": srv_name,
                        "quality": f"{res}p",
                        "size": "N/A",
                    })

        details["options"] = options

    except Exception as e:
        write_log(f"Shaahid4U get_movie_details error: {e}")

    write_log(f"Shaahid4U loaded {len(details['options'])} options for: {details['title']}")
    return details


def _resolve_m_bridge(m_url, referer=None):
    """Follow Shaahid4U /m/<hash> bridge (either 302 Location redirect or 200 HTML iframe wrapper)."""
    if not m_url:
        return None
    origin = _get_origin(referer or m_url)
    cur_url = _normalize_url(m_url, origin)
    cur_ref = referer or f"{origin}/"

    for _ in range(3):
        try:
            r_m = session.get(
                cur_url,
                headers=get_headers(referer=cur_ref),
                allow_redirects=False,
                timeout=10,
            )
            if r_m.status_code in (301, 302, 303, 307, 308) and "Location" in r_m.headers:
                loc = _normalize_url(r_m.headers["Location"], _get_origin(cur_url))
                write_log(f"Shaahid4U /m/ redirected to: {loc}")
                if "/m/" in loc and _get_origin(loc) == _get_origin(cur_url):
                    cur_ref = cur_url
                    cur_url = loc
                    continue
                return LiteUrlParser(session=session).resolve(loc, referer=f"{origin}/")

            if r_m.status_code == 200:
                soup = BeautifulSoup(r_m.text, "html.parser")
                _clean_soup(soup)
                for ifr in soup.find_all("iframe", src=True):
                    ifr_src = (ifr.get("src") or "").strip()
                    if ifr_src and "/cdn-cgi/" not in ifr_src:
                        full_ifr = _normalize_url(ifr_src, _get_origin(cur_url))
                        write_log(f"Shaahid4U /m/ iframe target: {full_ifr}")
                        return LiteUrlParser(session=session).resolve(full_ifr, referer=f"{origin}/")
        except Exception as em:
            write_log(f"Shaahid4U /m/ fetch error on {cur_url}: {em}")
        break
    return None


def get_video_stream_url(watch_url):
    write_log(f"Shaahid4U resolving video stream: {watch_url}")
    if not watch_url:
        return None

    try:
        # Case A: Watch Resolve API URL
        if "/watch/resolve?" in watch_url:
            parsed = urllib.parse.urlparse(watch_url)
            params = urllib.parse.parse_qs(parsed.query)

            key = params.get("key", [""])[0]
            token = params.get("token", [""])[0]
            csrf = params.get("csrf", [""])[0]
            referer = urllib.parse.unquote(params.get("ref", [f"{BASE_URL}/"])[0])
            origin = _get_origin(referer) or _get_origin(watch_url) or BASE_URL
            referer = _normalize_url(referer, origin)

            def _do_resolve_post(req_origin, req_ref, req_key, req_token, req_csrf):
                post_headers = {
                    "User-Agent": get_current_user_agent(),
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                    "X-CSRF-TOKEN": req_csrf,
                    "X-Requested-With": "XMLHttpRequest",
                    "Referer": req_ref,
                    "Origin": req_origin,
                }
                payload = {
                    "key": req_key,
                    "token": req_token,
                    "human_signal": None,
                }
                return session.post(
                    f"{req_origin}/watch/resolve",
                    headers=post_headers,
                    json=payload,
                    timeout=10,
                )

            try:
                r_post = _do_resolve_post(origin, referer, key, token, csrf)
                # If session/key expired (403/419), refresh watch page once and retry
                if r_post.status_code in (403, 419) and "/watch/" in referer:
                    w_resp = _request_get(referer)
                    if w_resp:
                        w_html = w_resp.text
                        origin = _get_origin(w_resp.url or referer)
                        m_key = re.search(r"const\s+watchResolveKey\s*=\s*[\"']([^\"']+)[\"']", w_html)
                        m_csrf = re.search(r"const\s+csrfToken\s*=\s*[\"']([^\"']+)[\"']", w_html)
                        if m_key:
                            key = m_key.group(1)
                        if m_csrf:
                            csrf = m_csrf.group(1)
                        r_post = _do_resolve_post(origin, referer, key, token, csrf)

                if r_post.status_code == 200:
                    data = r_post.json()
                    if data.get("ok") and data.get("url"):
                        target_url = _normalize_url(data["url"], origin)
                        write_log(f"Shaahid4U resolve returned: {target_url}")
                        if "/m/" in target_url:
                            return _resolve_m_bridge(target_url, referer=referer)
                        return LiteUrlParser(session=session).resolve(target_url, referer=f"{origin}/")
                else:
                    write_log(f"Shaahid4U watch resolve HTTP {r_post.status_code}: {r_post.text[:200]}")
            except Exception as e_post:
                write_log(f"Shaahid4U watch resolve post error: {e_post}")
            return None

        # Case B: Download / M link with #ref=
        clean_url = watch_url.split("#")[0]
        ref = None
        if "#ref=" in watch_url:
            ref = urllib.parse.unquote(watch_url.split("#ref=")[1])

        if "/m/" in clean_url:
            return _resolve_m_bridge(clean_url, referer=ref)

        # Case C: Direct resolver via LiteUrlParser
        resolved = LiteUrlParser(session=session).resolve(clean_url)
        if resolved:
            return resolved

    except Exception as e:
        write_log(f"Shaahid4U get_video_stream_url error: {e}")

    return None


def get_direct_file_url(download_url):
    return get_video_stream_url(download_url)


def get_search_url(query):
    if not query:
        return ""
    return f"{BASE_URL}/search?s={urllib.parse.quote(str(query).strip())}"


def search(query):
    write_log(f"Shaahid4U searching: {query}")
    if not query:
        return []
    return get_items_list(get_search_url(query))
