import base64
import json
import re
import urllib.parse
import bs4
import requests

from ..config import get_current_user_agent, write_log
from .base import ItemList
from .urlparser import LiteUrlParser

BASE_URL = "https://egybesttv.net"

session = requests.Session()
adapter = requests.adapters.HTTPAdapter(pool_connections=10, pool_maxsize=10, max_retries=3)
session.mount("http://", adapter)
session.mount("https://", adapter)


def get_headers():
    return {
        "User-Agent": get_current_user_agent(),
        "Referer": f"{BASE_URL}/",
    }


def _absolute_url(url):
    return urllib.parse.urljoin(f"{BASE_URL}/", url or "")


CATEGORIES = [
    # Movies
    {
        "title": "أحدث الأفلام (Latest Movies)",
        "url": f"{BASE_URL}/movies/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام أجنبية (Foreign Movies)",
        "url": f"{BASE_URL}/category/movies/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%ac%d9%86%d8%a8%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام آسيوية (Asian Movies)",
        "url": f"{BASE_URL}/category/movies/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%33%d9%8a%d9%88%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام هندية (Indian Movies)",
        "url": f"{BASE_URL}/category/movies/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d9%87%d9%86%d8%af%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام تركية (Turkish Movies)",
        "url": f"{BASE_URL}/category/movies/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%aa%d8%b1%d9%83%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام صينية (Chinese Movies)",
        "url": f"{BASE_URL}/category/movies/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%b5%d9%8a%d9%86%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام أنمي (Anime Movies)",
        "url": f"{BASE_URL}/category/anime/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d9%86%d9%85%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام كرتون (Cartoon Movies)",
        "url": f"{BASE_URL}/category/anime/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d9%83%d8%b1%d8%aa%d9%88%d9%86/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام مدبلجة (Dubbed Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d8%ac%d9%86%d8%a8%d9%8a%d8%a9-%d9%85%d8%af%d8%a8%d9%84%d8%ac%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام وثائقية (Documentary Movies)",
        "url": f"{BASE_URL}/category/movies/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d9%88%d8%ab%d8%a7%d8%a6%d9%82%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },

    # Series
    {
        "title": "أحدث الحلقات (Latest Episodes)",
        "url": f"{BASE_URL}/series/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات أجنبية (Foreign Series)",
        "url": f"{BASE_URL}/category/series/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a7%d8%ac%d9%86%d8%a8%d9%8a/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات آسيوية (Asian Series)",
        "url": f"{BASE_URL}/category/series/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a7%d8%33%d9%8a%d9%88%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات تركية (Turkish Series)",
        "url": f"{BASE_URL}/category/series/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%aa%d8%b1%d9%83%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات أنمي (Anime Series)",
        "url": f"{BASE_URL}/category/anime/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a7%d9%86%d9%85%d9%8a/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات كرتون (Cartoon Series)",
        "url": f"{BASE_URL}/category/anime/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d9%83%d8%b1%d8%aa%d9%88%d9%86/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات مدبلجة (Dubbed Series)",
        "url": f"{BASE_URL}/category/series/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a7%d8%ac%d9%86%d8%a8%d9%8a-%d9%85%d8%af%d8%a8%d9%84%d8%ac%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات لاتينية (Latin Series)",
        "url": f"{BASE_URL}/category/series/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d9%84%d8%a7%d8%aa%d9%8a%d9%86%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات وثائقية (Documentary Series)",
        "url": f"{BASE_URL}/category/series/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d9%88%d8%ab%d8%a7%d8%a6%d9%82%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },

    # Shows & TV
    {
        "title": "برامج تلفزيونية (TV Shows)",
        "url": f"{BASE_URL}/category/%d8%a8%d8%b1%d8%a7%d9%85%d8%ac-%d8%aa%d9%84%d9%81%d8%b2%d9%8a%d9%88%d9%86%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_tvshow_logo.png",
    },
    {
        "title": "عروض وحفلات (Shows & Concerts)",
        "url": f"{BASE_URL}/category/%d8%b9%d8%b1%d9%88%d8%b6-%d9%88%d8%ad%d9%81%d9%84%d8%a7%d8%aa/",
        "type": "movie",
        "logo": "cat_tvshow_logo.png",
    },
]


def get_categories():
    return CATEGORIES


def get_items_list(page_url):
    try:
        response = session.get(page_url, headers=get_headers(), timeout=12)
        response.encoding = "utf-8"
        soup = bs4.BeautifulSoup(response.text, "html.parser")

        items = []
        load_post = soup.find("div", id="loadPost")
        cards = load_post.find_all("a", class_="postBlockCol") if load_post else []
        if not cards and load_post:
            cards = load_post.find_all("a")

        for card in cards:
            raw_url = card.get("href", "").strip()
            if not raw_url:
                continue

            title_el = card.find("h3", class_="title")
            title = title_el.get_text(strip=True) if title_el else (card.get("title") or "").strip()

            img_el = card.find("img")
            poster = (img_el.get("data-src") or img_el.get("src")) if img_el else None
            thumb_alt = img_el.get("alt") if img_el else None

            rating_el = card.select_one(".rating i") or card.select_one(".r")
            rating = rating_el.get_text(strip=True) if rating_el else "N/A"

            year_match = re.search(r"\b(19\d{2}|20\d{2})\b", title)
            year = year_match.group(1) if year_match else "N/A"

            quality_match = re.search(
                r"\b(1080p|720p|480p|4K|2160p|WEB-DL|BluRay|HDTV|HD|CAM)\b",
                title,
                re.IGNORECASE,
            )
            quality = quality_match.group(1).upper() if quality_match else "N/A"

            is_series = ("/series/" in raw_url or "مسلسل" in title or "الحلقة" in title)
            content_type = "series" if is_series else "movie"

            items.append({
                "title": title,
                "url": _absolute_url(raw_url),
                "year": year,
                "quality": quality,
                "rating": rating,
                "type": content_type,
                "poster": poster,
                "thumb_alt": thumb_alt,
                "raw": card,
            })

        # Pagination
        pagination = {}
        nav_el = soup.find("div", class_="navigation")
        if nav_el:
            prev_tag = nav_el.find("a", class_="prev")
            next_tag = nav_el.find("a", class_="next")
            if prev_tag and prev_tag.get("href"):
                pagination["prev"] = _absolute_url(prev_tag["href"])
            if next_tag and next_tag.get("href"):
                pagination["next"] = _absolute_url(next_tag["href"])

        if pagination.get("prev"):
            items.insert(0, {
                "title": "Previous",
                "url": pagination["prev"],
                "type": "pagination",
                "direction": "prev",
            })
        if pagination.get("next"):
            items.append({
                "title": "Next",
                "url": pagination["next"],
                "type": "pagination",
                "direction": "next",
            })

        return ItemList(items, pagination)
    except Exception as error:
        write_log(f"EgyBest items list error: {error}")
        return ItemList([], {})


def get_series_episodes(series_url):
    try:
        response = session.get(series_url, headers=get_headers(), timeout=12)
        response.encoding = "utf-8"
        soup = bs4.BeautifulSoup(response.text, "html.parser")

        title_el = soup.select_one("table.postTable h1") or soup.find("h1")
        series_title = title_el.get_text(strip=True) if title_el else ""

        og_img = soup.select_one("meta[property='og:image']")
        poster_img = soup.select_one(".postImg img")
        series_poster = (poster_img.get("data-src") or poster_img.get("src")) if poster_img else None
        if not series_poster and og_img:
            series_poster = og_img.get("content")

        series_backdrop = og_img.get("content") if og_img else series_poster

        desc_el = soup.find("p", class_="description")
        series_plot = desc_el.get_text(strip=True) if desc_el else ""

        series_meta = " | ".join(
            f"{tds[0].get_text(strip=True)}: {tds[1].get_text(' ', strip=True)}"
            for tr in soup.select("table.postTable tr")
            for tds in [tr.find_all("td")]
            if len(tds) == 2
        )

        episodes = []
        all_ep_div = soup.find("div", class_="all-episodes")
        if all_ep_div:
            ep_links = all_ep_div.find_all("a", href=True)
            for a in ep_links:
                ep_text = a.get_text(strip=True)
                ep_url = _absolute_url(a["href"])
                episodes.append({
                    "title": ep_text,
                    "episode_title": ep_text,
                    "url": ep_url,
                    "type": "episode",
                    "poster": series_poster,
                    "series_title": series_title,
                    "series_poster": series_poster,
                    "series_backdrop": series_backdrop,
                    "series_meta": series_meta,
                    "series_plot": series_plot,
                })
        else:
            # If standalone episode page without all-episodes list
            episodes.append({
                "title": series_title,
                "episode_title": series_title,
                "url": series_url,
                "type": "episode",
                "poster": series_poster,
                "series_title": series_title,
                "series_poster": series_poster,
                "series_backdrop": series_backdrop,
                "series_meta": series_meta,
                "series_plot": series_plot,
            })

        # Reverse so episode 1 appears first
        return list(reversed(episodes))
    except Exception as error:
        write_log(f"EgyBest series episodes error: {error}")
        return []


def get_movie_details(movie_url):
    try:
        response = session.get(movie_url, headers=get_headers(), timeout=12)
        response.encoding = "utf-8"
        soup = bs4.BeautifulSoup(response.text, "html.parser")

        # Title
        h1 = soup.select_one("table.postTable h1") or soup.find("h1")
        title = h1.get_text(strip=True) if h1 else ""
        if not title:
            og_t = soup.select_one("meta[property='og:title']")
            title = og_t.get("content", "").strip() if og_t else "Movie"

        # Poster & Backdrop
        og_img = soup.select_one("meta[property='og:image']")
        poster_img = soup.select_one(".postImg img")
        poster = ""
        if poster_img:
            poster = poster_img.get("data-src") or poster_img.get("src") or ""
        if not poster and og_img:
            poster = og_img.get("content", "")

        backdrop = og_img.get("content") if og_img else poster
        if not backdrop:
            backdrop = poster

        # Metadata
        meta_parts = []
        table = soup.find("table", class_="postTable")
        if table:
            for tr in table.find_all("tr"):
                tds = tr.find_all("td")
                if len(tds) == 2:
                    k = tds[0].get_text(strip=True)
                    v = tds[1].get_text(" ", strip=True)
                    meta_parts.append(f"{k}: {v}")
        meta = " | ".join(meta_parts)

        # Plot
        desc_el = soup.find("p", class_="description")
        plot = desc_el.get_text(strip=True) if desc_el else ""

        # Watch Servers
        options = []
        watch_list = soup.find("ul", id="watch-servers-list")
        if watch_list:
            for li in watch_list.find_all("li"):
                onclick = li.get("onclick", "")
                m = re.search(r"loadIframe\s*\(\s*this\s*,\s*['\"]([^'\"]+)['\"]", onclick)
                server_name = li.get_text(strip=True) or "Server"
                if m:
                    site_watch_url = m.group(1)
                    direct_url = ""
                    parsed_q = urllib.parse.parse_qs(urllib.parse.urlparse(site_watch_url).query)
                    if "url" in parsed_q:
                        enc = parsed_q["url"][0]
                        try:
                            direct_url = base64.b64decode(urllib.parse.unquote(enc)).decode("utf-8")
                        except Exception:
                            direct_url = enc

                    options.append({
                        "quality": "HD",
                        "watch_url": direct_url or site_watch_url,
                        "download_url": None,
                        "size": server_name.title(),
                    })

        # Download Links
        dl_map = {}
        for script in soup.find_all("script"):
            text = script.string or script.text or ""
            m = re.search(r"downloadLinks\s*=\s*(\{.*?\});", text, re.DOTALL)
            if m:
                try:
                    dl_map = json.loads(m.group(1))
                except Exception:
                    pass
                break

        dl_section = soup.find("section", class_="downloads")
        if dl_section:
            for row in dl_section.find_all("div", class_="tr"):
                cols = row.find_all("div", recursive=False)
                if len(cols) >= 4:
                    num = cols[0].get_text(strip=True)
                    quality = cols[1].get_text(strip=True)
                    server_name = cols[2].get_text(strip=True)
                    btn = row.find("a", class_="download-btn")
                    data_id = btn.get("data-id") if btn else num
                    raw_encoded = dl_map.get(str(data_id), "")
                    direct_url = ""
                    if raw_encoded:
                        try:
                            direct_url = base64.b64decode(raw_encoded).decode("utf-8")
                        except Exception:
                            direct_url = raw_encoded

                    site_dl_url = (
                        f"{BASE_URL}/download/?url={urllib.parse.quote(raw_encoded)}"
                        if raw_encoded
                        else ""
                    )

                    options.append({
                        "quality": quality,
                        "watch_url": None,
                        "download_url": direct_url or site_dl_url,
                        "size": server_name,
                    })

        return {
            "title": title,
            "poster": poster,
            "backdrop": backdrop,
            "meta": meta,
            "plot": plot,
            "options": options,
        }
    except Exception as error:
        write_log(f"EgyBest detail error: {error}")
        return {
            "title": "Error",
            "poster": None,
            "backdrop": None,
            "meta": "",
            "plot": "",
            "options": [],
        }


def get_video_stream_url(watch_page_url):
    try:
        resolved = LiteUrlParser(session=session).resolve(_absolute_url(watch_page_url))
        if resolved:
            return resolved
        return {"type": "mp4", "stream_url": _absolute_url(watch_page_url), "referer": f"{BASE_URL}/"}
    except Exception as error:
        write_log(f"EgyBest stream resolver error: {error}")
        return None


def get_direct_file_url(download_page_url):
    try:
        resolved = LiteUrlParser(session=session).resolve(_absolute_url(download_page_url))
        if isinstance(resolved, dict):
            return resolved.get("stream_url")
        return resolved or download_page_url
    except Exception as error:
        write_log(f"EgyBest download resolver error: {error}")
        return None


def get_search_url(query):
    if not query:
        return ""
    return f"{BASE_URL}/?s={urllib.parse.quote(str(query).strip())}"


def search(query):
    url = get_search_url(query)
    return get_items_list(url) if url else []
