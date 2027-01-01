import base64
import json
import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://krmzy.org"
WORKER_PROXY = "https://a.ahmed3311154.workers.dev/?url="

SERVER_EMBED_TEMPLATES = {
    "arab hd": "https://arabhd.onl/embed-{id}.html",
    "estream": "https://arabveturk.com/embed-{id}.html",
    "red hd": "https://iplayerhls.com/e/{id}",
    "ok": "https://ok.ru/videoembed/{id}",
    "box": "https://youdboox.com/embed-{id}.html",
    "now": "https://extreamnow.org/embed-{id}.html",
    "facebook": "https://app.videas.fr/embed/media/{id}",
    "pro hd": "https://w.larhu.website/play.php?id={id}",
    "pro": "https://mdna.upns.online/#{id}",
    "youtube": "https://www.youtube.com/watch?v={id}",
    "youtube_in": "https://www.youtube.com/embed/{id}",
    "dailymotion": "https://www.dailymotion.com/video/{id}",
}

session = requests.Session()
adapter = requests.adapters.HTTPAdapter(pool_connections=10, pool_maxsize=10, max_retries=3)
session.mount("http://", adapter)
session.mount("https://", adapter)


def clean_title(title):
    if not title:
        return ""
    t = str(title).strip()
    t = re.sub(r"[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]", " ", t)
    t = re.sub(r"[\s\-–—|_]*(?:موقع\s+)?قرمزي.*$", "", t, flags=re.IGNORECASE).strip()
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


def _clean_soup(soup):
    for tag in soup(["script", "style", "noscript", "meta"]):
        tag.decompose()


def _request_get(url, referer=None, timeout=10):
    try:
        resp = session.get(url, headers=get_headers(referer), timeout=timeout)
        if resp.status_code == 200 and resp.text:
            return resp
        write_log(f"Krmzy direct request returned status {resp.status_code}, trying proxy: {url}")
    except Exception as e:
        write_log(f"Krmzy direct request failed ({e}), trying proxy: {url}")

    try:
        proxy_url = _to_proxy_url(url)
        resp = session.get(proxy_url, headers=get_headers(referer), timeout=timeout + 5)
        if resp.status_code == 200 and resp.text:
            return resp
    except Exception as e_proxy:
        write_log(f"Krmzy proxy request failed ({e_proxy}): {url}")

    return None


def get_categories():
    return [
        {
            "id": "latest_episodes",
            "title": "الحلقات الجديدة",
            "url": f"{BASE_URL}/",
            "type": "episodes",
        },
        {
            "id": "series_list",
            "title": "قائمة المسلسلات",
            "url": f"{BASE_URL}/series-list/",
            "type": "series",
        },
    ]


def _extract_poster(element):
    if not element:
        return ""
    for bg_el in element.find_all(attrs={"style": True}):
        st = bg_el["style"]
        m = re.search(r"url\(['\"]?(.*?)['\"]?\)", st)
        if m:
            p = m.group(1).strip()
            if p:
                return _normalize_url(p)
    img = element.find("img")
    if img:
        p = img.get("data-src") or img.get("src") or ""
        if p and not p.startswith("data:"):
            return _normalize_url(p)
    return ""


def get_items_list(page_url):
    write_log(f"Krmzy fetching items: {page_url}")
    items = []
    resp = _request_get(page_url)
    if not resp:
        return items

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        seen_urls = set()

        articles = soup.find_all("article")
        for art in articles:
            a_tag = art.find("a", href=True)
            if not a_tag:
                continue

            href = _normalize_url(a_tag["href"])
            if not href or href in seen_urls:
                continue
            seen_urls.add(href)

            raw_title = ""
            title_div = art.find(class_="title")
            if title_div:
                raw_title = title_div.get_text(" ", strip=True)
            if not raw_title:
                raw_title = a_tag.get("title") or a_tag.get_text(" ", strip=True)
            clean_t = clean_title(raw_title)

            poster = _extract_poster(art)

            ep_num = ""
            ep_div = art.find(class_="episodeNum")
            if ep_div:
                ep_text = ep_div.get_text(" ", strip=True)
                m_ep = re.search(r"(\d+)", ep_text)
                if m_ep:
                    ep_num = m_ep.group(1)

            item_type = "series" if "/series/" in href else "episode"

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
        nav = soup.find(class_=["navigation", "pagination", "nav-links"])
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
        write_log(f"Krmzy get_items_list parsing error: {e}")

    return items


def get_series_episodes(series_url):
    write_log(f"Krmzy fetching series episodes: {series_url}")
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
        articles = soup.find_all("article")
        for art in articles:
            a_tag = art.find("a", href=True)
            if not a_tag:
                continue

            href = _normalize_url(a_tag["href"])
            if not href or "/episode/" not in href or href in seen_urls:
                continue
            seen_urls.add(href)

            raw_title = ""
            title_div = art.find(class_="title")
            if title_div:
                raw_title = title_div.get_text(" ", strip=True)
            if not raw_title:
                raw_title = a_tag.get("title") or a_tag.get_text(" ", strip=True)
            raw_title = clean_title(raw_title)

            ep_poster = _extract_poster(art) or series_poster

            ep_num = ""
            ep_div = art.find(class_="episodeNum")
            if ep_div:
                ep_text = ep_div.get_text(" ", strip=True)
                m_ep = re.search(r"(\d+)", ep_text)
                if m_ep:
                    ep_num = m_ep.group(1)
            if not ep_num:
                m_tnum = re.search(r"(?:الحلقة|حلقة)\s*(\d+)", raw_title)
                if m_tnum:
                    ep_num = m_tnum.group(1)

            display_title = f"الحلقة {ep_num}" if ep_num else raw_title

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

        # Fallback if articles didn't capture episode links
        if not episodes:
            for a in soup.find_all("a", href=True):
                href = _normalize_url(a["href"])
                if "/episode/" in href and href not in seen_urls:
                    seen_urls.add(href)
                    t = clean_title(a.get_text(" ", strip=True))
                    m_ep = re.search(r"(?:الحلقة|حلقة)\s*(\d+)", t)
                    ep_num = m_ep.group(1) if m_ep else ""
                    display_title = f"الحلقة {ep_num}" if ep_num else t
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
        write_log(f"Krmzy get_series_episodes parsing error: {e}")

    return episodes


def _extract_servers_from_post(post_b64):
    options = []
    if not post_b64:
        return options
    try:
        # Base64 decode JSON
        decoded = base64.b64decode(post_b64).decode("utf-8")
        data = json.loads(decoded)
        servers = data.get("servers", [])
        for s in servers:
            s_name = s.get("name", "").strip()
            s_id = s.get("id", "").strip()
            if not s_id and not s_name:
                continue

            embed_url = ""
            tmpl = SERVER_EMBED_TEMPLATES.get(s_name.lower())
            if tmpl:
                embed_url = tmpl.format(id=s_id)
            elif s_id.startswith("http://") or s_id.startswith("https://"):
                embed_url = s_id
            elif s_name.lower() == "express":
                embed_url = s_id

            if embed_url:
                parsed = urllib.parse.urlparse(embed_url)
                host_name = parsed.netloc.replace("www.", "") or s_name
                options.append({
                    "title": f"[مشاهدة] {s_name} ({host_name})",
                    "action": "watch",
                    "watch_url": embed_url,
                    "server": host_name,
                    "quality": "HD",
                })
    except Exception as e:
        write_log(f"Krmzy error decoding post param: {e}")
    return options


def get_movie_details(url):
    write_log(f"Krmzy fetching details: {url}")
    details = {
        "title": "",
        "original_title": "",
        "url": url,
        "poster": "",
        "backdrop": "",
        "plot": "",
        "rating": "HD",
        "year": "",
        "genre": "مسلسلات تركية",
        "quality": "HD",
        "options": [],
        "type": "episode",
    }

    resp = _request_get(url)
    if not resp:
        return details

    try:
        html_text = resp.text
        soup = BeautifulSoup(html_text, "html.parser")

        # Title
        h1 = soup.find("h1") or soup.find(class_="title")
        raw_title = h1.get_text(" ", strip=True) if h1 else ""
        if not raw_title and soup.title:
            raw_title = soup.title.get_text(strip=True)
        details["title"] = clean_title(raw_title)
        details["original_title"] = details["title"]

        # Plot
        story_el = soup.find(class_=["story", "description", "overview", "singleInfo"])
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

        # 1. Base64 post param in <a> links (e.g. class="fullscreen-clickable")
        post_match = None
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if "post=" in href:
                m = re.search(r"post=([a-zA-Z0-9+/=]+)", href)
                if m:
                    post_match = m.group(1)
                    break

        if not post_match:
            m = re.search(r"post=([a-zA-Z0-9+/=]{20,})", html_text)
            if m:
                post_match = m.group(1)

        if post_match:
            post_opts = _extract_servers_from_post(post_match)
            for opt in post_opts:
                w_url = opt.get("watch_url")
                if w_url and w_url not in seen_watch_urls:
                    seen_watch_urls.add(w_url)
                    options.append(opt)

        # 2. Check qesen.net direct link if options still empty
        if not options:
            qesen_link = None
            for a in soup.find_all("a", href=True):
                if "qesen.net" in a["href"]:
                    qesen_link = a["href"]
                    break
            if qesen_link:
                try:
                    q_resp = session.get(qesen_link, headers=get_headers(referer=url), timeout=8)
                    if q_resp.status_code == 200:
                        q_soup = BeautifulSoup(q_resp.text, "html.parser")
                        for li in q_soup.select(".serversList li"):
                            s_name = li.get("data-name", "").strip()
                            s_id = li.get("data-server", "").strip()
                            if s_id and s_name:
                                tmpl = SERVER_EMBED_TEMPLATES.get(s_name.lower())
                                if tmpl:
                                    emb = tmpl.format(id=s_id)
                                    parsed = urllib.parse.urlparse(emb)
                                    host = parsed.netloc.replace("www.", "")
                                    if emb not in seen_watch_urls:
                                        seen_watch_urls.add(emb)
                                        options.append({
                                            "title": f"[مشاهدة] {s_name} ({host})",
                                            "action": "watch",
                                            "watch_url": emb,
                                            "server": host,
                                            "quality": "HD",
                                        })
                except Exception as eq:
                    write_log(f"Krmzy qesen fetch error: {eq}")

        # 3. Iframe fallback
        for ifr in soup.find_all("iframe", src=True):
            src = _normalize_url(ifr["src"])
            if src and src not in seen_watch_urls and not any(k in src.lower() for k in ["facebook.com/plugins", "google", "disqus"]):
                seen_watch_urls.add(src)
                parsed = urllib.parse.urlparse(src)
                host = parsed.netloc.replace("www.", "")
                options.append({
                    "title": f"[مشاهدة] سيرفر ({host})",
                    "action": "watch",
                    "watch_url": src,
                    "server": host,
                    "quality": "HD",
                })

        details["options"] = options

    except Exception as e:
        write_log(f"Krmzy get_movie_details parsing error: {e}")

    return details


def get_video_stream_url(watch_url):
    write_log(f"Krmzy resolving video stream: {watch_url}")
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
                    write_log(f"Krmzy nested iframe found: {inner_src}")
                    resolved_inner = LiteUrlParser(session=session).resolve(inner_src)
                    if resolved_inner:
                        return resolved_inner

    except Exception as e:
        write_log(f"Krmzy get_video_stream_url error: {e}")

    return None


def get_direct_file_url(download_url):
    return get_video_stream_url(download_url)


def search(query):
    write_log(f"Krmzy searching: {query}")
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

        for art in soup.find_all("article"):
            a_tag = art.find("a", href=True)
            if not a_tag:
                continue

            href = _normalize_url(a_tag["href"])
            if not href or href in seen_urls:
                continue
            seen_urls.add(href)

            raw_title = ""
            title_div = art.find(class_="title")
            if title_div:
                raw_title = title_div.get_text(" ", strip=True)
            if not raw_title:
                raw_title = a_tag.get("title") or a_tag.get_text(" ", strip=True)
            clean_t = clean_title(raw_title)

            poster = _extract_poster(art)
            item_type = "series" if "/series/" in href else "episode"

            results.append({
                "title": clean_t,
                "url": href,
                "poster": poster,
                "backdrop": poster,
                "type": item_type,
            })

    except Exception as e:
        write_log(f"Krmzy search error: {e}")

    return results

