import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://moviegate.one"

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
    return urllib.parse.urljoin(f"{BASE_URL}/", url or "")


CATEGORIES = [
    # Main categories
    {
        "title": "المضاف حديثا (Latest Added)",
        "url": f"{BASE_URL}/recent",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "كل الأفلام الأجنبية (All Foreign Movies)",
        "url": f"{BASE_URL}/category/movis/all-movies/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام هندية (Indian Movies)",
        "url": f"{BASE_URL}/category/movis/indian-movies/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام آسيوية (Asian Movies)",
        "url": f"{BASE_URL}/category/movis/asian-movies/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام تركية (Turkish Movies)",
        "url": f"{BASE_URL}/category/movis/turkish-movies/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام مدبلجة (Dubbed Movies)",
        "url": f"{BASE_URL}/category/movis/dubbed-movies/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام أنيميشن (Animation)",
        "url": f"{BASE_URL}/category/cartoon-animation/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },

    # Genres
    {
        "title": "أفلام الأكشن (Action Movies)",
        "url": f"{BASE_URL}/genre/action/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام الرعب (Horror Movies)",
        "url": f"{BASE_URL}/genre/horror/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام الخيال العلمي (Sci-Fi Movies)",
        "url": f"{BASE_URL}/genre/science-fiction/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام الفانتازيا (Fantasy Movies)",
        "url": f"{BASE_URL}/genre/fantasy-movies/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام رومانسية (Romance Movies)",
        "url": f"{BASE_URL}/genre/romantic/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام الكوميديا (Comedy Movies)",
        "url": f"{BASE_URL}/genre/comedy/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام الإثارة والتشويق (Thriller Movies)",
        "url": f"{BASE_URL}/genre/thrilling/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام الجريمة (Crime Movies)",
        "url": f"{BASE_URL}/genre/crime/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام المغامرات (Adventure Movies)",
        "url": f"{BASE_URL}/genre/adventure/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام الدراما (Drama Movies)",
        "url": f"{BASE_URL}/genre/drama/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام الغموض (Mystery Movies)",
        "url": f"{BASE_URL}/genre/mystery/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام عائلية (Family Movies)",
        "url": f"{BASE_URL}/genre/family/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام تاريخية (Historic Movies)",
        "url": f"{BASE_URL}/genre/historic/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام الويسترن (Western Movies)",
        "url": f"{BASE_URL}/genre/western/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام كلاسيكية (Classic Movies)",
        "url": f"{BASE_URL}/tag/classic-movies/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },

    # Regional & Languages
    {
        "title": "أفلام التيلجو (Telugu Movies)",
        "url": f"{BASE_URL}/tag/telugu/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام تاميلية (Tamil Movies)",
        "url": f"{BASE_URL}/tag/tamil-movies/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ماليالامية (Malayalam Movies)",
        "url": f"{BASE_URL}/tag/malayalam-movies/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام كنادية (Kannada Movies)",
        "url": f"{BASE_URL}/tag/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d9%83%d9%86%d8%a7%d8%af%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام بنجابية (Punjabi Movies)",
        "url": f"{BASE_URL}/tag/punjabi/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ماراثية (Marathi Movies)",
        "url": f"{BASE_URL}/tag/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d9%85%d8%a7%d8%b1%d8%a7%d8%ab%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام بنغالية (Bengali Movies)",
        "url": f"{BASE_URL}/tag/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d8%a8%d9%86%d8%ba%d8%a7%d9%84%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام كجراتية (Gujarati Movies)",
        "url": f"{BASE_URL}/tag/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d9%83%d8%ac%d8%b1%d8%a7%d8%aa%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام كورية (Korean Movies)",
        "url": f"{BASE_URL}/language/%d8%a7%d9%84%d9%83%d9%88%d8%b1%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام يابانية (Japanese Movies)",
        "url": f"{BASE_URL}/language/%d8%a7%d9%84%d9%8a%d8%a7%d8%a8%d8%a7%d9%86%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام صينية (Chinese Movies)",
        "url": f"{BASE_URL}/language/chinese/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام تايلاندية (Thai Movies)",
        "url": f"{BASE_URL}/language/%d8%a7%d9%84%d8%aa%d8%a7%d9%8a%d9%84%d9%86%d8%af%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام إندونيسية (Indonesian Movies)",
        "url": f"{BASE_URL}/language/%d8%a7%d9%84%d8%a7%d9%86%d8%af%d9%88%d9%86%d9%8a%d8%b3%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام فلبينية (Filipino Movies)",
        "url": f"{BASE_URL}/language/%d8%a7%d9%84%d9%81%d9%84%d8%a8%d9%8a%d9%86%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام منغولية (Mongolian Movies)",
        "url": f"{BASE_URL}/language/%d8%a7%d9%84%d9%85%d9%86%d8%ba%d9%88%d9%84%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
]


def get_categories():
    return CATEGORIES


def get_items_list(category_url):
    items = []
    try:
        write_log(f"MovieGate fetching items: {category_url}")
        resp = session.get(category_url, headers=get_headers(), timeout=10)
        if resp.status_code != 200:
            return items

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")

        blocks = soup.find_all("div", class_="Small--Box")
        seen_urls = set()

        for b in blocks:
            a_tag = b.find(
                "a", class_="recent--block") or b.find("a", href=True)
            if not a_tag or not a_tag.get("href"):
                continue

            href = _absolute_url(a_tag["href"])
            if href in seen_urls:
                continue
            seen_urls.add(href)

            # Title
            title_tag = b.find("h3", class_="title") or a_tag
            title = title_tag.get_text(strip=True) if title_tag else ""
            if not title:
                img_tag = b.find("img")
                title = img_tag.get("alt", "") if img_tag else ""
            if not title:
                continue

            # Poster
            img_tag = b.find("img")
            poster = ""
            if img_tag:
                poster = img_tag.get("data-src") or img_tag.get("src") or ""
                if "load.jpg" in poster and img_tag.get("data-src"):
                    poster = img_tag.get("data-src")
            if poster:
                poster = _absolute_url(poster)

            # Extra info from liList
            li_list = b.find("ul", class_="liList")
            quality = "HD"
            if li_list:
                lis = [li.get_text(strip=True) for li in li_list.find_all(
                    "li") if li.get_text(strip=True)]
                if len(lis) >= 2:
                    quality = lis[1]
                elif len(lis) == 1 and any(q in lis[0].lower() for q in ("1080", "720", "480", "2160", "4k", "hd", "cam")):
                    quality = lis[0]

            q_match = re.search(
                r"\b(1080p|720p|480p|2160p|4K|BluRay|WEB-DL|HDTC|CAM)\b", title, re.I)
            if q_match:
                quality = q_match.group(1).upper()

            # Year
            year_match = re.search(r"\b(19\d{2}|20\d{2})\b", title)
            year = year_match.group(1) if year_match else ""

            # Determine type
            item_type = "episode" if any(w in title for w in (
                "حلقة", "الحلقة", "الموسم")) else "movie"

            items.append({
                "title": title,
                "url": href,
                "poster": poster,
                "backdrop": poster,
                "type": item_type,
                "year": year,
                "quality": quality,
                "rating": "N/A",
                "thumb_alt": title,
            })

        # Pagination
        pag = soup.find("div", class_="pagination")
        if pag:
            # Previous page link
            prev_a = pag.find("a", class_="prev")
            if not prev_a:
                for a in pag.find_all("a", href=True):
                    if "next" not in a.get("class", []) and any(w in a.get_text() for w in ("السابق", "previous")):
                        prev_a = a
                        break
            if prev_a and prev_a.get("href"):
                items.insert(0, {
                    "type": "pagination",
                    "direction": "prev",
                    "title": "« الصفحة السابقة",
                    "url": _absolute_url(prev_a["href"]),
                })

            # Next page link
            next_a = pag.find("a", class_="next")
            if not next_a:
                for a in pag.find_all("a", href=True):
                    if "prev" not in a.get("class", []) and any(w in a.get_text() for w in ("التالي", "next")):
                        next_a = a
                        break
            if next_a and next_a.get("href"):
                items.append({
                    "type": "pagination",
                    "direction": "next",
                    "title": "الصفحة التالية »",
                    "url": _absolute_url(next_a["href"]),
                })

    except Exception as e:
        write_log(f"MovieGate get_items_list error: {e}")

    return items


def get_series_episodes(series_url):
    episodes = []
    try:
        write_log(f"MovieGate fetching episodes for: {series_url}")
        resp = session.get(series_url, headers=get_headers(), timeout=10)
        if resp.status_code != 200:
            return episodes

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")

        blocks = soup.find_all("div", class_="Small--Box")
        for b in blocks:
            a_tag = b.find(
                "a", class_="recent--block") or b.find("a", href=True)
            if not a_tag or not a_tag.get("href"):
                continue
            href = _absolute_url(a_tag["href"])
            title_tag = b.find("h3", class_="title") or a_tag
            title = title_tag.get_text(strip=True) if title_tag else ""
            img_tag = b.find("img")
            poster = _absolute_url(img_tag.get(
                "data-src") or img_tag.get("src") or "") if img_tag else ""

            episodes.append({
                "title": title,
                "url": href,
                "poster": poster,
                "backdrop": poster,
                "type": "episode",
            })
    except Exception as e:
        write_log(f"MovieGate get_series_episodes error: {e}")

    return episodes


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
        write_log(f"MovieGate fetching details: {movie_url}")
        resp = session.get(movie_url, headers=get_headers(), timeout=10)
        if resp.status_code != 200:
            return details

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")

        # Title
        h1 = soup.find("h1", class_="PostTitle") or soup.find("h1")
        title = h1.get_text(strip=True) if h1 else ""
        if not title and soup.title:
            title = soup.title.get_text(strip=True).split("-")[0].strip()
        details["title"] = title

        # Poster & Backdrop
        poster = ""
        img_container = soup.find("div", class_="image")
        if img_container and img_container.find("img"):
            img = img_container.find("img")
            poster = img.get("data-src") or img.get("src") or ""
        if not poster:
            meta_img = soup.find("meta", property="og:image")
            poster = meta_img["content"] if meta_img and meta_img.get(
                "content") else ""
        if not poster:
            post_left = soup.find("div", class_="left")
            if post_left and post_left.find("img"):
                img = post_left.find("img")
                poster = img.get("data-src") or img.get("src") or ""
        if poster:
            poster = _absolute_url(poster)
            details["poster"] = poster
            details["backdrop"] = poster

        # Rating
        imdb_elem = soup.find("div", class_="imdbR")
        rating = "N/A"
        if imdb_elem:
            span = imdb_elem.find("span")
            if span:
                rating = span.get_text(strip=True)
        details["rating"] = rating

        # Year
        year_match = re.search(r"\b(19\d{2}|20\d{2})\b", title)
        year = year_match.group(1) if year_match else ""
        details["year"] = year

        # Quality
        q_match = re.search(
            r"\b(1080p|720p|480p|2160p|4K|BluRay|WEB-DL|HDTC|CAM)\b", title, re.I)
        quality = q_match.group(1).upper() if q_match else "HD"
        details["quality"] = quality

        # Genres
        genres = []
        for a_genre in soup.find_all("a", href=lambda h: h and "/genre/" in h):
            g_txt = a_genre.get_text(strip=True)
            if g_txt and g_txt not in genres:
                genres.append(g_txt)

        meta_parts = []
        if year:
            meta_parts.append(year)
        if quality:
            meta_parts.append(quality)
        if rating and rating != "N/A":
            meta_parts.append(f"{rating} ★")
        if genres:
            meta_parts.extend(genres[:2])
        details["meta"] = " • ".join(meta_parts) if meta_parts else "HD"

        # Plot
        story_elem = soup.find("div", class_="StoryArea") or soup.find(
            class_=re.compile("story", re.I))
        if story_elem:
            raw_plot = story_elem.get_text(" ", strip=True)
            clean_plot = re.sub(r"^قصة\s*الفيلم\s*", "", raw_plot)
            details["plot"] = clean_plot
        else:
            meta_desc = soup.find("meta", property="og:description") or soup.find(
                "meta", attrs={"name": "description"})
            if meta_desc and meta_desc.get("content"):
                details["plot"] = meta_desc["content"].strip()

        seen_servers = set()

        # Watch Servers Page (/watch)
        watch_url = movie_url.rstrip("/") + "/watch"
        try:
            write_log(f"MovieGate fetching watch page: {watch_url}")
            w_resp = session.get(watch_url, headers=get_headers(), timeout=10)
            if w_resp.status_code == 200:
                w_resp.encoding = "utf-8"
                w_soup = BeautifulSoup(w_resp.content, "html.parser")

                # <ul id="watch"> with <li data-watch="...">
                w_ul = w_soup.find(id="watch")
                if w_ul:
                    for li in w_ul.find_all("li", attrs={"data-watch": True}):
                        srv_url = li.get("data-watch", "").strip()
                        if not srv_url:
                            continue
                        if srv_url.startswith("//"):
                            srv_url = "https:" + srv_url

                        srv_name_span = li.find("span", id="serverName")
                        srv_label = srv_name_span.get_text(strip=True) if srv_name_span else (
                            li.get_text(strip=True) or "Watch Server")
                        if srv_url not in seen_servers:
                            seen_servers.add(srv_url)
                            write_log(
                                f"MovieGate found watch link: [{srv_label}] -> {srv_url}")
                            details["options"].append({
                                "quality": srv_label,
                                "watch_url": srv_url,
                                "download_url": None,
                                "size": "سيرفر مشاهدة",
                            })

                # Iframes in watch page
                for ifr in w_soup.find_all("iframe"):
                    src = ifr.get("src") or ifr.get("data-src") or ""
                    if src.startswith("//"):
                        src = "https:" + src
                    if src and src.startswith("http") and src not in seen_servers:
                        seen_servers.add(src)
                        write_log(
                            f"MovieGate found iframe watch link: [Iframe Player] -> {src}")
                        details["options"].append({
                            "quality": "Iframe Player",
                            "watch_url": src,
                            "download_url": None,
                            "size": "سيرفر مشاهدة",
                        })
        except Exception as we:
            write_log(f"MovieGate watch page parse error: {we}")

        # Download Servers Page (/download)
        dl_url = movie_url.rstrip("/") + "/download"
        try:
            write_log(f"MovieGate fetching download page: {dl_url}")
            d_resp = session.get(dl_url, headers=get_headers(), timeout=10)
            if d_resp.status_code == 200:
                d_resp.encoding = "utf-8"
                d_soup = BeautifulSoup(d_resp.content, "html.parser")
                dl_items = d_soup.find_all("a", class_="downloadsLink")
                for a in dl_items:
                    d_href = a.get("href", "").strip()
                    if not d_href.startswith("http") or "moviegate.one" in d_href:
                        continue

                    text_div = a.find("div", class_="text")
                    srv_name = text_div.find("span").get_text(
                        strip=True) if text_div and text_div.find("span") else a.get_text(strip=True)
                    if not srv_name:
                        srv_name = urllib.parse.urlparse(d_href).netloc

                    if d_href not in seen_servers:
                        seen_servers.add(d_href)
                        can_stream = any(h in d_href.lower() for h in (
                            "pixeldrain", "mediafire", "bysesukior", "byse", "mixdrop", "doodstream", "savefiles"
                        ))
                        write_log(
                            f"MovieGate found download link: [{srv_name}] -> {d_href} (can_stream={can_stream})")
                        details["options"].append({
                            "quality": f"Download ({srv_name})",
                            "watch_url": d_href if can_stream else None,
                            "download_url": d_href,
                            "size": srv_name,
                        })
        except Exception as de:
            write_log(f"MovieGate download page parse error: {de}")

    except Exception as e:
        write_log(f"MovieGate get_movie_details error: {e}")

    return details


def get_video_stream_url(watch_page_url):
    try:
        write_log(f"MovieGate resolving watch link: {watch_page_url}")
        parser = LiteUrlParser(session=session)
        resolved = parser.resolve(watch_page_url)
        if resolved:
            s_url = resolved.get("stream_url") if isinstance(
                resolved, dict) else resolved
            write_log(f"MovieGate watch link successfully resolved: {s_url}")
            return resolved
        else:
            write_log(
                f"MovieGate watch link resolution FAILED (unsupported or broken): {watch_page_url}")
    except Exception as e:
        write_log(
            f"MovieGate get_video_stream_url error: {e} for {watch_page_url}")
    return watch_page_url


def get_direct_file_url(download_page_url):
    try:
        write_log(f"MovieGate resolving download link: {download_page_url}")
        parser = LiteUrlParser(session=session)
        resolved = parser.resolve(download_page_url)
        if resolved and isinstance(resolved, dict):
            direct = resolved.get("stream_url", download_page_url)
            write_log(
                f"MovieGate download link successfully resolved: {direct}")
            return direct
        else:
            write_log(
                f"MovieGate direct download link returned as-is: {download_page_url}")
    except Exception as e:
        write_log(
            f"MovieGate get_direct_file_url error: {e} for {download_page_url}")
    return download_page_url


def get_search_url(query):
    if not query:
        return ""
    return f"{BASE_URL}/?s={urllib.parse.quote(str(query).strip())}"


def search(query):
    url = get_search_url(query)
    return get_items_list(url) if url else []
