import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://cr52614oo.5ivtv.in"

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
        url = "https:" + url
    if url.startswith("/"):
        return BASE_URL.rstrip("/") + url
    if any(k in url for k in ("5tv.", "5ivtv.", "ur5ive.", "5ivtv.in", "5tv.lol")):
        path = re.sub(r"^https?://[^/]+", "", url)
        path = re.sub(r"[?&]ftv_vip_checked=\d+", "", path)
        if path.endswith("?"):
            path = path[:-1]
        return BASE_URL.rstrip("/") + path
    return url


CATEGORIES = [
    # Main sections
    {
        "title": "آخر الأفلام (Latest Movies)",
        "url": f"{BASE_URL}/latest-movies/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "آخر الدراما والمسلسلات (Latest Series)",
        "url": f"{BASE_URL}/latest-series/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "آخر الإضافات (New Additions)",
        "url": f"{BASE_URL}/new-rows/",
        "type": "movie",
        "logo": "cat_mix_logo.png",
    },
    # Main Languages & Countries
    {
        "title": "الأفلام الأجنبية (Foreign Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%84%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d9%84%d8%a3%d8%ac%d9%86%d8%a8%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "الدراما الكورية (Korean Series)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%84%d8%af%d8%b1%d8%a7%d9%85%d8%a7-%d8%a7%d9%84%d9%83%d9%88%d8%b1%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "الدراما التركية (Turkish Series)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%84%d8%af%d8%b1%d8%a7%d9%85%d8%a7-%d8%a7%d9%84%d8%aa%d8%b1%d9%83%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "الدراما الصينية (Chinese Series)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%84%d8%af%d8%b1%d8%a7%d9%85%d8%a7-%d8%a7%d9%84%d8%b5%d9%8a%d9%86%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "الدراما الأمريكية (American Series)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%84%d8%af%d8%b1%d8%a7%d9%85%d8%a7-%d8%a7%d9%84%d8%a3%d9%85%d8%b1%d9%8a%d9%83%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "أنمي (Anime)",
        "url": f"{BASE_URL}/category/%d8%a3%d9%86%d9%85%d9%8a/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "الأفلام الكورية (Korean Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%84%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d9%84%d9%83%d9%88%d8%b1%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "الأفلام الصينية (Chinese Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%84%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d9%84%d8%b5%d9%8a%d9%86%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "الأفلام البريطانية (British Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%84%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d9%84%d8%a8%d8%b1%d9%8a%d8%b7%d8%a7%d9%86%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "الدراما الفلبينية (Filipino Series)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%84%d8%af%d8%b1%d8%a7%d9%85%d8%a7-%d8%a7%d9%84%d9%81%d9%84%d8%a8%d9%8a%d9%86%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "الدراما التايوانية (Taiwanese Series)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%84%d8%af%d8%b1%d8%a7%d9%85%d8%a7-%d8%a7%d9%84%d8%aa%d8%a7%d9%8a%d9%88%d8%a7%d9%86%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "الدراما التايلاندية (Thai Series)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%84%d8%af%d8%b1%d8%a7%d9%85%d8%a7-%d8%a7%d9%84%d8%aa%d8%a7%d9%8a%d9%84%d8%a7%d9%86%d8%af%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "الدراما البريطانية (British Series)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%84%d8%af%d8%b1%d8%a7%d9%85%d8%a7-%d8%a7%d9%84%d8%a8%d8%b1%d9%8a%d8%b7%d8%a7%d9%86%d9%8a%d8%a9/",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "الأفلام الهندية (Indian Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%84%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d9%84%d9%87%d9%86%d8%af%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "الأفلام التركية (Turkish Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%84%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d9%84%d8%aa%d8%b1%d9%83%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "الأفلام الفرنسية (French Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%84%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d9%84%d9%81%d8%b1%d9%86%d8%b3%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "الأفلام الإسبانية (Spanish Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%84%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d9%84%d8%a5%d8%b3%d8%a8%d8%a7%d9%86%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "الأفلام الألمانية (German Movies)",
        "url": f"{BASE_URL}/category/%d8%a7%d9%84%d8%a3%d9%81%d9%84%d8%a7%d9%85-%d8%a7%d9%84%d8%a3%d9%84%d9%85%d8%a7%d9%86%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    # Main Genres
    {
        "title": "أفلام ومسلسلات أكشن (Action)",
        "url": f"{BASE_URL}/genre/%d8%a3%d9%83%d8%b4%d9%86/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات إثارة (Thriller)",
        "url": f"{BASE_URL}/genre/%d8%a5%d8%ab%d8%a7%d8%b1%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات رعب (Horror)",
        "url": f"{BASE_URL}/genre/%d8%b1%d8%b9%d8%a8/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات كوميديا (Comedy)",
        "url": f"{BASE_URL}/genre/%d9%83%d9%88%d9%85%d9%8a%d8%af%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات دراما (Drama)",
        "url": f"{BASE_URL}/genre/%d8%af%d8%b1%d8%a7%d9%85%d8%a7/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات رومانسي (Romance)",
        "url": f"{BASE_URL}/genre/%d8%b1%d9%88%d9%85%d8%a7%d9%86%d8%b3%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "خيال علمي وفانتازيا (Sci-Fi & Fantasy)",
        "url": f"{BASE_URL}/genre/%d8%ae%d9%8a%d8%a7%d9%84-%d8%b9%d9%84%d9%85%d9%8a-%d9%88%d9%81%d8%a7%d9%86%d8%aa%d8%a7%d8%b2%d9%8a%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات غموض (Mystery)",
        "url": f"{BASE_URL}/genre/%d8%ba%d9%85%d9%88%d8%b6/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات جريمة (Crime)",
        "url": f"{BASE_URL}/genre/%d8%ac%d8%b1%d9%8a%d9%85%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات مغامرة (Adventure)",
        "url": f"{BASE_URL}/genre/%d9%85%d8%ba%d8%a7%d9%85%d8%b1%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات عائلية (Family)",
        "url": f"{BASE_URL}/genre/%d8%b9%d8%a7%d8%a6%d9%84%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "رسوم متحركة (Animation)",
        "url": f"{BASE_URL}/genre/%d8%b1%d8%b3%d9%88%d9%85-%d9%85%d8%aa%d8%ad%d8%b1%d9%83%d8%a9/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات حربية (War)",
        "url": f"{BASE_URL}/genre/%d8%ad%d8%b1%d8%a8%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات وثائقية (Documentary)",
        "url": f"{BASE_URL}/genre/%d9%88%d8%ab%d8%a7%d8%a6%d9%82%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "أفلام ومسلسلات تاريخية (History)",
        "url": f"{BASE_URL}/genre/%d8%aa%d8%a7%d8%b1%d9%8a%d8%ae%d9%8a/",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
]


def get_categories():
    return CATEGORIES


def get_items_list(category_url):
    items = []
    try:
        category_url = _absolute_url(category_url)
        write_log(f"5TV fetching items: {category_url}")
        resp = session.get(category_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            return items

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")

        cards = soup.find_all(
            "article",
            class_=lambda c: c and any(k in str(c) for k in (
                "ftv-home-poster-card", "ftv-tax-card")),
        )
        seen_urls = set()

        for card in cards:
            a_tag = card.find("a", href=True)
            if not a_tag or not a_tag.get("href"):
                continue

            href = _absolute_url(a_tag["href"])
            if href in seen_urls:
                continue
            seen_urls.add(href)

            # Title
            t_el = card.find(class_=re.compile(
                r"title|info", re.I)) or card.find(["h2", "h3"])
            title = t_el.get_text(" ", strip=True) if t_el else ""
            img_tag = card.find("img")
            if not title and img_tag:
                title = img_tag.get("alt", "")
            if not title and a_tag:
                title = a_tag.get(
                    "aria-label") or a_tag.get_text(" ", strip=True)
            if not title:
                continue

            # Poster
            poster = ""
            if img_tag:
                poster = img_tag.get("src") or img_tag.get("data-src") or ""
            if poster:
                poster = _absolute_url(poster)

            # Year
            year = ""
            y_el = card.find(class_=re.compile(r"year", re.I))
            if y_el:
                year = y_el.get_text(strip=True)
            if not year:
                year_match = re.search(r"\b(19\d{2}|20\d{2})\b", title)
                year = year_match.group(1) if year_match else ""

            # Quality
            quality = "HD"
            q_el = card.find(class_=re.compile(r"quality", re.I))
            if q_el:
                quality = q_el.get_text(strip=True).upper()
            else:
                q_match = re.search(
                    r"\b(1080p|720p|480p|2160p|4K|BluRay|WEB-DL|HDCAM|CAM)\b", title, re.I)
                if q_match:
                    quality = q_match.group(1).upper()

            # Determine type
            item_type = "series" if any(k in href for k in ("/series/", "/tv/")) or any(
                w in title for w in ("مسلسل", "دراما", "الحلقة", "موسم")
            ) else "movie"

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
        current_page = 1
        page_match = re.search(r"/page/(\d+)", category_url)
        if page_match:
            current_page = int(page_match.group(1))

        # Check for next page
        next_page_num = current_page + 1
        next_url = None

        # Look in page links
        for a in soup.find_all("a", href=True):
            h = a["href"]
            if f"/page/{next_page_num}/" in h or f"/page/{next_page_num}" in h:
                next_url = _absolute_url(h)
                break
            if any(w in a.get_text() for w in ("التالي", "next", "Next")) and "/page/" in h:
                next_url = _absolute_url(h)
                break

        # If not explicitly found in markup but cards filled page (usually 24 items), synthesize next page url
        if not next_url and len(cards) >= 20:
            clean_base = re.sub(r"/page/\d+.*", "", category_url).rstrip("/")
            next_url = f"{clean_base}/page/{next_page_num}/"

        if next_url:
            items.append({
                "type": "pagination",
                "direction": "next",
                "title": "الصفحة التالية »",
                "url": next_url,
            })

    except Exception as e:
        write_log(f"5TV get_items_list error: {e}")

    return items


def get_series_episodes(series_url):
    episodes = []
    try:
        series_url = _absolute_url(series_url)
        write_log(f"5TV fetching episodes for: {series_url}")
        resp = session.get(series_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            return episodes

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")

        # Check season panels
        panels = soup.find_all(
            "div", class_=lambda c: c and "season-panel" in str(c))
        tabs = soup.find_all(
            "button", class_=lambda c: c and "season-tab" in str(c))
        season_names = [t.get_text(" ", strip=True)
                        for t in tabs] if tabs else []

        seen_eps = set()

        if panels:
            for idx, p in enumerate(panels):
                s_name = season_names[idx] if idx < len(
                    season_names) else f"الموسم {idx+1}"
                cards = p.find_all(
                    "a", class_=lambda c: c and "episode-card" in str(c) and "play" not in str(c))
                if not cards:
                    cards = p.find_all("a", class_="ftv-series-episode-card")

                for c in cards:
                    href = _absolute_url(c["href"])
                    if href in seen_eps:
                        continue
                    seen_eps.add(href)

                    ep_num = c.find("strong").get_text(
                        " ", strip=True) if c.find("strong") else ""
                    ep_desc = ""
                    for sm in c.find_all("small"):
                        if not sm.has_attr("hidden"):
                            t = sm.get_text(" ", strip=True)
                            if t and "المشاهدة" not in t and "الآن" not in t:
                                ep_desc = t
                                break

                    ep_title = ep_desc if ep_desc else (
                        f"{s_name} - {ep_num}" if ep_num else f"{s_name} الحلقة")
                    episodes.append({
                        "title": ep_title,
                        "url": href,
                        "poster": "",
                        "backdrop": "",
                        "type": "episode",
                    })
        else:
            cards = soup.find_all(
                "a", class_=lambda c: c and "episode-card" in str(c) and "play" not in str(c))
            if not cards:
                cards = soup.find_all("a", class_="ftv-series-episode-card")

            for c in cards:
                href = _absolute_url(c["href"])
                if href in seen_eps:
                    continue
                seen_eps.add(href)

                ep_num = c.find("strong").get_text(
                    " ", strip=True) if c.find("strong") else ""
                ep_desc = ""
                for sm in c.find_all("small"):
                    if not sm.has_attr("hidden"):
                        t = sm.get_text(" ", strip=True)
                        if t and "المشاهدة" not in t and "الآن" not in t:
                            ep_desc = t
                            break

                ep_title = ep_desc if ep_desc else (ep_num or "الحلقة")
                episodes.append({
                    "title": ep_title,
                    "url": href,
                    "poster": "",
                    "backdrop": "",
                    "type": "episode",
                })

    except Exception as e:
        write_log(f"5TV get_series_episodes error: {e}")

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
        movie_url = _absolute_url(movie_url)
        write_log(f"5TV fetching details: {movie_url}")
        resp = session.get(movie_url, headers=get_headers(), timeout=12)
        if resp.status_code != 200:
            return details

        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.content, "html.parser")

        hero = soup.find(class_=lambda c: c and "ftv-content-hero__inner" in str(c)) or soup

        # Title
        t_el = hero.find(class_=lambda c: c and "ftv-content-hero__title" in str(c)) or hero.find("h1") or soup.find("h1")
        title = t_el.get_text(strip=True) if t_el else ""
        if not title and soup.title:
            title = soup.title.get_text(strip=True).split("|")[0].strip()
        details["title"] = title

        # Poster
        poster = ""
        p_img = hero.find(class_=lambda c: c and "ftv-content-hero__poster" in str(c))
        if p_img:
            img_tag = p_img.find("img")
            if img_tag:
                poster = img_tag.get("src") or img_tag.get("data-src") or ""
        if not poster:
            for img in soup.find_all("img"):
                cls = img.get("class", [])
                if "logo" not in str(cls).lower():
                    src = img.get("src") or img.get("data-src")
                    if src and "logo" not in src.lower() and ("uploads" in src or "poster" in src):
                        poster = src
                        break
        if not poster:
            meta_img = soup.find("meta", property="og:image")
            if meta_img and meta_img.get("content"):
                poster = meta_img["content"]
        details["poster"] = _absolute_url(poster)

        # Backdrop
        backdrop = ""
        hero_outer = soup.find(class_=lambda c: c and "ftv-content-hero" in str(c))
        if hero_outer and hero_outer.get("style"):
            bd_m = re.search(r"--ftv-backdrop:\s*url\(['\"]?([^'\")]+)['\"]?\)", hero_outer["style"])
            if bd_m:
                backdrop = bd_m.group(1).strip()
        if not backdrop:
            bd_match = re.search(
                r"--ftv-backdrop:\s*url\(['\"]?([^'\")]+)['\"]?\)", resp.text)
            if bd_match:
                backdrop = bd_match.group(1).strip()
        if not backdrop:
            backdrop = details["poster"]
        details["backdrop"] = _absolute_url(backdrop)

        # Year
        year_el = hero.find(class_=lambda c: c and "ftv-content-hero__year" in str(c)) or soup.find(class_=re.compile(r"year", re.I))
        if year_el:
            details["year"] = year_el.get_text(strip=True)
        else:
            ym = re.search(r"\b(19\d{2}|20\d{2})\b", title)
            details["year"] = ym.group(1) if ym else ""

        # Quality
        q_el = hero.find(class_=lambda c: c and ("ftv-content-chip--quality" in str(c) or "quality" in str(c))) or soup.find(class_=re.compile(r"quality", re.I))
        if q_el:
            details["quality"] = q_el.get_text(strip=True).upper()
        else:
            qm = re.search(
                r"\b(1080p|720p|480p|2160p|4K|BluRay|WEB-DL|HDCAM|CAM)\b", title, re.I)
            details["quality"] = qm.group(1).upper() if qm else "HD"

        # Genres and categories
        genres = []
        for g in hero.find_all(class_=lambda c: c and any(k in str(c) for k in ("ftv-content-chip--genre", "ftv-content-chip--category"))):
            txt = g.get_text(strip=True)
            if txt and txt not in genres:
                genres.append(txt)
        if not genres:
            genres = [
                g.get_text(strip=True)
                for g in soup.find_all(class_=re.compile(r"chip--genre|genre", re.I))
                if g.get_text(strip=True)
            ]
        details["meta"] = ", ".join(dict.fromkeys(genres)) if genres else ""

        # Plot
        plot_el = hero.find(class_=lambda c: c and "ftv-content-hero__description" in str(c)) or soup.find(class_=re.compile(
            r"description|story|overview|synopsis", re.I))
        if plot_el:
            details["plot"] = plot_el.get_text(" ", strip=True)
        else:
            meta_desc = soup.find("meta", property="og:description") or soup.find(
                "meta", attrs={"name": "description"})
            if meta_desc and meta_desc.get("content"):
                details["plot"] = meta_desc["content"].strip()

        seen_links = set()

        # Watch tabs
        tabs = soup.find_all(
            "button", class_=lambda c: c and "watch-tab" in str(c))
        for t in tabs:
            u = t.get("data-server-url")
            if not u:
                continue
            u = _absolute_url(u)
            if u in seen_links:
                continue
            seen_links.add(u)

            name_el = t.find("strong")
            q_elem = t.find("small")
            srv_name = name_el.get_text(strip=True) if name_el else "Server"
            srv_q = q_elem.get_text(strip=True) if q_elem else ""
            label = f"{srv_name} ({srv_q})" if srv_q else srv_name
            write_log(f"5TV found watch link: [{label}] -> {u}")

            details["options"].append({
                "quality": label,
                "watch_url": u,
                "download_url": None,
                "size": "سيرفر مشاهدة",
            })

        # Iframes in player
        for ifr in soup.find_all("iframe"):
            src = ifr.get("src") or ifr.get("data-src")
            if src:
                src = _absolute_url(src)
                if src not in seen_links and "http" in src:
                    seen_links.add(src)
                    write_log(
                        f"5TV found iframe link: [Iframe Player] -> {src}")
                    details["options"].append({
                        "quality": "Iframe Player",
                        "watch_url": src,
                        "download_url": None,
                        "size": "سيرفر مشاهدة",
                    })

        # Download modal / list
        dl_servers = soup.find_all(
            "article", class_=lambda c: c and "download-server" in str(c))
        for dl in dl_servers:
            info_el = dl.find(class_=lambda c: c and "info" in str(c))
            info = " ".join(info_el.get_text().split()) if info_el else "تحميل"
            a_dl = dl.find("a", href=True)
            if a_dl and a_dl.get("href"):
                dl_url = _absolute_url(a_dl["href"])
                if dl_url not in seen_links:
                    seen_links.add(dl_url)
                    write_log(f"5TV found download link: [{info}] -> {dl_url}")
                    details["options"].append({
                        "quality": f"Download ({info})",
                        "watch_url": dl_url,
                        "download_url": dl_url,
                        "size": "تحميل",
                    })

        write_log(
            f"5TV ItemDetailScreen loaded {len(details['options'])} options for '{details['title']}'")

    except Exception as e:
        write_log(f"5TV get_movie_details error: {e}")

    return details


def get_video_stream_url(watch_page_url):
    try:
        write_log(f"5TV resolving watch link: {watch_page_url}")
        parser = LiteUrlParser(session)
        resolved = parser.resolve(watch_page_url)
        if resolved:
            s_url = resolved.get("stream_url") if isinstance(
                resolved, dict) else resolved
            write_log(f"5TV watch link successfully resolved: {s_url}")
            return resolved
        else:
            write_log(
                f"5TV watch link resolution FAILED (unsupported or broken): {watch_page_url}")
    except Exception as e:
        write_log(f"5TV get_video_stream_url error: {e} for {watch_page_url}")
    return watch_page_url


def get_direct_file_url(download_page_url):
    try:
        write_log(f"5TV resolving download link: {download_page_url}")
        parser = LiteUrlParser(session)
        resolved = parser.resolve(download_page_url)
        if resolved and isinstance(resolved, dict):
            direct = resolved.get("stream_url", download_page_url)
            write_log(f"5TV download link successfully resolved: {direct}")
            return direct
        else:
            write_log(
                f"5TV direct download link returned as-is: {download_page_url}")
    except Exception as e:
        write_log(
            f"5TV get_direct_file_url error: {e} for {download_page_url}")
    return download_page_url


resolve_watch_link = get_video_stream_url
resolve_download_link = get_direct_file_url


def get_search_url(query):
    if not query:
        return ""
    return f"{BASE_URL}/search/?q={urllib.parse.quote(str(query).strip())}"


def search(query):
    url = get_search_url(query)
    return get_items_list(url) if url else []
