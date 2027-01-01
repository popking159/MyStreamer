import urllib.parse
import bs4
import requests

from ..config import get_current_user_agent, write_log
from .base import ItemList

BASE_URL = "https://akwam.ss"

session = requests.Session()
adapter = requests.adapters.HTTPAdapter(
    pool_connections=10, pool_maxsize=10, max_retries=3)
session.mount("http://", adapter)
session.mount("https://", adapter)


def get_headers():
    return {
        "User-Agent": get_current_user_agent(),
        "Connection": "close",
    }


CATEGORIES = [
    # Recent / Latest
    {
        "title": "المضاف حديثاً (Recent)",
        "url": f"{BASE_URL}/recent",
        "logo": "cat_mix_logo.png",
    },

    # --- أفلام (Movies) ---
    {
        "title": "أفلام (الكل)",
        "url": f"{BASE_URL}/movies",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام أجنبية (Foreign Movies)",
        "url": f"{BASE_URL}/movies?section=30",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام عربية (Arabic Movies)",
        "url": f"{BASE_URL}/movies?section=29",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام تركية (Turkish Movies)",
        "url": f"{BASE_URL}/movies?section=32",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام هندية (Indian Movies)",
        "url": f"{BASE_URL}/movies?section=31",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام آسيوية (Asian Movies)",
        "url": f"{BASE_URL}/movies?section=33",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام انمي (Anime Movies)",
        "url": f"{BASE_URL}/movies?category=30",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام نتفليكس (Netflix Movies)",
        "url": f"{BASE_URL}/movies?category=72",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام مدبلجة (Dubbed Movies)",
        "url": f"{BASE_URL}/movies?category=71",
        "logo": "cat_movies_logo.png",
    },

    # --- مسلسلات (Series) ---
    {
        "title": "مسلسلات (الكل)",
        "url": f"{BASE_URL}/series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات أجنبية (Foreign Series)",
        "url": f"{BASE_URL}/series?section=30",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات عربية (Arabic Series)",
        "url": f"{BASE_URL}/series?section=29",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات تركية (Turkish Series)",
        "url": f"{BASE_URL}/series?section=32",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات هندية (Indian Series)",
        "url": f"{BASE_URL}/series?section=31",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات آسيوية (Asian Series)",
        "url": f"{BASE_URL}/series?section=33",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات انمي (Anime Series)",
        "url": f"{BASE_URL}/series?category=30",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات رمضان (Ramadan Series)",
        "url": f"{BASE_URL}/series?category=87",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات نتفليكس (Netflix Series)",
        "url": f"{BASE_URL}/series?category=72",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات مدبلجة (Dubbed Series)",
        "url": f"{BASE_URL}/series?category=71",
        "logo": "cat_series_logo.png",
    },

    # --- تلفزيون وعروض (Shows & TV) ---
    {
        "title": "تلفزيون وعروض (الكل)",
        "url": f"{BASE_URL}/shows",
        "logo": "cat_tvshow_logo.png",
    },
    {
        "title": "برامج تلفزيونية (TV Shows)",
        "url": f"{BASE_URL}/shows?section=42",
        "logo": "cat_tvshow_logo.png",
    },
    {
        "title": "برامج وثائقية (Documentaries)",
        "url": f"{BASE_URL}/shows?section=46",
        "logo": "cat_tvshow_logo.png",
    },
    {
        "title": "مسرحيات (Plays)",
        "url": f"{BASE_URL}/shows?section=45",
        "logo": "cat_tvshow_logo.png",
    },
    {
        "title": "مصارعة حرة (WWE Wrestling)",
        "url": f"{BASE_URL}/shows?section=43",
        "logo": "cat_tvshow_logo.png",
    },
]


def get_categories():
    try:
        return CATEGORIES
    except Exception as error:
        write_log(f"Akwam Categories Error: {error}")
        return CATEGORIES


def get_items_list(page_url):
    try:
        write_log(f"Akwam fetching items: {page_url}")
        response = session.get(page_url, headers=get_headers(), timeout=10)
        response.encoding = "utf-8"
        soup = bs4.BeautifulSoup(response.text, "html.parser")

        items = []
        for block in soup.find_all("div", class_="entry-box entry-box-1"):
            link = block.select_one(
                "h3.entry-title a") or block.select_one("a.box")
            if not link or not link.get("href"):
                continue

            url = urllib.parse.urljoin(BASE_URL, link["href"])
            image = block.select_one("img")
            rating_tag = block.select_one("span.label.rating")
            year_tag = block.select_one("span.badge.badge-secondary")
            quality_tag = block.select_one("span.label.quality")
            year = year_tag.get_text(strip=True) if year_tag else ""
            quality = quality_tag.get_text(strip=True) if quality_tag else ""

            # Check if this item is a series or episodic show
            series_tag = block.select_one("span.label.series")
            ep_count_text = series_tag.get_text(strip=True) if series_tag else ""
            try:
                ep_count = int(ep_count_text)
            except ValueError:
                ep_count = 0

            is_series = ("/series/" in url or "/series" in url) or (ep_count > 1)

            items.append({
                "title": link.get_text(strip=True),
                "url": url,
                "year": year or "N/A",
                "quality": quality or "N/A",
                "rating": rating_tag.get_text(strip=True) if rating_tag else "N/A",
                "type": "series" if is_series else "movie",
                "poster": (image.get("data-src") or image.get("src")) if image else None,
                "thumb_alt": image.get("alt") if image else None,
                "raw": block,
            })

        pagination = {}
        pagers = soup.select("ul.pagination")
        for pager in pagers:
            previous = pager.select_one("a.page-link[rel*='prev']")
            following = pager.select_one("a.page-link[rel*='next']")
            if previous and previous.get("href"):
                pagination["prev"] = urllib.parse.urljoin(BASE_URL, previous["href"])
            if following and following.get("href"):
                pagination["next"] = urllib.parse.urljoin(BASE_URL, following["href"])

        if not pagination:
            previous = soup.select_one("a.page-link[rel*='prev']")
            following = soup.select_one("a.page-link[rel*='next']")
            if previous and previous.get("href"):
                pagination["prev"] = urllib.parse.urljoin(BASE_URL, previous["href"])
            if following and following.get("href"):
                pagination["next"] = urllib.parse.urljoin(BASE_URL, following["href"])

        if not pagination.get("next"):
            for a in soup.select("ul.pagination a.page-link"):
                t = a.get_text(strip=True)
                aria = a.get("aria-label", "")
                if ("التالي" in t or "التالي" in aria or "›" in t or "»" in t) and a.get("href"):
                    pagination["next"] = urllib.parse.urljoin(BASE_URL, a["href"])
                    break
        if not pagination.get("prev"):
            for a in soup.select("ul.pagination a.page-link"):
                t = a.get_text(strip=True)
                aria = a.get("aria-label", "")
                if ("السابق" in t or "السابق" in aria or "‹" in t or "«" in t) and a.get("href"):
                    pagination["prev"] = urllib.parse.urljoin(BASE_URL, a["href"])
                    break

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
        write_log(f"Akwam List Error: {error}")
        return ItemList([], {})


def get_series_episodes(series_url):
    try:
        write_log(f"Akwam fetching series episodes: {series_url}")
        response = session.get(series_url, headers=get_headers(), timeout=10)
        response.encoding = "utf-8"
        soup = bs4.BeautifulSoup(response.text, "html.parser")

        series_title_tag = soup.select_one("h1.entry-title")
        series_title = series_title_tag.get_text(
            " ", strip=True) if series_title_tag else ""
        series_poster_tag = soup.select_one("div.col-lg-3 img") or soup.select_one("div.movie-cover img")
        series_cover_tag = soup.select_one("div.movie-cover image") or soup.select_one("div.movie-cover img")
        series_poster = (series_poster_tag.get("src") or series_poster_tag.get("data-src")) if series_poster_tag else None
        series_backdrop = None
        if series_cover_tag:
            series_backdrop = series_cover_tag.get(
                "xlink:href") or series_cover_tag.get("href") or series_cover_tag.get("src")
        series_meta = " | ".join(
            div.get_text(" ", strip=True)
            for div in soup.select("div.font-size-16.text-white.mt-2")
            if ":" in div.get_text(" ", strip=True)
        )
        series_plot = " ".join(
            paragraph.get_text(strip=True)
            for paragraph in soup.select("div.widget-body h2 div.text-white p")
        )
        if not series_plot:
            series_plot = " ".join(
                paragraph.get_text(strip=True)
                for paragraph in soup.select("div.widget-body p.text-white")
            )

        episodes = []
        for block in soup.select(
                "div.widget-body div.bg-primary2.p-4.col-lg-4.col-md-6.col-12"):
            link = block.select_one("h2 a")
            if not link or not link.get("href"):
                continue

            image = block.select_one("img")
            date_tag = block.select_one("p.entry-date")
            episode_title = link.get_text(" ", strip=True)
            episodes.append({
                "title": episode_title,
                "episode_title": episode_title,
                "url": urllib.parse.urljoin(BASE_URL, link["href"]),
                "type": "episode",
                "poster": (image.get("data-src") or image.get("src")) if image else None,
                "image_alt": image.get("alt") if image else None,
                "series_title": series_title,
                "series_poster": series_poster,
                "series_backdrop": series_backdrop,
                "series_meta": series_meta,
                "series_plot": series_plot,
                "date": date_tag.get_text(" ", strip=True) if date_tag else "N/A",
                "raw": block,
            })

        return list(reversed(episodes))
    except Exception as error:
        write_log(f"Akwam Series episodes Error: {error}")
        return []


def get_movie_details(movie_url):
    try:
        write_log(f"Akwam fetching movie details: {movie_url}")
        response = session.get(movie_url, headers=get_headers(), timeout=10)
        response.encoding = "utf-8"
        soup = bs4.BeautifulSoup(response.text, "html.parser")

        title_tag = soup.select_one("h1.entry-title")
        title = title_tag.get_text(strip=True) if title_tag else ""
        poster_tag = soup.select_one("div.col-lg-3 img") or soup.select_one("div.movie-cover img")
        poster_url = (poster_tag.get("src") or poster_tag.get("data-src")) if poster_tag else None

        backdrop_url = None
        cover_tag = soup.select_one("div.movie-cover image") or soup.select_one("div.movie-cover img")
        if cover_tag:
            backdrop_url = cover_tag.get("xlink:href") or cover_tag.get("href") or cover_tag.get("src")

        write_log("=" * 40)
        write_log(f"Extracted Poster: {poster_url}")
        write_log(f"Extracted Backdrop: {backdrop_url}")
        write_log("=" * 40)

        meta = " | ".join(
            div.get_text(" ", strip=True)
            for div in soup.select("div.font-size-16.text-white.mt-2")
            if ":" in div.get_text(" ", strip=True)
        )
        plot = " ".join(
            paragraph.get_text(strip=True)
            for paragraph in soup.select("div.widget-body h2 div.text-white p")
        )
        if not plot:
            plot = " ".join(
                paragraph.get_text(strip=True)
                for paragraph in soup.select("div.widget-body p.text-white")
            )

        tab_qualities = {
            tab.get("href", "").replace("#", ""): tab.get_text(strip=True)
            for tab in soup.select("ul.header-tabs li a") if tab.get("href")
        }

        options = []
        for quality_tab in soup.select("div.tab-content.quality"):
            quality = tab_qualities.get(quality_tab.get("id"), "HD")
            for server in quality_tab.select("div[data-server]"):
                watch_tag = server.select_one("a.link-show")
                download_tag = server.select_one("a.link-download")
                size_tag = server.select_one(
                    "a.link-download span.font-size-14")
                size = size_tag.get_text(strip=True) if size_tag else "Unknown"
                if watch_tag or download_tag:
                    options.append({
                        "quality": quality,
                        "watch_url": urllib.parse.urljoin(BASE_URL, watch_tag.get("href")) if watch_tag else None,
                        "download_url": urllib.parse.urljoin(BASE_URL, download_tag.get("href")) if download_tag else None,
                        "size": size or "Unknown",
                    })

        return {
            "title": title,
            "poster": poster_url,
            "backdrop": backdrop_url,
            "meta": meta,
            "plot": plot,
            "options": options,
        }
    except Exception as error:
        write_log(f"Akwam Detail Error: {error}")
        return {
            "title": "Error", "poster": None, "backdrop": None,
            "meta": "", "plot": "", "options": [],
        }


def get_video_stream_url(watch_page_url):
    try:
        response = session.get(
            watch_page_url, headers=get_headers(), timeout=10)
        response.encoding = "utf-8"
        soup = bs4.BeautifulSoup(response.text, "html.parser")
        source = soup.select_one("video source") or soup.select_one("iframe")
        if source and source.get("src"):
            return urllib.parse.urljoin(BASE_URL, source["src"])
        return None
    except Exception as error:
        write_log(f"Akwam get_video_stream_url Error: {error}")
        return None


def get_direct_file_url(download_page_url):
    try:
        response = session.get(
            download_page_url, headers=get_headers(), timeout=10)
        response.encoding = "utf-8"
        soup = bs4.BeautifulSoup(response.text, "html.parser")
        link = soup.select_one(
            "div.btn-loader a.link") or soup.select_one("a[download]")
        if link and link.get("href"):
            return urllib.parse.urljoin(BASE_URL, link["href"])
        return None
    except Exception as error:
        write_log(f"Akwam get_direct_file_url Error: {error}")
        return None


def get_search_url(query):
    if not query:
        return ""
    return f"{BASE_URL}/search?q={urllib.parse.quote_plus(str(query).strip())}"


def search(query):
    url = get_search_url(query)
    return get_items_list(url) if url else []
