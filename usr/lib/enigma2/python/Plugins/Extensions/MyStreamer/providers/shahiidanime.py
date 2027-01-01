import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://shahiid-anime.net"
WORKER_PROXY = "https://a.ahmed3311154.workers.dev/?url="

session = requests.Session()
adapter = requests.adapters.HTTPAdapter(pool_connections=10, pool_maxsize=10, max_retries=3)
session.mount("http://", adapter)
session.mount("https://", adapter)


def clean_title(title):
    if not title:
        return ""
    t = str(title).strip()
    t = re.sub(r"[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]", " ", t)
    t = re.sub(r"[\s\-–—|_]*(?:Shahiid\s*Anime|شاهد\s*انمي).*$", "", t, flags=re.IGNORECASE).strip()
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
    try:
        return urllib.parse.quote(u, safe=":/?&=#%")
    except Exception:
        return u


def _to_proxy_url(url):
    return f"{WORKER_PROXY}{urllib.parse.quote(url, safe=':/?&=#')}"


def _request_get(url, referer=None, timeout=10):
    try:
        resp = session.get(url, headers=get_headers(referer), timeout=timeout)
        if resp.status_code == 200 and resp.text:
            return resp
        write_log(f"ShahiidAnime direct request returned {resp.status_code}, trying proxy: {url}")
    except Exception as e:
        write_log(f"ShahiidAnime direct request failed ({e}), trying proxy: {url}")

    try:
        proxy_url = _to_proxy_url(url)
        resp = session.get(proxy_url, headers=get_headers(referer), timeout=timeout + 5)
        if resp.status_code == 200 and resp.text:
            return resp
    except Exception as e_proxy:
        write_log(f"ShahiidAnime proxy request failed ({e_proxy}): {url}")

    return None


def get_categories():
    return [
        {
            "id": "latest_episodes",
            "title": "الرئيسية (أحدث الحلقات)",
            "url": f"{BASE_URL}/",
            "type": "episodes",
        },
        {
            "id": "anime_series",
            "title": "قائمة الأنمي (مسلسلات)",
            "url": f"{BASE_URL}/series/",
            "type": "series",
        },
        {
            "id": "anime_movies",
            "title": "أفلام الأنمي",
            "url": f"{BASE_URL}/anime/",
            "type": "movies",
        },
        {
            "id": "anime_dubbed",
            "title": "الأنميات المدبلجة",
            "url": f"{BASE_URL}/seriesDubbed/",
            "type": "series",
        },
    ]


def _extract_poster(card):
    if not card:
        return ""
    img = card.find("img")
    if img:
        src = img.get("data-src") or img.get("src") or ""
        if src and not src.startswith("data:"):
            # Clean resize parameters to get full image if possible
            clean_src = src.split("?")[0] if "wp-content/uploads" in src else src
            return _normalize_url(clean_src)
    return ""


def get_items_list(page_url):
    write_log(f"ShahiidAnime fetching items: {page_url}")
    items = []
    resp = _request_get(page_url)
    if not resp:
        return items

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        seen_urls = set()

        posters = soup.find_all(class_="one-poster")
        for p in posters:
            a_tag = p.find("a", href=True)
            if not a_tag:
                continue

            href = _normalize_url(a_tag["href"])
            if not href or href in seen_urls:
                continue
            seen_urls.add(href)

            h2 = p.find("h2")
            raw_title = h2.get_text(" ", strip=True) if h2 else a_tag.get_text(" ", strip=True)
            clean_t = clean_title(raw_title)

            poster = _extract_poster(p)

            # Determine item type
            if "/anime/" in href:
                item_type = "movie"
            elif "/episodes/" in href:
                item_type = "episode"
            elif any(k in href for k in ["/series/", "/seriesDubbed/", "/seasons/"]):
                item_type = "series"
            else:
                item_type = "movie"

            # Episode number if applicable
            m_ep = re.search(r"(?:الحلقة|حلقة|ep)[\s\-_]*(\d+)", clean_t, re.IGNORECASE) or re.search(r"(?:الحلقة|حلقة|ep)[\s\-_]*(\d+)", urllib.parse.unquote(href), re.IGNORECASE)
            ep_num = int(m_ep.group(1)) if m_ep else 1

            items.append({
                "title": clean_t,
                "url": href,
                "poster": poster,
                "backdrop": poster,
                "type": item_type,
                "episode": ep_num,
            })

        # Pagination
        next_url = ""
        nav = soup.find(id="pagination") or soup.find(class_=["pagination", "nav-links", "wp-pagenavi"])
        if nav:
            for a in nav.find_all("a", href=True):
                txt = a.get_text(strip=True)
                if txt in ["›", "»", "التالي", "Next", ">"]:
                    next_url = _normalize_url(a["href"])
                    break
            if not next_url:
                current_span = nav.find(class_="current")
                if current_span:
                    nxt = current_span.find_next_sibling("a", href=True)
                    if nxt:
                        next_url = _normalize_url(nxt["href"])

        if next_url and next_url not in seen_urls:
            items.append({
                "title": "الصفحة التالية ->",
                "url": next_url,
                "type": "pagination",
                "poster": "",
            })

    except Exception as e:
        write_log(f"ShahiidAnime get_items_list parsing error: {e}")

    return items


def get_series_episodes(series_url):
    write_log(f"ShahiidAnime fetching series episodes: {series_url}")
    episodes = []
    resp = _request_get(series_url)
    if not resp:
        return episodes

    try:
        soup = BeautifulSoup(resp.text, "html.parser")

        # Series metadata
        h1 = soup.find("h1") or soup.find(class_="page-title")
        series_title = h1.get_text(" ", strip=True) if h1 else ""
        if not series_title and soup.title:
            series_title = soup.title.get_text(strip=True)
        series_title = clean_title(series_title)

        series_poster = _extract_poster(soup)
        og_img = soup.find("meta", property="og:image")
        if og_img and og_img.get("content"):
            series_poster = _normalize_url(og_img["content"])

        seen_urls = set()

        # Check for season links
        season_links = []
        for a in soup.find_all("a", href=True):
            href = _normalize_url(a["href"])
            if "/seasons/" in href and not any(k in href for k in ["url_rapport=", "name_rapport="]):
                if href not in season_links:
                    season_links.append(href)

        pages_to_check = season_links if season_links else [series_url]

        for p_url in pages_to_check:
            if p_url != series_url:
                p_resp = _request_get(p_url, referer=series_url)
                if not p_resp:
                    continue
                p_soup = BeautifulSoup(p_resp.text, "html.parser")
            else:
                p_soup = soup

            for a in p_soup.find_all("a", href=True):
                href = _normalize_url(a["href"])
                if "/episodes/" in href and href not in seen_urls:
                    seen_urls.add(href)
                    raw_text = a.get_text(" ", strip=True)
                    if not raw_text or raw_text == "مشاهدة الحلقة":
                        parent = a.find_parent("div") or a.find_parent("li")
                        if parent:
                            raw_text = parent.get_text(" ", strip=True)

                    m_ep = re.search(r"(?:الحلقة|حلقة|ep)[\s\-_]*(\d+)", raw_text, re.IGNORECASE) or re.search(r"(?:الحلقة|حلقة|ep)[\s\-_]*(\d+)", urllib.parse.unquote(href), re.IGNORECASE)
                    ep_num = int(m_ep.group(1)) if m_ep else 1
                    display_title = f"الحلقة {ep_num}" if m_ep else clean_title(raw_text)

                    ep_poster = _extract_poster(a.find_parent("div") or a.find_parent("li") or p_soup) or series_poster

                    episodes.append({
                        "title": display_title,
                        "url": href,
                        "poster": ep_poster,
                        "backdrop": series_poster or ep_poster,
                        "episode": ep_num,
                        "type": "episode",
                        "series_title": series_title,
                        "series_poster": series_poster,
                        "series_backdrop": series_poster,
                    })

        # Sort episodes ascending
        try:
            episodes.sort(key=lambda x: x.get("episode", 0))
        except Exception:
            pass

    except Exception as e:
        write_log(f"ShahiidAnime get_series_episodes parsing error: {e}")

    return episodes


def get_movie_details(url):
    write_log(f"ShahiidAnime fetching details: {url}")
    details = {
        "title": "",
        "original_title": "",
        "url": url,
        "poster": "",
        "backdrop": "",
        "plot": "",
        "rating": "HD",
        "year": "",
        "genre": "أنمي",
        "quality": "HD",
        "options": [],
        "type": "episode" if "/episodes/" in url else "movie",
    }

    resp = _request_get(url)
    if not resp:
        return details

    try:
        soup = BeautifulSoup(resp.text, "html.parser")

        # Title
        h1 = soup.find("h1") or soup.find(class_="entry-title")
        raw_title = h1.get_text(" ", strip=True) if h1 else ""
        if not raw_title and soup.title:
            raw_title = soup.title.get_text(strip=True)
        details["title"] = clean_title(raw_title)
        details["original_title"] = details["title"]

        # Plot
        story_el = soup.find(class_=["story", "details-story", "anime-story", "description", "entry-content"])
        if story_el:
            details["plot"] = clean_title(story_el.get_text(" ", strip=True))
        if not details["plot"]:
            meta_desc = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", property="og:description")
            if meta_desc and meta_desc.get("content"):
                details["plot"] = clean_title(meta_desc["content"])

        # Poster & Backdrop
        poster = ""
        og_img = soup.find("meta", property="og:image")
        if og_img and og_img.get("content"):
            poster = _normalize_url(og_img["content"])
        if not poster:
            poster = _extract_poster(soup)
        details["poster"] = poster
        details["backdrop"] = poster

        # Servers Extraction
        options = []
        seen_watch_urls = set()

        # 1. Check default iframe in services-cntn-ajax / tabs-cntn
        for ifr in soup.select("#services-cntn-ajax iframe, .tabs-cntn iframe"):
            src = ifr.get("src") or ifr.get("data-src") or ""
            if src.startswith("//"):
                src = "https:" + src
            src = _normalize_url(src)
            if src and src not in seen_watch_urls:
                seen_watch_urls.add(src)
                parsed = urllib.parse.urlparse(src)
                host = parsed.netloc.replace("www.", "")
                options.append({
                    "title": f"[مشاهدة] سيرفر مدمج ({host})",
                    "action": "watch",
                    "watch_url": src,
                    "server": host,
                    "quality": "HD",
                })

        # 2. Check tab buttons (.movies-servers .tabs-ul a.buttosn or any .buttosn)
        buttons = soup.select(".movies-servers .tabs-ul a.buttosn")
        if not buttons:
            buttons = soup.select(".buttosn[data-post]")
        for btn in buttons:
            s_name = clean_title(btn.get_text(" ", strip=True))
            post_id = (btn.get("data-post") or "").strip()
            serv = (btn.get("data-serv") or "").strip()
            server_id = (btn.get("data-server-id") or "").strip()
            frame = (btn.get("data-frameserver") or "").strip()
            is_film = btn.get("data-is_film")

            embed_url = ""
            if "<iframe" in frame:
                m_src = re.search(r'src=[\'"](.*?)[\'"]', frame)
                if m_src:
                    embed_url = m_src.group(1).strip()
            elif frame.startswith("http://") or frame.startswith("https://"):
                embed_url = frame
            elif frame.startswith("//"):
                embed_url = "https:" + frame
            elif "ok" in s_name.lower() and frame.isdigit():
                embed_url = f"https://ok.ru/videoembed/{frame}"
            elif post_id and (server_id or frame):
                # Query admin-ajax.php for server iframe (supports both data-server-id and legacy data-frameserver)
                ajax_url = f"{BASE_URL}/wp-admin/admin-ajax.php"
                payload = {
                    "action": "codecanal_ajax_request",
                    "post": post_id,
                    "serv": serv,
                }
                if server_id:
                    payload["server_id"] = server_id
                if frame:
                    payload["frameserver"] = frame
                if is_film is not None:
                    payload["is_film"] = str(is_film).strip()
                ajax_headers = {
                    "User-Agent": get_current_user_agent(),
                    "Referer": url,
                    "X-Requested-With": "XMLHttpRequest",
                }
                try:
                    r_ajax = session.get(ajax_url, params=payload, headers=ajax_headers, timeout=8)
                    if r_ajax.status_code != 200 or "<iframe" not in r_ajax.text.lower():
                        r_ajax = session.post(ajax_url, data=payload, headers=ajax_headers, timeout=8)
                    if r_ajax.status_code == 200 and r_ajax.text:
                        a_soup = BeautifulSoup(r_ajax.text, "html.parser")
                        a_ifr = a_soup.find("iframe")
                        if a_ifr:
                            embed_url = (a_ifr.get("src") or a_ifr.get("data-src") or "").strip()
                except Exception as e_ajax:
                    write_log(f"ShahiidAnime ajax server error ({s_name}): {e_ajax}")

            if embed_url:
                if embed_url.startswith("//"):
                    embed_url = "https:" + embed_url
                embed_url = _normalize_url(embed_url)
                if embed_url not in seen_watch_urls:
                    seen_watch_urls.add(embed_url)
                    parsed = urllib.parse.urlparse(embed_url)
                    host = parsed.netloc.replace("www.", "") or s_name
                    options.append({
                        "title": f"[مشاهدة] {s_name} ({host})",
                        "action": "watch",
                        "watch_url": embed_url,
                        "server": host,
                        "quality": "HD",
                    })

        # 3. Check download mirrors button (.btns-single-down a.btn-download-eps)
        down_btn = soup.find("a", class_="btn-download-eps") or soup.find("a", href=lambda h: h and "download=" in h)
        if down_btn and down_btn.get("href"):
            down_page_url = _normalize_url(down_btn["href"])
            try:
                r_down = session.get(down_page_url, headers=get_headers(referer=url), timeout=6)
                if r_down.status_code == 200 and r_down.text:
                    d_soup = BeautifulSoup(r_down.text, "html.parser")
                    for a_dl in d_soup.find_all("a", href=True):
                        dl_href = a_dl["href"].strip()
                        if not dl_href.startswith("http"):
                            continue
                        parsed_dl = urllib.parse.urlparse(dl_href)
                        dl_host = parsed_dl.netloc.replace("www.", "")
                        if dl_host and not any(ign in dl_host for ign in ["shahiid-anime.net", "facebook.com", "twitter.com", "instagram.com", "t.me", "telegram", "youtube.com", "youtu.be", "whatsapp.com"]):
                            dl_name = clean_title(a_dl.get_text(" ", strip=True)) or dl_host
                            if dl_href not in seen_watch_urls:
                                seen_watch_urls.add(dl_href)
                                options.append({
                                    "title": f"[تحميل] {dl_name} ({dl_host})",
                                    "action": "download",
                                    "download_url": dl_href,
                                    "watch_url": dl_href,
                                    "server": dl_host,
                                    "quality": "HD",
                                })
            except Exception as e_dl:
                write_log(f"ShahiidAnime download page error: {e_dl}")

        details["options"] = options

    except Exception as e:
        write_log(f"ShahiidAnime get_movie_details parsing error: {e}")

    return details


def get_video_stream_url(watch_url):
    write_log(f"ShahiidAnime resolving video stream: {watch_url}")
    if not watch_url:
        return None

    try:
        clean_url = watch_url.split("#")[0].strip()

        # Direct resolver via LiteUrlParser
        resolved = LiteUrlParser(session=session).resolve(clean_url)
        if resolved:
            return resolved

        # If not directly resolved, fetch page to see if it wraps an inner iframe or video
        resp = session.get(clean_url, headers=get_headers(referer=f"{BASE_URL}/"), timeout=8)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            ifr = soup.find("iframe", src=True)
            if ifr:
                inner_src = _normalize_url(ifr["src"])
                if inner_src and inner_src != clean_url:
                    write_log(f"ShahiidAnime nested iframe found: {inner_src}")
                    resolved_inner = LiteUrlParser(session=session).resolve(inner_src)
                    if resolved_inner:
                        return resolved_inner

    except Exception as e:
        write_log(f"ShahiidAnime get_video_stream_url error: {e}")

    return None


def get_direct_file_url(download_url):
    return get_video_stream_url(download_url)


def search(query):
    write_log(f"ShahiidAnime searching: {query}")
    results = []
    if not query:
        return results

    try:
        search_url = f"{BASE_URL}/?s={urllib.parse.quote(query.strip())}"
        resp = _request_get(search_url)
        if not resp:
            return results

        soup = BeautifulSoup(resp.text, "html.parser")
        seen_urls = set()

        posters = soup.find_all(class_="one-poster")
        for p in posters:
            a_tag = p.find("a", href=True)
            if not a_tag:
                continue

            href = _normalize_url(a_tag["href"])
            if not href or href in seen_urls:
                continue
            seen_urls.add(href)

            h2 = p.find("h2")
            raw_title = h2.get_text(" ", strip=True) if h2 else a_tag.get_text(" ", strip=True)
            clean_t = clean_title(raw_title)

            poster = _extract_poster(p)

            if "/anime/" in href:
                item_type = "movie"
            elif "/episodes/" in href:
                item_type = "episode"
            elif any(k in href for k in ["/series/", "/seriesDubbed/", "/seasons/"]):
                item_type = "series"
            else:
                item_type = "movie"

            results.append({
                "title": clean_t,
                "url": href,
                "poster": poster,
                "backdrop": poster,
                "type": item_type,
            })

    except Exception as e:
        write_log(f"ShahiidAnime search error: {e}")

    return results
