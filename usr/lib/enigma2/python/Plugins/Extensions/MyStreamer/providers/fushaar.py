import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://fussshaar.quest"

session = requests.Session()
adapter = requests.adapters.HTTPAdapter(
    pool_connections=10, pool_maxsize=10, max_retries=3)
session.mount("http://", adapter)
session.mount("https://", adapter)


def get_headers():
    return {
        "User-Agent": get_current_user_agent(),
        "Referer": f"{BASE_URL}/",
    }


def _absolute_url(url):
    if not url:
        return ""
    if url.startswith("//"):
        return "https:" + url
    return urllib.parse.urljoin(f"{BASE_URL}/", url)


def clean_title(title):
    if not title:
        return ""
    return re.sub(r"\s+", " ", title).strip()


CATEGORIES = [
    {
        "title": "أحدث الأفلام (Latest Movies)",
        "url": f"{BASE_URL}/movies.php",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أحدث المسلسلات (Latest Series)",
        "url": f"{BASE_URL}/all-series.php",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "أحدث الحلقات (Latest Episodes)",
        "url": f"{BASE_URL}/episodes.php",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "الجديد (New Videos)",
        "url": f"{BASE_URL}/newvideos.php",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "الأكثر مشاهدة (Top Videos)",
        "url": f"{BASE_URL}/topvideos.php",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام أجنبي (Foreign Movies)",
        "url": f"{BASE_URL}/category.php?cat=foreign-films",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام عربي (Arabic Movies)",
        "url": f"{BASE_URL}/category.php?cat=arabic-movies",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام هندي (Indian Movies)",
        "url": f"{BASE_URL}/category.php?cat=indian-movies",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام تركي (Turkish Movies)",
        "url": f"{BASE_URL}/category.php?cat=turkish-movies",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام أنمي وكرتون (Anime Movies)",
        "url": f"{BASE_URL}/category.php?cat=anime-and-cartoon-movies",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام مدبلجة (Dubbed Movies)",
        "url": f"{BASE_URL}/category.php?cat=aflam-mudablaja",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "مسلسلات عربية (Arabic Series)",
        "url": f"{BASE_URL}/category.php?cat=moslslat-arbyaa",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات تركية (Turkish Series)",
        "url": f"{BASE_URL}/category.php?cat=turkish-series",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات أجنبية (Foreign Series)",
        "url": f"{BASE_URL}/category.php?cat=foreign-series",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات كورية (Korean Series)",
        "url": f"{BASE_URL}/category.php?cat=korean-series",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات هندية (Indian Series)",
        "url": f"{BASE_URL}/category.php?cat=indian-series",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات أنمي وكرتون (Anime Series)",
        "url": f"{BASE_URL}/category.php?cat=anime-and-cartoon-series",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات قصيرة (Mini Series)",
        "url": f"{BASE_URL}/category.php?cat=muslsalat-kaseerah",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "برامج تلفزيونية (TV Shows)",
        "url": f"{BASE_URL}/category.php?cat=tv-shows",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
]


def get_categories():
    return CATEGORIES


def _extract_item_card(card, category_url=""):
    try:
        a_tag = card.find("a", href=lambda h: h and "watch.php" in h)
        if not a_tag:
            a_tag = card.find("a", href=True)
        if not a_tag or not a_tag.get("href"):
            return None

        href = _absolute_url(a_tag["href"])
        if not href or "watch.php" not in href:
            return None

        # Title
        title = a_tag.get("title", "").strip()
        if not title:
            h3 = card.find("h3")
            if h3:
                title = h3.get_text(strip=True)
        if not title:
            img = card.find("img")
            if img:
                title = img.get("alt", "").strip()
        title = clean_title(title)
        if not title:
            return None

        # Poster
        poster = ""
        img = card.find("img")
        if img:
            poster = img.get("data-src") or img.get("src") or ""
        if not poster:
            style = card.get("style", "")
            m_bg = re.search(r'background-image:\s*url\([\'"]?([^\'")]+)', style)
            if m_bg:
                poster = m_bg.group(1)
        poster = _absolute_url(poster)

        # Quality
        quality = "HD"
        ribon = card.select_one(".ribon .hot, .pm-video-labels .hot")
        if ribon:
            q_txt = ribon.get_text(strip=True)
            if q_txt:
                quality = q_txt
        if quality == "HD":
            q_match = re.search(r"\b(1080p|720p|480p|2160p|4K|BluRay|WEB-DL|HDTC|CAM)\b", title, re.I)
            if q_match:
                quality = q_match.group(1).upper()

        # Year
        year_match = re.search(r"\b(19\d{2}|20\d{2})\b", title)
        year = year_match.group(1) if year_match else ""

        # Determine item type
        if any(w in title for w in ("حلقة", "الحلقة")):
            item_type = "episode"
        elif any(w in title for w in ("مسلسل", "الموسم")):
            item_type = "series"
        elif any(w in title for w in ("فيلم", "مسرحية")):
            item_type = "movie"
        elif any(k in category_url for k in ("all-series", "episodes", "-series", "tv-shows", "anime")):
            item_type = "series"
        else:
            item_type = "movie"

        return {
            "title": title,
            "url": href,
            "poster": poster,
            "backdrop": poster,
            "type": item_type,
            "year": year,
            "quality": quality,
            "rating": "N/A",
            "thumb_alt": title,
        }
    except Exception as e:
        write_log(f"Fushaar _extract_item_card error: {e}")
        return None


def get_items_list(category_url):
    items = []
    try:
        write_log(f"Fushaar fetching items: {category_url}")
        resp = session.get(category_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            write_log(f"Fushaar request failed status: {resp.status_code}")
            return items

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")

        cards = soup.select(".thumbnail, .block-post")
        seen_urls = set()

        for c in cards:
            item = _extract_item_card(c, category_url)
            if item and item["url"] not in seen_urls:
                seen_urls.add(item["url"])
                items.append(item)

        # Pagination
        pag = soup.find("ul", class_=lambda cls: cls and "pagination" in cls)
        if pag:
            lis = pag.find_all("li")
            if lis:
                first_li = lis[0]
                if "disabled" not in first_li.get("class", []):
                    a_prev = first_li.find("a", href=True)
                    if a_prev and a_prev["href"] and not a_prev["href"].startswith("#"):
                        prev_url = _absolute_url(a_prev["href"])
                        items.insert(0, {
                            "type": "pagination",
                            "direction": "prev",
                            "title": "« الصفحة السابقة",
                            "url": prev_url,
                        })

                last_li = lis[-1]
                if "disabled" not in last_li.get("class", []):
                    a_next = last_li.find("a", href=True)
                    if a_next and a_next["href"] and not a_next["href"].startswith("#"):
                        next_url = _absolute_url(a_next["href"])
                        items.append({
                            "type": "pagination",
                            "direction": "next",
                            "title": "الصفحة التالية »",
                            "url": next_url,
                        })

        write_log(f"Fushaar loaded {len(items)} items from {category_url}")
    except Exception as e:
        write_log(f"Fushaar get_items_list error: {e}")

    return items


def get_series_episodes(series_url):
    episodes = []
    try:
        write_log(f"Fushaar fetching series episodes: {series_url}")
        resp = session.get(series_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            return episodes

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")

        poster = ""
        og_img = soup.find("meta", property="og:image")
        if og_img and og_img.get("content"):
            poster = _absolute_url(og_img["content"])

        tabs = soup.select(".tablinks")
        tabcontents = soup.select(".tabcontent")

        if tabcontents:
            for idx, tc in enumerate(tabcontents):
                season_name = tabs[idx].get_text(strip=True) if idx < len(tabs) else f"الموسم {idx + 1}"
                tc_episodes = []
                for a in tc.find_all("a", href=True):
                    href = a["href"]
                    if "watch.php" not in href:
                        continue
                    ep_title = a.get("title", "").strip() or a.get_text(strip=True)
                    ep_title = clean_title(ep_title)
                    if len(tabcontents) > 1 and season_name not in ep_title:
                        display_title = f"{season_name} - {ep_title}"
                    else:
                        display_title = ep_title

                    tc_episodes.append({
                        "title": display_title,
                        "url": _absolute_url(href),
                        "poster": poster,
                        "backdrop": poster,
                        "type": "episode",
                    })

                # If episodes are listed descending (e.g. Ep 8 to Ep 1), reverse to Ep 1 -> Ep 8
                if len(tc_episodes) > 1:
                    m1 = re.search(r"(\d+)", tc_episodes[0]["title"])
                    m2 = re.search(r"(\d+)", tc_episodes[-1]["title"])
                    if m1 and m2 and int(m1.group(1)) > int(m2.group(1)):
                        tc_episodes.reverse()

                episodes.extend(tc_episodes)
        else:
            # Fallback: search for episode links in page
            seen = set()
            for a in soup.find_all("a", href=lambda h: h and "watch.php" in h):
                href = _absolute_url(a["href"])
                t = a.get("title", "").strip() or a.get_text(strip=True)
                t = clean_title(t)
                if any(w in t for w in ("حلقة", "الحلقة")) and href not in seen:
                    seen.add(href)
                    episodes.append({
                        "title": t,
                        "url": href,
                        "poster": poster,
                        "backdrop": poster,
                        "type": "episode",
                    })

        write_log(f"Fushaar loaded {len(episodes)} episodes from {series_url}")
    except Exception as e:
        write_log(f"Fushaar get_series_episodes error: {e}")

    return episodes


def _server_rank(opt):
    """Sort priority: fast direct streaming HLS hosts first."""
    name = (opt.get("quality") or "").lower()
    url = (opt.get("watch_url") or "").lower()
    if "vidara" in name or "vidara" in url:
        return 0
    if "savefiles" in name or "savefiles" in url:
        return 1
    if "uqload" in name or "uqload" in url:
        return 2
    if "streamruby" in name or "streamruby" in url:
        return 3
    if "voe" in name or "voe" in url:
        return 4
    if "mxdrop" in name or "mxdrop" in url:
        return 5
    if "luluvid" in name or "luluvid" in url:
        return 6
    if "hglink" in name or "hglink" in url:
        return 7
    return 20


def get_movie_details(movie_url):
    details = {
        "title": "",
        "poster": "",
        "backdrop": "",
        "rating": "N/A",
        "year": "",
        "quality": "HD",
        "meta": "",
        "plot": "",
        "options": [],
    }

    try:
        write_log(f"Fushaar fetching details: {movie_url}")
        resp = session.get(movie_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            return details

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")

        # Title
        h1 = soup.find("h1")
        title = h1.get_text(strip=True) if h1 else ""
        if not title and soup.title:
            title = soup.title.get_text(strip=True)
        title = clean_title(title)
        details["title"] = title

        # Poster & Backdrop
        poster = ""
        og_img = soup.find("meta", property="og:image")
        if og_img and og_img.get("content"):
            poster = og_img["content"]
        if not poster:
            img = soup.select_one(".thumbnail img, .pm-video-thumb img, .video-bibplayer-poster")
            if img:
                poster = img.get("data-src") or img.get("src") or ""
        if poster:
            poster = _absolute_url(poster)
            details["poster"] = poster
            details["backdrop"] = poster

        # Year
        year_match = re.search(r"\b(19\d{2}|20\d{2})\b", title)
        year = year_match.group(1) if year_match else ""
        details["year"] = year

        # Quality
        q_match = re.search(r"\b(1080p|720p|480p|2160p|4K|BluRay|WEB-DL|HDTC|CAM)\b", title, re.I)
        quality = q_match.group(1).upper() if q_match else "HD"
        details["quality"] = quality

        # Plot / Overview
        plot = ""
        meta_desc = soup.find("meta", attrs={"name": "description"})
        if meta_desc and meta_desc.get("content"):
            plot = meta_desc["content"].strip()
        if not plot:
            desc_elem = soup.select_one(".pm-video-description")
            if desc_elem:
                plot = desc_elem.get_text(separator=" ", strip=True)
                plot = re.sub(r"أضيف .*? بواسطة.*?", "", plot)
                plot = re.sub(r"الاقسام.*", "", plot)
                plot = plot.strip()
        details["plot"] = clean_title(plot)

        # Meta tags / Genres
        genres = []
        for g_a in soup.find_all("a", href=lambda h: h and "category.php?cat=" in h):
            gt = g_a.get_text(strip=True)
            if gt and gt not in genres and "اون لاين" not in gt:
                genres.append(gt)

        meta_parts = []
        if year:
            meta_parts.append(year)
        if quality:
            meta_parts.append(quality)
        if genres:
            meta_parts.append(" | ".join(genres[:3]))
        details["meta"] = " • ".join(meta_parts)

        # Extract VID
        vid = ""
        m_vid = re.search(r"[?&]vid=([a-zA-Z0-9]+)", movie_url)
        if m_vid:
            vid = m_vid.group(1)

        seen_links = set()

        if vid:
            # 1. Check play.php for direct embed player iframe
            try:
                play_url = f"{BASE_URL}/play.php?vid={vid}"
                p_resp = session.get(play_url, headers=get_headers(), timeout=10)
                if p_resp.status_code == 200:
                    p_soup = BeautifulSoup(p_resp.content, "html.parser")
                    ifr = p_soup.find("iframe")
                    if ifr and ifr.get("src"):
                        ifr_src = ifr["src"].strip()
                        if ifr_src.startswith("http") and ifr_src not in seen_links:
                            seen_links.add(ifr_src)
                            srv = urllib.parse.urlparse(ifr_src).netloc.split(".")[0].capitalize()
                            details["options"].append({
                                "quality": f"[HD] {srv} (Direct Player)",
                                "watch_url": ifr_src,
                                "download_url": ifr_src,
                                "size": srv,
                            })
            except Exception as pe:
                write_log(f"Fushaar play.php parse error: {pe}")

            # 2. Check downloads.php for multi-server list
            try:
                dl_page_url = f"{BASE_URL}/downloads.php?vid={vid}"
                write_log(f"Fushaar fetching downloads page: {dl_page_url}")
                dl_resp = session.get(dl_page_url, headers=get_headers(), timeout=12)
                if dl_resp.status_code == 200:
                    dl_resp.encoding = "utf-8"
                    dl_soup = BeautifulSoup(dl_resp.content, "html.parser")

                    for li in dl_soup.select("ul.downloadlist li"):
                        a_link = li.find("a", href=True)
                        if not a_link:
                            continue
                        raw_href = a_link["href"].strip()
                        if not raw_href.startswith("http") or "fussshaar.rest" in raw_href:
                            continue

                        str_tag = li.find("strong")
                        srv_name = str_tag.get_text(strip=True) if str_tag else a_link.get_text(strip=True)
                        if not srv_name:
                            srv_name = urllib.parse.urlparse(raw_href).netloc

                        if raw_href in seen_links:
                            continue
                        seen_links.add(raw_href)

                        can_stream = any(h in raw_href.lower() for h in (
                            "vidara", "savefiles", "uqload", "streamruby", "voe", "mxdrop"
                        ))

                        label = f"[HD] {srv_name}"
                        details["options"].append({
                            "quality": label,
                            "watch_url": raw_href if can_stream else raw_href,
                            "download_url": raw_href,
                            "size": srv_name,
                        })
            except Exception as de:
                write_log(f"Fushaar downloads.php parse error: {de}")

            # Sort options with streamable servers at the top
            details["options"].sort(key=_server_rank)

        write_log(f"Fushaar loaded {len(details['options'])} servers for {title}")
    except Exception as e:
        write_log(f"Fushaar get_movie_details error: {e}")

    return details


def get_video_stream_url(watch_page_url):
    try:
        write_log(f"Fushaar resolving stream link: {watch_page_url}")
        parser = LiteUrlParser(session=session)
        resolved = parser.resolve(watch_page_url)
        if resolved:
            s_url = resolved.get("stream_url") if isinstance(resolved, dict) else resolved
            write_log(f"Fushaar stream link successfully resolved: {s_url}")
            return resolved
        else:
            write_log(f"Fushaar stream link resolution FAILED: {watch_page_url}")
    except Exception as e:
        write_log(f"Fushaar get_video_stream_url error: {e} for {watch_page_url}")
    return watch_page_url


def get_direct_file_url(download_page_url):
    try:
        write_log(f"Fushaar resolving download link: {download_page_url}")
        parser = LiteUrlParser(session=session)
        resolved = parser.resolve(download_page_url)
        if resolved and isinstance(resolved, dict):
            direct = resolved.get("stream_url", download_page_url)
            write_log(f"Fushaar download link successfully resolved: {direct}")
            return direct
        else:
            write_log(f"Fushaar direct download link returned as-is: {download_page_url}")
    except Exception as e:
        write_log(f"Fushaar get_direct_file_url error: {e} for {download_page_url}")
    return download_page_url


def search(query):
    items = []
    try:
        write_log(f"Fushaar searching for: {query}")
        search_url = f"{BASE_URL}/search.php?keywords={urllib.parse.quote(query)}"
        items = get_items_list(search_url)
    except Exception as e:
        write_log(f"Fushaar search error: {e}")
    return items

