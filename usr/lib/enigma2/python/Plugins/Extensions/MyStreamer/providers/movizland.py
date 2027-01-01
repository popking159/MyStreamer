import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://movizland.show"

session = requests.Session()


def get_headers():
    return {
        "User-Agent": get_current_user_agent(),
        "Referer": f"{BASE_URL}/",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "ar,en-US;q=0.7,en;q=0.3",
    }


def _absolute_url(url):
    if not url:
        return ""
    if url.startswith("//"):
        return "https:" + url
    if url.startswith("/"):
        return urllib.parse.urljoin(f"{BASE_URL}/", url)
    return url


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
        "url": f"{BASE_URL}/category/movies/%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d8%a3%d8%ac%d9%86%d8%a8%d9%8a-%d9%85%d8%aa%d8%b1%d8%ac%d9%85%d9%87/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام تركية (Turkish Movies)",
        "url": f"{BASE_URL}/category/movies/%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d8%aa%d8%b1%d9%83%d9%8a-%d9%85%d9%88%d9%81%d9%8a%d8%b2%d9%84%d8%a7%d9%86%d8%af/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام مدبلجة (Dubbed Movies)",
        "url": f"{BASE_URL}/category/movies/%d8%a7%d9%81%d9%84%d8%a7%d9%85-%d9%85%d8%af%d8%a8%d9%84%d8%ac%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام كورية (Korean Movies)",
        "url": f"{BASE_URL}/category/movies/%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d9%83%d9%88%d8%b1%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام صينية (Chinese Movies)",
        "url": f"{BASE_URL}/category/movies/%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d8%b5%d9%8a%d9%86%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام يابانية (Japanese Movies)",
        "url": f"{BASE_URL}/category/movies/%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d9%8a%d8%a7%d8%a8%d8%a7%d9%86%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام كرتون وأنيميشن (Kids & Animation)",
        "url": f"{BASE_URL}/kids/",
        "type": "movie",
        "logo": "cat_mix_logo.png",
    },
    # Series
    {
        "title": "أحدث المسلسلات (Latest Series)",
        "url": f"{BASE_URL}/series/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات أجنبية (Foreign Series)",
        "url": f"{BASE_URL}/category/series/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a3%d8%ac%d9%86%d8%a8%d9%8a/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات تركية (Turkish Series)",
        "url": f"{BASE_URL}/category/series/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%aa%d8%b1%d9%83%d9%8a/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات كورية (Korean Series)",
        "url": f"{BASE_URL}/category/series/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d9%83%d9%88%d8%b1%d9%8a/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات آسيوية (Asian Series)",
        "url": f"{BASE_URL}/category/series/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%a7%d8%b3%d9%8a%d9%88%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات عربية (Arabic Series)",
        "url": f"{BASE_URL}/category/series/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%b9%d8%b1%d8%a8%d9%8a/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "مسلسلات رمضان (Ramadan Series)",
        "url": f"{BASE_URL}/category/series/%d9%85%d8%b3%d9%84%d8%b3%d9%84%d8%a7%d8%aa-%d8%b1%d9%85%d8%b6%d8%a7%d9%86/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
]


def get_categories():
    return CATEGORIES


def get_items_list(page_url):
    items = []
    seen = set()

    try:
        write_log(f"MovizLand fetching items: {page_url}")
        resp = session.get(page_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            write_log(f"MovizLand HTTP error: {resp.status_code} for {page_url}")
            return items

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")

        # 1. Archive Cards / Movie Slides / Search Cards
        card_selectors = [
            ("article", {"class": re.compile(r"archive-card", re.I)}),
            ("article", {"class": re.compile(r"movie-slide", re.I)}),
            ("article", {"class": re.compile(r"search-card", re.I)}),
            ("div", {"class": re.compile(r"archive-card|movie-slide|search-card", re.I)}),
        ]

        found_cards = []
        for tag, attrs in card_selectors:
            matched = soup.find_all(tag, attrs=attrs)
            if matched:
                found_cards.extend(matched)

        # Deduplicate elements by object identity
        unique_cards = []
        for c in found_cards:
            if c not in unique_cards:
                unique_cards.append(c)

        for card in unique_cards:
            # URL
            a_tag = card.find("a", href=True)
            href = card.get("data-url") or (a_tag["href"] if a_tag else "")
            href = _absolute_url(href)
            if not href or href in seen:
                continue

            # Ignore pure category or anchor links
            if any(k in href for k in ("/category/", "/page/", "#")):
                continue

            seen.add(href)

            # Title
            title = card.get("data-title")
            if not title:
                t_el = (
                    card.find(class_=re.compile(r"title", re.I))
                    or card.find(["h2", "h3"])
                    or a_tag
                )
                title = t_el.get_text(strip=True) if t_el else ""

            # Poster
            poster = card.get("data-image")
            if not poster:
                img_tag = card.find("img")
                if img_tag:
                    poster = (
                        img_tag.get("data-src")
                        or img_tag.get("src")
                        or img_tag.get("data-lazy-src")
                        or ""
                    )
            poster = _absolute_url(poster)

            # Quality & Year & Story
            quality = card.get("data-quality") or "HD"
            year = card.get("data-year") or ""
            rating = card.get("data-rating") or ""
            story = card.get("data-story") or ""

            # Detect movie vs series
            is_series = (
                "مسلسل" in title
                or "/series/" in href
                or "الحلقة" in title
                or "الموسم" in title
            )
            item_type = "series" if is_series else "movie"

            items.append({
                "title": title,
                "url": href,
                "poster": poster,
                "backdrop": poster,
                "type": item_type,
                "quality": quality,
                "year": year,
                "rating": rating,
                "story": story,
            })

        # 2. Pagination Links
        pag = soup.find(class_=re.compile(r"pagination|page-numbers", re.I))
        if pag:
            # Prev page link
            prev_a = pag.find("a", class_=re.compile(r"prev", re.I))
            if not prev_a:
                for a in pag.find_all("a", href=True):
                    txt = a.get_text(strip=True)
                    if any(w in txt for w in ("السابق", "previous", "‹", "«")):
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
            next_a = pag.find("a", class_=re.compile(r"next", re.I))
            if not next_a:
                for a in pag.find_all("a", href=True):
                    txt = a.get_text(strip=True)
                    if any(w in txt for w in ("التالي", "next", "›", "»")):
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
        write_log(f"MovizLand get_items_list error: {e}")

    return items


def get_series_episodes(series_url):
    episodes = []
    seen = set()

    try:
        write_log(f"MovizLand fetching episodes for: {series_url}")
        resp = session.get(series_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            return episodes

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")

        # Poster fallback from main page
        main_img = soup.find("img", class_=re.compile(r"poster|image", re.I))
        default_poster = _absolute_url(
            main_img.get("data-src") or main_img.get("src") or ""
        ) if main_img else ""

        # Episodes can be in #episodes or specific episode blocks
        ep_container = soup.find(id="episodes") or soup.find(
            class_=re.compile(r"episodes|season-episodes", re.I)
        )
        search_scope = ep_container if ep_container else soup

        for a in search_scope.find_all("a", href=True):
            href = _absolute_url(a["href"])
            txt = a.get_text(" ", strip=True)
            if not href or href in seen or href == series_url:
                continue

            # Check if this link is an episode link
            if (
                "الحلقة" in txt
                or "حلقة" in txt
                or "الموسم" in txt
                or re.search(r"/(?:episode|الحلقة)-\d+", href, re.I)
            ):
                seen.add(href)

                # Clean up title
                ep_title = txt
                ep_title = re.sub(r"\s+", " ", ep_title).strip()
                if "مشاهدة الآن" in ep_title:
                    ep_title = ep_title.replace("مشاهدة الآن", "").strip()

                img_tag = a.find("img")
                poster = _absolute_url(
                    img_tag.get("data-src") or img_tag.get("src") or ""
                ) if img_tag else default_poster

                # Extract episode number for sorting
                m_num = re.search(r"(?:الحلقة|حلقة)\s*(\d+)", ep_title)
                ep_num = int(m_num.group(1)) if m_num else 9999

                episodes.append({
                    "title": ep_title,
                    "url": href,
                    "poster": poster,
                    "backdrop": poster,
                    "type": "episode",
                    "num": ep_num,
                })

        # Sort episodes ascending by number
        if episodes:
            episodes.sort(key=lambda x: x["num"])

    except Exception as e:
        write_log(f"MovizLand get_series_episodes error: {e}")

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
        write_log(f"MovizLand fetching details: {movie_url}")
        resp = session.get(movie_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            return details

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")

        # Title
        h1 = soup.find("h1")
        title = h1.get_text(strip=True) if h1 else ""
        if not title and soup.title:
            title = soup.title.get_text(strip=True).split("|")[0].split("-")[0].strip()
        details["title"] = title

        # Poster
        poster = ""
        img_elem = soup.find(class_=re.compile(r"poster|single-cover|cover", re.I))
        if img_elem:
            img = img_elem if img_elem.name == "img" else img_elem.find("img")
            if img:
                poster = img.get("data-src") or img.get("src") or ""
        if not poster:
            og_img = soup.find("meta", property="og:image")
            if og_img and og_img.get("content"):
                poster = og_img["content"]
        details["poster"] = _absolute_url(poster)
        details["backdrop"] = details["poster"]

        # Year, Rating, Quality, Genres
        year = ""
        m_year = re.search(r"\b(19\d\d|20\d\d)\b", title)
        if m_year:
            year = m_year.group(1)

        rating = "N/A"
        rate_elem = soup.find(class_=re.compile(r"rating|imdb", re.I))
        if rate_elem:
            m_rate = re.search(r"(\d+(?:\.\d+)?)", rate_elem.get_text())
            if m_rate:
                rating = m_rate.group(1)

        quality = "HD"
        qual_elem = soup.find(class_=re.compile(r"quality", re.I))
        if qual_elem:
            quality = qual_elem.get_text(strip=True)

        details["year"] = year
        details["rating"] = rating
        details["quality"] = quality

        meta_parts = []
        if year:
            meta_parts.append(year)
        if quality:
            meta_parts.append(quality)
        if rating and rating != "N/A":
            meta_parts.append(f"{rating} ★")
        details["meta"] = " • ".join(meta_parts) if meta_parts else "HD"

        # Story / Plot
        story_elem = soup.find(class_=re.compile(r"story|description|plot|synopsis", re.I))
        if story_elem:
            raw_plot = story_elem.get_text(" ", strip=True)
            details["plot"] = re.sub(r"^قصة\s*(?:الفيلم|المسلسل)?\s*", "", raw_plot).strip()
        else:
            meta_desc = soup.find("meta", property="og:description") or soup.find(
                "meta", attrs={"name": "description"}
            )
            if meta_desc and meta_desc.get("content"):
                details["plot"] = meta_desc["content"].strip()

        # Watch Servers
        seen_servers = set()

        # Determine watch page url
        watch_a = soup.find("a", href=lambda h: h and "/watch" in h)
        watch_url = _absolute_url(watch_a["href"]) if watch_a else movie_url.rstrip("/") + "/watch/"

        try:
            write_log(f"MovizLand fetching watch page: {watch_url}")
            w_resp = session.get(watch_url, headers=get_headers(), timeout=12)
            if w_resp.status_code == 200:
                w_resp.encoding = "utf-8"
                w_soup = BeautifulSoup(w_resp.content, "html.parser")

                # Iframes on watch page
                for ifr in w_soup.find_all("iframe"):
                    src = ifr.get("data-src") or ifr.get("src") or ""
                    src = _absolute_url(src)
                    if src and src.startswith("http") and src not in seen_servers:
                        seen_servers.add(src)
                        details["options"].append({
                            "quality": "سيرفر رئيسي (Iframe)",
                            "watch_url": src,
                            "download_url": None,
                            "size": "سيرفر مشاهدة",
                        })

                # Server buttons / cards
                for btn in w_soup.find_all(["button", "a", "li", "div"], class_=re.compile(r"server-card|server|player-btn", re.I)):
                    src = btn.get("data-src") or btn.get("data-url") or btn.get("data-embed") or btn.get("href")
                    src = _absolute_url(src)
                    txt = btn.get_text(" ", strip=True)
                    if src and src.startswith("http") and src not in seen_servers and not any(k in src for k in ("/watch", "/category/")):
                        seen_servers.add(src)
                        srv_label = re.sub(r"\s+", " ", txt).strip() or "سيرفر مشاهدة"
                        details["options"].append({
                            "quality": srv_label,
                            "watch_url": src,
                            "download_url": None,
                            "size": "سيرفر مشاهدة",
                        })

                # Download links on watch page
                for dl in w_soup.find_all("a", class_=re.compile(r"download-item|download|btn-download", re.I)):
                    href = _absolute_url(dl.get("href"))
                    txt = dl.get_text(" ", strip=True)
                    if href and href.startswith("http") and href not in seen_servers:
                        seen_servers.add(href)
                        dl_label = re.sub(r"\s+", " ", txt).strip() or "تحميل مباشر"
                        details["options"].append({
                            "quality": f"تحميل ({dl_label})",
                            "watch_url": href,
                            "download_url": href,
                            "size": "تحميل",
                        })

        except Exception as we:
            write_log(f"MovizLand watch page parse error: {we}")

    except Exception as e:
        write_log(f"MovizLand get_movie_details error: {e}")

    return details


def get_video_stream_url(watch_page_url):
    try:
        write_log(f"MovizLand resolving watch link: {watch_page_url}")
        parser = LiteUrlParser(session=session)
        resolved = parser.resolve(watch_page_url)
        if resolved:
            s_url = resolved.get("stream_url") if isinstance(resolved, dict) else resolved
            write_log(f"MovizLand watch link successfully resolved: {s_url}")
            return resolved
        else:
            write_log(f"MovizLand watch link resolution FAILED: {watch_page_url}")
    except Exception as e:
        write_log(f"MovizLand get_video_stream_url error: {e} for {watch_page_url}")
    return watch_page_url


def get_direct_file_url(download_page_url):
    try:
        write_log(f"MovizLand resolving download link: {download_page_url}")
        parser = LiteUrlParser(session=session)
        resolved = parser.resolve(download_page_url)
        if resolved and isinstance(resolved, dict):
            direct = resolved.get("stream_url", download_page_url)
            write_log(f"MovizLand download link successfully resolved: {direct}")
            return direct
        else:
            write_log(f"MovizLand direct download link returned as-is: {download_page_url}")
    except Exception as e:
        write_log(f"MovizLand get_direct_file_url error: {e} for {download_page_url}")
    return download_page_url


def search(query):
    encoded = urllib.parse.quote(query)
    search_url = f"{BASE_URL}/?s={encoded}"
    return get_items_list(search_url)

