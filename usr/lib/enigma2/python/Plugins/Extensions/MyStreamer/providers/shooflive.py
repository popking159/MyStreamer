from concurrent.futures import ThreadPoolExecutor
import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://q2.shooflive.sbs"
FALLBACK_URL = "https://shooflive.watch"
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
    t = re.sub(r"[\s\-–—|_]*(?:موقع\s+)?شوف\s*لايف.*$", "", t, flags=re.IGNORECASE).strip()
    t = re.sub(r"[\s\-–—|_]*(?:shooflive|shoof\s*live).*$", "", t, flags=re.IGNORECASE).strip()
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
        write_log(f"ShoofLive direct request returned {resp.status_code}, trying fallback: {url}")
    except Exception as e:
        write_log(f"ShoofLive direct request failed ({e}), trying fallback: {url}")

    # Fallback to alternate domain if main failed
    alt_url = url.replace(BASE_URL, FALLBACK_URL) if BASE_URL in url else url.replace(FALLBACK_URL, BASE_URL)
    if alt_url != url:
        try:
            resp = session.get(alt_url, headers=get_headers(referer), timeout=timeout)
            if resp.status_code == 200 and resp.text:
                return resp
        except Exception:
            pass

    # Fallback to proxy
    try:
        proxy_url = _to_proxy_url(url)
        resp = session.get(proxy_url, headers=get_headers(referer), timeout=timeout + 5)
        if resp.status_code == 200 and resp.text:
            return resp
    except Exception as e_proxy:
        write_log(f"ShoofLive proxy request failed ({e_proxy}): {url}")

    return None


def get_categories():
    return [
        {
            "id": "latest",
            "title": "الرئيسية (أحدث الإضافات)",
            "url": f"{BASE_URL}/",
            "type": "episodes",
        },
        {
            "id": "turkish_series",
            "title": "مسلسلات تركية",
            "url": f"{BASE_URL}/turkish-series/",
            "type": "series",
        },
        {
            "id": "arabic_series",
            "title": "مسلسلات عربية",
            "url": f"{BASE_URL}/arabic-series/",
            "type": "series",
        },
        {
            "id": "foreign_series",
            "title": "مسلسلات اجنبية",
            "url": f"{BASE_URL}/foreign-series/",
            "type": "series",
        },
        {
            "id": "asian_series",
            "title": "مسلسلات اسيوية",
            "url": f"{BASE_URL}/asian-series/",
            "type": "series",
        },
        {
            "id": "dubbed_series",
            "title": "مسلسلات مدبلجة",
            "url": f"{BASE_URL}/dubbed-series/",
            "type": "series",
        },
        {
            "id": "ramadan_series",
            "title": "مسلسلات رمضان 2026",
            "url": f"{BASE_URL}/ramadan-series-2026/",
            "type": "series",
        },
        {
            "id": "turkish_movies",
            "title": "افلام تركية",
            "url": f"{BASE_URL}/turkish-movies/",
            "type": "movies",
        },
        {
            "id": "arabic_movies",
            "title": "افلام عربية",
            "url": f"{BASE_URL}/arabic-movies/",
            "type": "movies",
        },
        {
            "id": "foreign_movies",
            "title": "افلام اجنبية",
            "url": f"{BASE_URL}/foreign-movies/",
            "type": "movies",
        },
        {
            "id": "asian_movies",
            "title": "افلام اسيوية",
            "url": f"{BASE_URL}/asian-movies/",
            "type": "movies",
        },
        {
            "id": "indian_movies",
            "title": "افلام هندية",
            "url": f"{BASE_URL}/indian-movies/",
            "type": "movies",
        },
        {
            "id": "animation_movies",
            "title": "افلام انيميشن",
            "url": f"{BASE_URL}/animation-movies/",
            "type": "movies",
        },
    ]


def _extract_poster(element):
    if not element:
        return ""
    img = element.find("img")
    if img:
        src = img.get("data-src") or img.get("src") or ""
        if src and not src.startswith("data:"):
            return _normalize_url(src)
    for bg in element.find_all(attrs={"style": True}):
        st = bg["style"]
        m = re.search(r"url\(['\"]?(.*?)['\"]?\)", st)
        if m:
            p = m.group(1).strip()
            if p and not p.startswith("data:"):
                return _normalize_url(p)
    return ""


def get_items_list(page_url):
    write_log(f"ShoofLive fetching items: {page_url}")
    items = []
    resp = _request_get(page_url)
    if not resp:
        return items

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        seen_urls = set()

        # Target card elements: article.post, a.slv2-card, or div.block-post
        cards = soup.select("article.post, a.slv2-card, div.block-post")
        for card in cards:
            if card.name == "a":
                a_tag = card
            else:
                a_tag = card.find("a", href=True)
            if not a_tag:
                continue

            href = _normalize_url(a_tag.get("href", ""))
            if not href or href in seen_urls:
                continue
            seen_urls.add(href)

            # Title
            t_el = card.find(class_=["title", "slv2-name"]) or a_tag
            raw_title = t_el.get_text(" ", strip=True) if t_el else a_tag.get("title", "")
            if not raw_title:
                raw_title = a_tag.get("title", "")
            clean_t = clean_title(raw_title)

            poster = _extract_poster(card)

            # Determine type
            if "/series/" in href:
                item_type = "series"
            elif "/movies/" in href or "/movie/" in href:
                item_type = "movie"
            elif "/episode/" in href:
                item_type = "episode"
            else:
                item_type = "movie"

            # Episode number if present
            ep_num = ""
            ep_div = card.find(class_="episodeNum")
            if ep_div:
                m_ep = re.search(r"(\d+)", ep_div.get_text())
                if m_ep:
                    ep_num = m_ep.group(1)
            if not ep_num:
                m_t = re.search(r"(?:الحلقة|حلقة|ep)[\s\-_]*(\d+)", clean_t, re.IGNORECASE)
                if m_t:
                    ep_num = m_t.group(1)

            items.append({
                "title": clean_t,
                "url": href,
                "poster": poster,
                "backdrop": poster,
                "type": item_type,
                "episode": int(ep_num) if ep_num.isdigit() else 1,
            })

        # Pagination
        next_url = ""
        nav = soup.find(class_=["navigation", "pagination", "slv2-pagination"]) or soup.find(id="pagination")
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
        write_log(f"ShoofLive get_items_list parsing error: {e}")

    return items


def get_series_episodes(series_url):
    write_log(f"ShoofLive fetching series episodes: {series_url}")
    episodes = []
    resp = _request_get(series_url)
    if not resp:
        return episodes

    try:
        soup = BeautifulSoup(resp.text, "html.parser")

        # Series metadata
        h1 = soup.find("h1") or soup.find(class_="title")
        series_title = h1.get_text(" ", strip=True) if h1 else ""
        if not series_title and soup.title:
            series_title = soup.title.get_text(strip=True)
        series_title = clean_title(series_title)

        series_poster = _extract_poster(soup)
        og_img = soup.find("meta", property="og:image")
        if og_img and og_img.get("content"):
            series_poster = _normalize_url(og_img["content"])

        seen_urls = set()
        cards = soup.select("article.post, div.block-post, div.episodes-list a, .watch-tabs-cnt a")
        for card in cards:
            if card.name == "a":
                a_tag = card
            else:
                a_tag = card.find("a", href=True)
            if not a_tag:
                continue

            href = _normalize_url(a_tag["href"])
            if not href or "/episode/" not in href or href in seen_urls:
                continue
            seen_urls.add(href)

            t_el = card.find(class_="title") or a_tag
            raw_title = t_el.get_text(" ", strip=True) if t_el else a_tag.get("title", "")
            if not raw_title:
                raw_title = a_tag.get("title", "")
            clean_t = clean_title(raw_title)

            ep_poster = _extract_poster(card) or series_poster

            ep_num = ""
            ep_div = card.find(class_="episodeNum")
            if ep_div:
                m_ep = re.search(r"(\d+)", ep_div.get_text())
                if m_ep:
                    ep_num = m_ep.group(1)
            if not ep_num:
                m_t = re.search(r"(?:الحلقة|حلقة|ep)[\s\-_]*(\d+)", clean_t, re.IGNORECASE)
                if m_t:
                    ep_num = m_t.group(1)

            display_title = f"الحلقة {ep_num}" if ep_num else clean_t

            episodes.append({
                "title": display_title,
                "url": href,
                "poster": ep_poster,
                "backdrop": series_poster or ep_poster,
                "episode": int(ep_num) if ep_num.isdigit() else 1,
                "type": "episode",
                "series_title": series_title,
                "series_poster": series_poster,
                "series_backdrop": series_poster,
            })

        # Fallback if no episodes found via cards
        if not episodes:
            for a in soup.find_all("a", href=True):
                href = _normalize_url(a["href"])
                if "/episode/" in href and href not in seen_urls:
                    seen_urls.add(href)
                    raw_text = clean_title(a.get_text(" ", strip=True))
                    m_t = re.search(r"(?:الحلقة|حلقة|ep)[\s\-_]*(\d+)", raw_text, re.IGNORECASE)
                    ep_num = m_t.group(1) if m_t else ""
                    display_title = f"الحلقة {ep_num}" if ep_num else raw_text
                    episodes.append({
                        "title": display_title,
                        "url": href,
                        "poster": series_poster,
                        "backdrop": series_poster,
                        "episode": int(ep_num) if ep_num.isdigit() else 1,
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
        write_log(f"ShoofLive get_series_episodes parsing error: {e}")

    return episodes


def _fetch_albaplayer_server(item):
    name, u, headers = item
    try:
        r = session.get(u, headers=headers, timeout=6)
        if r.status_code == 200 and r.text:
            s = BeautifulSoup(r.text, "html.parser")
            ifr = s.find("iframe")
            if ifr and ifr.get("src"):
                return (name, ifr["src"].strip())
    except Exception:
        pass
    return (name, u)


def get_movie_details(url):
    write_log(f"ShoofLive fetching details: {url}")
    details = {
        "title": "",
        "original_title": "",
        "url": url,
        "poster": "",
        "backdrop": "",
        "plot": "",
        "rating": "HD",
        "year": "",
        "genre": "مسلسلات وافلام",
        "quality": "HD",
        "options": [],
        "type": "episode" if "/episode/" in url else "movie",
    }

    resp = _request_get(url)
    if not resp:
        return details

    try:
        soup = BeautifulSoup(resp.text, "html.parser")

        # Title
        h1 = soup.find("h1") or soup.find(class_="title")
        raw_title = h1.get_text(" ", strip=True) if h1 else ""
        if not raw_title and soup.title:
            raw_title = soup.title.get_text(strip=True)
        details["title"] = clean_title(raw_title)
        details["original_title"] = details["title"]

        # Plot
        story_el = soup.find(class_=["story", "singleInfo", "description", "synopsis"])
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

        # Find main player iframe (e.g. albaplayer or embed)
        player_iframe_src = ""
        ifr = soup.select_one(".getEmbed iframe, .watch iframe, iframe")
        if ifr and ifr.get("src"):
            player_iframe_src = _normalize_url(ifr["src"].strip())

        if player_iframe_src:
            if "albaplayer" in player_iframe_src:
                try:
                    p_headers = get_headers(referer=url)
                    p_resp = session.get(player_iframe_src, headers=p_headers, timeout=8)
                    if p_resp.status_code == 200 and p_resp.text:
                        p_soup = BeautifulSoup(p_resp.text, "html.parser")

                        server_items = []
                        menu_links = p_soup.select("ul.aplr-menu a.aplr-link")
                        if menu_links:
                            for a_serv in menu_links:
                                s_name = a_serv.get_text(strip=True)
                                s_href = _normalize_url(a_serv["href"], base=player_iframe_src)
                                server_items.append((s_name, s_href, p_headers))
                        else:
                            # Direct single iframe in albaplayer
                            single_ifr = p_soup.find("iframe")
                            if single_ifr and single_ifr.get("src"):
                                server_items.append(("سيرفر المشاهدة", single_ifr["src"].strip(), p_headers))

                        # Fetch server iframes in parallel
                        if server_items:
                            with ThreadPoolExecutor(max_workers=min(6, len(server_items))) as pool:
                                fetched = list(pool.map(_fetch_albaplayer_server, server_items))

                            for s_name, embed_target in fetched:
                                emb_clean = embed_target.strip()
                                if emb_clean.startswith("//"):
                                    emb_clean = "https:" + emb_clean
                                emb_clean = _normalize_url(emb_clean)
                                if emb_clean and emb_clean not in seen_watch_urls:
                                    seen_watch_urls.add(emb_clean)
                                    parsed = urllib.parse.urlparse(emb_clean)
                                    host_name = parsed.netloc.replace("www.", "") or s_name
                                    options.append({
                                        "title": f"[مشاهدة] {s_name} ({host_name})",
                                        "action": "watch",
                                        "watch_url": emb_clean,
                                        "server": host_name,
                                        "quality": "HD",
                                    })
                except Exception as e_alba:
                    write_log(f"ShoofLive albaplayer extraction error: {e_alba}")

            else:
                # Direct embedded iframe
                if player_iframe_src not in seen_watch_urls:
                    seen_watch_urls.add(player_iframe_src)
                    parsed = urllib.parse.urlparse(player_iframe_src)
                    host = parsed.netloc.replace("www.", "")
                    options.append({
                        "title": f"[مشاهدة] سيرفر مدمج ({host})",
                        "action": "watch",
                        "watch_url": player_iframe_src,
                        "server": host,
                        "quality": "HD",
                    })

        details["options"] = options

    except Exception as e:
        write_log(f"ShoofLive get_movie_details parsing error: {e}")

    return details


def get_video_stream_url(watch_url):
    write_log(f"ShoofLive resolving video stream: {watch_url}")
    if not watch_url:
        return None

    try:
        clean_url = watch_url.split("#")[0].strip()

        # If it's an albaplayer link, first fetch it to get the inner embed iframe
        if "albaplayer" in clean_url:
            try:
                r_alb = session.get(clean_url, headers=get_headers(referer=f"{BASE_URL}/"), timeout=8)
                if r_alb.status_code == 200 and r_alb.text:
                    s_alb = BeautifulSoup(r_alb.text, "html.parser")
                    ifr = s_alb.find("iframe")
                    if ifr and ifr.get("src"):
                        clean_url = _normalize_url(ifr["src"].strip())
            except Exception as e_alb:
                write_log(f"ShoofLive albaplayer inner resolve error: {e_alb}")

        # Direct resolve via LiteUrlParser
        resolved = LiteUrlParser(session=session).resolve(clean_url)
        if resolved:
            return resolved

        # Fallback to fetching page for nested iframe
        resp = session.get(clean_url, headers=get_headers(referer=f"{BASE_URL}/"), timeout=8)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            ifr = soup.find("iframe", src=True)
            if ifr:
                inner_src = _normalize_url(ifr["src"])
                if inner_src and inner_src != clean_url:
                    write_log(f"ShoofLive nested iframe found: {inner_src}")
                    resolved_inner = LiteUrlParser(session=session).resolve(inner_src)
                    if resolved_inner:
                        return resolved_inner

    except Exception as e:
        write_log(f"ShoofLive get_video_stream_url error: {e}")

    return None


def get_direct_file_url(download_url):
    return get_video_stream_url(download_url)


def search(query):
    write_log(f"ShoofLive searching: {query}")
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

        cards = soup.select("article.post, a.slv2-card, div.block-post")
        for card in cards:
            if card.name == "a":
                a_tag = card
            else:
                a_tag = card.find("a", href=True)
            if not a_tag:
                continue

            href = _normalize_url(a_tag.get("href", ""))
            if not href or href in seen_urls:
                continue
            seen_urls.add(href)

            t_el = card.find(class_=["title", "slv2-name"]) or a_tag
            raw_title = t_el.get_text(" ", strip=True) if t_el else a_tag.get("title", "")
            clean_t = clean_title(raw_title)

            poster = _extract_poster(card)

            if "/series/" in href:
                item_type = "series"
            elif "/movies/" in href or "/movie/" in href:
                item_type = "movie"
            elif "/episode/" in href:
                item_type = "episode"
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
        write_log(f"ShoofLive search error: {e}")

    return results

