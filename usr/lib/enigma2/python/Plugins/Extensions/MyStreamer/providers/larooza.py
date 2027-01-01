import re
import urllib.parse
from bs4 import BeautifulSoup
import requests
import urllib3

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

# Suppress insecure SSL warnings for custom domains
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

BASE_URL = "https://laroza-tv.quest"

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
    return {
        "User-Agent": get_current_user_agent(),
        "Referer": referer or f"{BASE_URL}/",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "ar,en-US;q=0.7,en;q=0.3",
    }


def _normalize_url(url, base=BASE_URL):
    if not url:
        return ""
    u = str(url).strip()
    if u.startswith("//"):
        return "https:" + u
    if not u.startswith("http://") and not u.startswith("https://"):
        base_str = str(base or BASE_URL).strip()
        if not base_str.endswith("/") and not re.search(r"\.[a-zA-Z0-9]+($|\?)", urllib.parse.urlparse(base_str).path):
            base_str += "/"
        return urllib.parse.urljoin(base_str, u)
    return u


def _request_get(url, referer=None, timeout=12, _depth=0):
    global BASE_URL
    norm_url = _normalize_url(url)
    try:
        resp = session.get(norm_url, headers=get_headers(
            referer=referer), timeout=timeout)
        if resp.status_code == 200:
            # Update active BASE_URL if redirected to a newer domain
            if resp.url and resp.url.startswith(("http://", "https://")):
                live_origin = _get_origin(resp.url)
                if live_origin and "laro" in live_origin.lower() and live_origin != BASE_URL:
                    BASE_URL = live_origin
            # Follow HTML <META HTTP-EQUIV="Refresh" CONTENT="0;URL=..."> redirects
            if _depth < 4 and len(resp.text) < 2048 and "http-equiv" in resp.text.lower():
                m_ref = re.search(
                    r'http-equiv=["\']?refresh["\']?[^>]*content=["\'][^"\']*url=([^"\'>\s]+)',
                    resp.text,
                    re.I,
                )
                if m_ref:
                    target_url = _normalize_url(m_ref.group(1), resp.url or norm_url)
                    if target_url and target_url != norm_url:
                        write_log(f"Larooza following meta refresh: {norm_url} -> {target_url}")
                        return _request_get(target_url, referer=norm_url, timeout=timeout, _depth=_depth + 1)
            return resp
        write_log(
            f"Larooza _request_get status {resp.status_code} for {norm_url}")
    except Exception as e:
        write_log(f"Larooza _request_get error on {norm_url}: {e}")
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
    """Return categorized navigation for Larooza."""
    write_log("Larooza fetching categories")
    return [
        # Latest
        {
            "title": "أحدث الحلقات المضافة (Latest Episodes)",
            "url": f"{BASE_URL}/newvideos.php",
            "icon": "cat_mix.png",
        },
        {
            "title": "أحدث الأفلام المضافة (Latest Movies)",
            "url": f"{BASE_URL}/newvideos1.php",
            "icon": "cat_movies.png",
        },
        # Series
        {
            "title": "جميع المسلسلات (All Series)",
            "url": f"{BASE_URL}/moslslat4.php",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "مسلسلات رمضان 2026 (Ramadan 2026)",
            "url": f"{BASE_URL}/category.php?cat=ramadan-2026",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "مسلسلات عربية (Arabic Series)",
            "url": f"{BASE_URL}/category.php?cat=arabic-series46",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "مسلسلات تركية (Turkish Series)",
            "url": f"{BASE_URL}/category.php?cat=turkish-3isk-seriess48",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "مسلسلات أجنبية (Foreign Series)",
            "url": f"{BASE_URL}/category.php?cat=english-series10",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "مسلسلات هندية (Indian Series)",
            "url": f"{BASE_URL}/category.php?cat=11indian-series",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "مسلسلات آسيوية (Asian Series)",
            "url": f"{BASE_URL}/category.php?cat=6-asya",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "مسلسلات أنمي وكرتون (Anime Series)",
            "url": f"{BASE_URL}/category.php?cat=6-anime-series",
            "icon": "cat_anime.png",
        },
        {
            "title": "برامج تلفزيونية (TV Programs)",
            "url": f"{BASE_URL}/category.php?cat=tv-programs12",
            "icon": "cat_tvshow.png",
        },
        {
            "title": "مسرحيات (Plays)",
            "url": f"{BASE_URL}/category.php?cat=masrh-5",
            "icon": "cat_movies.png",
        },
        # Movies
        {
            "title": "جميع الأفلام (All Movies)",
            "url": f"{BASE_URL}/category.php?cat=all_movies_13",
            "icon": "cat_movies.png",
        },
        {
            "title": "أفلام عربي (Arabic Movies)",
            "url": f"{BASE_URL}/category.php?cat=arabic-movies35",
            "icon": "cat_movies.png",
        },
        {
            "title": "أفلام أجنبية (Foreign Movies)",
            "url": f"{BASE_URL}/category.php?cat=all_movies_13",
            "icon": "cat_movies.png",
        },
        {
            "title": "أفلام هندية (Indian Movies)",
            "url": f"{BASE_URL}/category.php?cat=indian-movies9",
            "icon": "cat_movies.png",
        },
        {
            "title": "أفلام آسيوية (Asian Movies)",
            "url": f"{BASE_URL}/category.php?cat=6-asian-movies",
            "icon": "cat_movies.png",
        },
        {
            "title": "أفلام أنمي (Anime Movies)",
            "url": f"{BASE_URL}/category.php?cat=anime-movies-7",
            "icon": "cat_anime.png",
        },
        {
            "title": "أفلام مدبلجة (Dubbed Movies)",
            "url": f"{BASE_URL}/category.php?cat=7-aflammdblgh",
            "icon": "cat_movies.png",
        },
        {
            "title": "أفلام تركية (Turkish Movies)",
            "url": f"{BASE_URL}/category.php?cat=8-aflam3isk",
            "icon": "cat_movies.png",
        },
    ]


def _extract_year_and_quality(title):
    year = ""
    quality = "HD"
    if not title:
        return year, quality

    m_year = re.search(r"\b(19\d{2}|20\d{2})\b", title)
    if m_year:
        year = m_year.group(1)

    m_qual = re.search(
        r"\b(1080p|720p|480p|4k|2160p|bluray|web-dl|webrip|hdrip|fhd|hd)\b",
        title,
        re.I
    )
    if m_qual:
        quality = m_qual.group(1).upper()

    return year, quality


def get_items_list(category_url):
    """Parse list of movies/series from category or listing page."""
    write_log(f"Larooza fetching items: {category_url}")
    items = []

    resp = _request_get(category_url)
    if not resp:
        return items

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        seen_urls = set()

        page_base = resp.url or category_url
        page_origin = _get_origin(page_base)

        # Case 1: moslslat4.php (Series Cards: view-serie1.php?ser=...)
        if "moslslat" in category_url:
            for a in soup.find_all("a", href=True):
                href = a["href"]
                if "view-serie" in href or "ser=" in href:
                    full_url = _normalize_url(href, page_origin)
                    if full_url in seen_urls:
                        continue
                    seen_urls.add(full_url)

                    # Look for title
                    title = clean_title(a.get("title") or a.get_text(strip=True))
                    # Check parent for image or text
                    parent = a.find_parent(["div", "li"])
                    if parent and not title:
                        title_el = parent.find(["h2", "h3", "h4", "span", "p"])
                        if title_el:
                            title = clean_title(title_el.get_text(strip=True))

                    img = a.find("img") or (parent.find("img") if parent else None)
                    poster = ""
                    if img:
                        poster = _normalize_url(
                            img.get("data-original-thumbnail") or
                            img.get("data-echo") or
                            img.get("data-src") or
                            img.get("src") or "",
                            page_origin,
                        )

                    year, quality = _extract_year_and_quality(title)
                    items.append({
                        "title": title or "مسلسل",
                        "original_title": title or "مسلسل",
                        "url": full_url,
                        "poster": poster,
                        "backdrop": poster,
                        "year": year,
                        "quality": quality,
                        "rating": "HD",
                        "type": "series",
                    })

        # Case 2: Standard video.php thumbnail containers
        thumbnails = soup.find_all(class_="thumbnail")
        if not thumbnails:
            thumbnails = soup.find_all(class_="pm-video-thumb")

        for thumb in thumbnails:
            a_tag = thumb.find("a", href=True)
            if not a_tag:
                continue

            href = a_tag["href"]
            if not href or href == "#" or "javascript:" in href:
                continue

            full_url = _normalize_url(href, page_origin)
            if full_url in seen_urls:
                continue
            seen_urls.add(full_url)

            # Title
            caption = thumb.find(class_="caption")
            title_a = caption.find("a") if caption else None
            title = ""
            if title_a:
                title = clean_title(title_a.get("title") or title_a.get_text(strip=True))
            if not title:
                title = clean_title(a_tag.get("title") or a_tag.get_text(strip=True))

            # Poster
            img = thumb.find("img")
            poster = ""
            if img:
                poster = _normalize_url(
                    img.get("data-original-thumbnail") or
                    img.get("data-echo") or
                    img.get("data-src") or
                    img.get("src") or "",
                    page_origin,
                )

            # Duration badge
            dur_tag = thumb.find(class_="pm-video-attr") or thumb.find(class_="pm-label-duration")
            duration = dur_tag.get_text(strip=True) if dur_tag else ""

            # Check if series or movie
            is_series = (
                "view-serie" in full_url or
                any(kw in title for kw in ["مسلسل", "حلقة", "موسم", "الحلقة"]) or
                any(kw in category_url for kw in ["moslslat", "series", "ramadan", "asya", "anime-series", "tv-programs"])
            )
            item_type = "series" if is_series else "movie"

            year, quality = _extract_year_and_quality(title)

            items.append({
                "title": title or "فيديو لاروزا",
                "original_title": title or "Larooza Video",
                "url": full_url,
                "poster": poster,
                "backdrop": poster,
                "year": year,
                "duration": duration,
                "quality": quality,
                "rating": "HD",
                "type": item_type,
            })

        # Pagination
        pag = soup.find(class_=lambda c: c and "pagination" in c.lower())
        if pag:
            for p_a in pag.find_all("a", href=True):
                p_txt = p_a.get_text(strip=True)
                p_href = p_a["href"]
                if p_href == "#" or "javascript:" in p_href:
                    continue
                if p_txt in [">>", "»", "التالي", "next"] or "rel=\"next\"" in str(p_a):
                    next_url = urllib.parse.urljoin(page_base, p_href)
                    items.append({
                        "title": "الصفحة التالية",
                        "url": next_url,
                        "type": "pagination",
                        "direction": "next",
                    })
                    break

    except Exception as e:
        write_log(f"Larooza get_items_list error: {e}")

    write_log(f"Larooza loaded {len(items)} items from {category_url}")
    return items


def _extract_ep_num(title):
    if not title:
        return 9999
    m = re.search(r"الحلقة\s*(\d+)", title)
    if m:
        return int(m.group(1))
    m2 = re.search(r"(\d+)\s*حلقة", title)
    if m2:
        return int(m2.group(1))
    m3 = re.search(r"\b(\d+)\b", title)
    if m3:
        return int(m3.group(1))
    return 9999


def get_series_episodes(series_url):
    """Extract episodes for a given series URL or episode URL."""
    write_log(f"Larooza fetching series episodes: {series_url}")
    episodes = []

    resp = _request_get(series_url)
    if not resp:
        return episodes

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        page_origin = _get_origin(resp.url or series_url)

        # If passed an episode URL (video.php), check if there is a parent series link in .lr-info-value
        if "video.php" in series_url:
            ser_a = None
            for info_val in soup.find_all(class_="lr-info-value"):
                cand = info_val.find("a", href=lambda h: h and ("view-serie" in h or "ser=" in h))
                if cand:
                    ser_a = cand
                    break
            if ser_a:
                ser_url = _normalize_url(ser_a["href"], page_origin)
                write_log(f"Larooza following parent series link: {ser_url}")
                return get_series_episodes(ser_url)

        # Plot
        desc_el = (
            soup.find(id="video-description") or
            soup.find(class_="description") or
            soup.find("meta", property="og:description")
        )
        series_plot = ""
        if desc_el:
            series_plot = desc_el.get("content") if desc_el.name == "meta" else desc_el.get_text(strip=True)

        # Poster
        og_img = soup.find("meta", property="og:image")
        series_poster = _normalize_url(og_img["content"], page_origin) if og_img and og_img.get("content") else ""

        seen_urls = set()
        raw_episodes = []

        # 1. Series page episode cards (div.ls-grid article.ls-card)
        ls_grid = soup.find(class_="ls-grid")
        if ls_grid:
            for card in ls_grid.find_all(["article", "div"], class_="ls-card"):
                a = card.find("a", href=True)
                if not a or "video.php?vid=" not in a["href"]:
                    continue
                full_url = _normalize_url(a["href"], page_origin)
                if full_url in seen_urls:
                    continue
                seen_urls.add(full_url)

                title_p = card.find(class_="ls-card-title")
                title = clean_title(
                    a.get("title") or
                    (title_p.get_text(strip=True) if title_p else "") or
                    a.get_text(strip=True)
                )
                if not title:
                    continue

                img = card.find("img")
                ep_poster = ""
                if img:
                    ep_poster = _normalize_url(
                        img.get("data-original-thumbnail") or
                        img.get("data-echo") or
                        img.get("data-src") or
                        img.get("src") or "",
                        page_origin,
                    )
                if not ep_poster:
                    ep_poster = series_poster

                ep_num_attr = card.get("data-episode")
                ep_num = int(ep_num_attr) if (ep_num_attr and str(ep_num_attr).isdigit()) else _extract_ep_num(title)

                raw_episodes.append({
                    "title": title,
                    "url": full_url,
                    "poster": ep_poster,
                    "backdrop": ep_poster,
                    "plot": series_plot,
                    "ep_num": ep_num,
                })

        # 2. Episode page sidebar list (div.SeasonsEpisodesMain / div.SeasonsEpisodes)
        if not raw_episodes:
            se_container = soup.find(class_="SeasonsEpisodesMain") or soup.find(class_="SeasonsEpisodes")
            if se_container:
                for a in se_container.find_all("a", href=True):
                    if "video.php?vid=" not in a["href"]:
                        continue
                    full_url = _normalize_url(a["href"], page_origin)
                    if full_url in seen_urls:
                        continue
                    seen_urls.add(full_url)

                    title = clean_title(a.get("title") or a.get_text(strip=True))
                    if not title:
                        continue

                    em = a.find("em")
                    em_txt = em.get_text(strip=True) if em else ""
                    ep_num = int(em_txt) if em_txt.isdigit() else _extract_ep_num(title)

                    raw_episodes.append({
                        "title": title,
                        "url": full_url,
                        "poster": series_poster,
                        "backdrop": series_poster,
                        "plot": series_plot,
                        "ep_num": ep_num,
                    })

        # Sort episodes ascending by episode number
        raw_episodes.sort(key=lambda ep: ep.get("ep_num", 9999))

        for idx, ep in enumerate(raw_episodes, start=1):
            ep_num = ep.get("ep_num", 9999)
            if ep_num == 9999:
                ep_num = idx
            episodes.append({
                "title": ep["title"],
                "url": ep["url"],
                "poster": ep["poster"],
                "backdrop": ep["backdrop"],
                "plot": ep["plot"],
                "season": 1,
                "episode": ep_num,
            })

    except Exception as e:
        write_log(f"Larooza get_series_episodes error: {e}")

    write_log(f"Larooza loaded {len(episodes)} episodes from {series_url}")
    return episodes


def _extract_host_name(url):
    if not url:
        return "Server"
    try:
        domain = urllib.parse.urlparse(url).netloc.replace("www.", "").lower()
        if "okhd" in domain:
            return "OKHD"
        if "film77" in domain:
            return "Film77"
        if "vidoba" in domain:
            return "Vidoba"
        if "mp4plus" in domain:
            return "MP4Plus"
        if "anafast" in domain:
            return "Anafast"
        if "vidspeed" in domain:
            return "VidSpeed"
        if "vidmoly" in domain:
            return "VidMoly"
        if "vidara" in domain:
            return "Vidara"
        if "upzur" in domain:
            return "Upzur"
        if "hgcloud" in domain:
            return "HGCloud"
        if "streamhls" in domain:
            return "StreamHLS"
        if "byse" in domain:
            return "Byse"
        if "mixdrop" in domain:
            return "Mixdrop"
        if "dsvplay" in domain:
            return "DsvPlay"
        if "voe" in domain:
            return "VOE"
        if "dood" in domain:
            return "DoodStream"
        parts = domain.split(".")
        if len(parts) >= 2:
            return parts[-2].capitalize()
        return domain.capitalize()
    except Exception:
        return "Server"


def get_movie_details(movie_url):
    """Fetch movie or episode details and streaming options."""
    details = {
        "title": "",
        "original_title": "",
        "url": movie_url,
        "poster": "",
        "backdrop": "",
        "plot": "",
        "rating": "HD",
        "year": "",
        "quality": "HD",
        "options": [],
        "type": "movie",
    }

    try:
        write_log(f"Larooza fetching movie details: {movie_url}")

        # Extract vid from URL
        m_vid = re.search(r"vid=([a-zA-Z0-9]+)", movie_url)
        vid = m_vid.group(1) if m_vid else ""

        # Fetch video page for metadata
        resp_video = _request_get(movie_url)
        page_origin = _get_origin((resp_video.url if resp_video else "") or movie_url)
        play_url = f"{page_origin}/play.php?vid={vid}" if vid else movie_url
        if resp_video:
            soup_video = BeautifulSoup(resp_video.text, "html.parser")

            # Title
            h1 = soup_video.find("h1")
            title = clean_title(h1.get_text(strip=True)) if h1 else ""
            if not title and soup_video.title:
                title = clean_title(soup_video.title.string.split("-")[0])
            details["title"] = title
            details["original_title"] = title

            # Poster
            og_img = soup_video.find("meta", property="og:image")
            if og_img and og_img.get("content"):
                details["poster"] = _normalize_url(og_img["content"])
                details["backdrop"] = details["poster"]
            else:
                img_thumb = soup_video.find(class_="pm-video-thumb")
                if img_thumb:
                    img = img_thumb.find("img")
                    if img:
                        details["poster"] = _normalize_url(
                            img.get("data-original-thumbnail") or
                            img.get("data-echo") or
                            img.get("src") or ""
                        )
                        details["backdrop"] = details["poster"]

            # Plot
            desc = (
                soup_video.find(id="video-description") or
                soup_video.find(class_="description") or
                soup_video.find("meta", property="og:description")
            )
            if desc:
                details["plot"] = desc.get("content") if desc.name == "meta" else desc.get_text(strip=True)

            year, quality = _extract_year_and_quality(title)
            details["year"] = year
            details["quality"] = quality

        # Fetch play page for watch servers
        resp_play = _request_get(play_url, referer=movie_url)
        options = []
        seen_watch_urls = set()

        if resp_play:
            soup_play = BeautifulSoup(resp_play.text, "html.parser")

            # 1. WatchList servers (ul.WatchList li[data-embed-url])
            wl = soup_play.find("ul", class_=lambda c: c and "watchlist" in c.lower())
            if wl:
                for li in wl.find_all("li"):
                    embed_url = li.get("data-embed-url")
                    if not embed_url or embed_url in seen_watch_urls:
                        continue
                    seen_watch_urls.add(embed_url)

                    s_text = clean_title(li.get_text(strip=True)) or "سيرفر"
                    host_name = _extract_host_name(embed_url)

                    options.append({
                        "title": f"[مشاهدة] - {host_name} ({s_text})",
                        "action": "watch",
                        "watch_url": embed_url,
                        "server": host_name,
                        "host": host_name,
                        "server_name": s_text,
                        "quality": details["quality"] or "HD",
                        "size": "",
                    })

            # 2. Check direct iframes on play page
            for ifr in soup_play.find_all("iframe", src=True):
                ifr_src = _normalize_url(ifr["src"])
                if ifr_src not in seen_watch_urls and not any(k in ifr_src for k in ["facebook", "twitter", "ads"]):
                    seen_watch_urls.add(ifr_src)
                    host_name = _extract_host_name(ifr_src)
                    options.append({
                        "title": f"[مشاهدة] - {host_name} (سيرفر مباشر)",
                        "action": "watch",
                        "watch_url": ifr_src,
                        "server": host_name,
                        "host": host_name,
                        "server_name": host_name,
                        "quality": "HD",
                        "size": "",
                    })

        details["options"] = options

    except Exception as e:
        write_log(f"Larooza get_movie_details error: {e}")

    write_log(f"Larooza loaded {len(details['options'])} options for: {details['title']}")
    return details


def get_video_stream_url(watch_url):
    """Resolve streaming URL via LiteUrlParser."""
    write_log(f"Larooza resolving stream URL: {watch_url}")
    if not watch_url:
        return None

    try:
        parser = LiteUrlParser(session=session)
        res = parser.resolve(watch_url, referer=f"{BASE_URL}/")
        if res:
            return res

        if ".m3u8" in watch_url.lower() or ".mp4" in watch_url.lower():
            return {
                "type": "hls" if ".m3u8" in watch_url.lower() else "mp4",
                "stream_url": watch_url,
                "referer": f"{BASE_URL}/",
                "user_agent": get_current_user_agent(),
            }
    except Exception as e:
        write_log(f"Larooza get_video_stream_url error: {e}")

    return {
        "type": "hls" if ".m3u8" in watch_url.lower() else "mp4",
        "stream_url": watch_url,
        "referer": f"{BASE_URL}/",
        "user_agent": get_current_user_agent(),
    }


def get_direct_file_url(download_url):
    return get_video_stream_url(download_url)


def get_search_url(query):
    if not query:
        return ""
    return f"{BASE_URL}/search.php?keywords={urllib.parse.quote(str(query).strip())}"


def search(query):
    """Search Larooza for movies and series."""
    write_log(f"Larooza searching for: {query}")
    if not query:
        return []

    return get_items_list(get_search_url(query))

