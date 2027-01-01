# -*- coding: utf-8 -*-
"""Esheeq (قصة عشق) Provider for MyStreamer.

Scrapes Turkish series, episodes, and movies from https://esheeq.study/.
"""

import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://esheeeq.my"

CATEGORIES = [
    {"title": "جميع المسلسلات التركية", "url": "https://esheeq.study/turk-series/"},
    {"title": "اخر الحلقات المضافة", "url": "https://esheeq.study/4hkgj1dtrw/"},
    {"title": "أفلام تركية", "url": "https://esheeq.study/category/1-movi-tr/"},
    {"title": "مسلسلات دراما", "url": "https://esheeq.study/genre/%D8%AF%D8%B1%D8%A7%D9%85%D8%A7/"},
    {"title": "مسلسلات اكشن", "url": "https://esheeq.study/genre/%D8%A7%D9%83%D8%B4%D9%86/"},
    {"title": "مسلسلات رومانسي", "url": "https://esheeq.study/genre/%D8%B1%D9%88%D9%85%D8%A7%D9%86%D8%B3%D9%8A/"},
    {"title": "مسلسلات كوميدي", "url": "https://esheeq.study/genre/%D9%83%D9%88%D9%85%D9%8A%D8%AF%D9%8A/"},
    {"title": "مسلسلات اثارة", "url": "https://esheeq.study/genre/%D8%A7%D8%AB%D8%A7%D8%B1%D8%A9/"},
    {"title": "مسلسلات تاريخي", "url": "https://esheeq.study/genre/%D8%AA%D8%A7%D8%B1%D9%8A%D8%AE%D9%8A/"},
    {"title": "مسلسلات عائلي", "url": "https://esheeq.study/genre/%D8%B9%D8%A7%D8%A6%D9%84%D9%8A/"},
    {"title": "مسلسلات جريمة", "url": "https://esheeq.study/genre/%D8%AC%D8%B1%D9%8A%D9%85%D8%A9/"},
    {"title": "مسلسلات غموض", "url": "https://esheeq.study/genre/%D8%BA%D9%85%D9%88%D8%B6/"},
    {"title": "مسلسلات مغامرة", "url": "https://esheeq.study/genre/%D9%85%D8%BA%D8%A7%D9%85%D8%B1%D8%A9/"},
    {"title": "مسلسلات حرب", "url": "https://esheeq.study/genre/%D8%AD%D8%B1%D8%A8/"},
]

SERVER_NAMES = {
    "vdesk": "VDesk (سيرفر 1)",
    "cdnplus": "CDNPlus (سيرفر 2)",
    "mp4plus": "MP4Plus (سيرفر 3)",
    "anafast": "AnaFast (سيرفر 4)",
    "ok.ru": "OK.ru (سيرفر OK)",
    "vidspeed": "VidSpeed",
    "vidoba": "Vidoba",
    "uqload": "Uqload",
    "dood": "Doodstream",
    "streamtape": "Streamtape",
    "mixdrop": "Mixdrop",
}


def _get_server_label(url, index=1):
    domain = urllib.parse.urlparse(url).netloc.lower()
    for host_key, label in SERVER_NAMES.items():
        if host_key in domain:
            return label
    if "esheeq" in domain and "emb=true" in url:
        return f"سيرفر بديل {index}"
    clean_host = domain.replace("www.", "").split(".")[0].capitalize()
    return f"{clean_host} ({index})"


class EsheeqProvider:
    def __init__(self):
        self.session = requests.Session()
        self.url_parser = LiteUrlParser(self.session)

    def get_headers(self):
        return {
            "User-Agent": get_current_user_agent(),
            "Referer": "https://esheeq.study/",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "ar,en-US;q=0.7,en;q=0.3",
        }

    def get_categories(self):
        return CATEGORIES

    def get_items_list(self, category_url):
        items = []
        try:
            write_log(f"Esheeq fetching items: {category_url}")
            resp = self.session.get(
                category_url, headers=self.get_headers(), timeout=8)
            if resp.status_code != 200:
                return items

            resp.encoding = "utf-8"
            soup = BeautifulSoup(resp.content, "html.parser")

            # Find all item cards
            cards = soup.find_all("article", class_=["post", "postEp"])
            if not cards:
                cards = soup.find_all("div", class_="block-post")

            seen_urls = set()
            for card in cards:
                a_tag = card.find("a", href=True)
                if not a_tag:
                    continue

                href = urllib.parse.urljoin(BASE_URL, a_tag["href"])
                if href in seen_urls:
                    continue
                seen_urls.add(href)

                # Extract title with proper UTF-8 decoding
                title = a_tag.get("title") or ""
                if not title:
                    title_elem = card.find(class_="title")
                    title = title_elem.get_text(
                        strip=True) if title_elem else a_tag.get_text(strip=True)
                title = title.strip()
                if not title:
                    continue

                # Extract poster
                img_tag = card.find("img")
                poster = ""
                if img_tag:
                    poster = img_tag.get(
                        "data-image") or img_tag.get("src") or ""
                    if poster.startswith("data:"):
                        poster = img_tag.get("data-image") or ""
                if poster:
                    poster = urllib.parse.urljoin(BASE_URL, poster)

                # Determine item type
                if "/series/" in href:
                    item_type = "series"
                elif "/watch/" in href:
                    item_type = "movie"
                else:
                    item_type = "series" if any(
                        k in title for k in ("مسلسل", "موسم")) else "movie"

                # Extract year if present in title
                year_match = re.search(r"\b(19\d{2}|20\d{2})\b", title)
                year = year_match.group(1) if year_match else ""

                items.append({
                    "title": title,
                    "url": href,
                    "poster": poster,
                    "backdrop": poster,
                    "type": item_type,
                    "year": year,
                    "quality": "HD",
                    "rating": "N/A",
                    "thumb_alt": title,
                })

            # Handle pagination
            pag = soup.find("div", class_="pagination") or soup.find(
                "ul", class_="page-numbers")
            if pag:
                # Previous page
                prev_tag = pag.find("a", class_=lambda c: c and "prev" in c)
                if prev_tag and prev_tag.get("href"):
                    prev_url = urllib.parse.urljoin(
                        category_url, prev_tag["href"])
                    items.insert(0, {
                        "type": "pagination",
                        "direction": "prev",
                        "title": "« الصفحة السابقة",
                        "url": prev_url,
                    })

                # Next page
                next_tag = pag.find("a", class_=lambda c: c and "next" in c)
                if next_tag and next_tag.get("href"):
                    next_url = urllib.parse.urljoin(
                        category_url, next_tag["href"])
                    items.append({
                        "type": "pagination",
                        "direction": "next",
                        "title": "الصفحة التالية »",
                        "url": next_url,
                    })

        except Exception as e:
            write_log(f"Esheeq get_items_list error: {e}")

        return items

    def get_series_episodes(self, series_url):
        episodes = []
        try:
            write_log(f"Esheeq fetching episodes for: {series_url}")
            resp = self.session.get(
                series_url, headers=self.get_headers(), timeout=8)
            if resp.status_code != 200:
                return episodes

            resp.encoding = "utf-8"
            soup = BeautifulSoup(resp.content, "html.parser")

            # Extract series title
            h1 = soup.find("h1") or soup.find("div", class_="title")
            series_title = h1.get_text(strip=True) if h1 else ""
            if not series_title and soup.title:
                series_title = soup.title.get_text(
                    strip=True).split("-")[0].strip()

            # Series poster & backdrop
            poster_tag = soup.find(
                "div", class_=["poster", "posterThumb", "imgBg", "imgSer"])
            series_poster = ""
            if poster_tag:
                img = poster_tag.find("img")
                if img:
                    series_poster = img.get(
                        "data-image") or img.get("src") or ""
                    if series_poster.startswith("data:"):
                        series_poster = img.get("data-image") or ""
            if series_poster:
                series_poster = urllib.parse.urljoin(BASE_URL, series_poster)

            # Find all episode watch links
            ep_blocks = soup.find_all("div", class_="block-post")
            seen_urls = set()

            for block in ep_blocks:
                a_tag = block.find("a", href=lambda h: h and "/watch/" in h)
                if not a_tag:
                    continue

                ep_url = urllib.parse.urljoin(BASE_URL, a_tag["href"])
                if ep_url in seen_urls:
                    continue
                seen_urls.add(ep_url)

                # Episode title
                ep_title = a_tag.get("title") or ""
                num_div = block.find(class_="episodeNum")
                if num_div:
                    num_text = num_div.get_text(" ", strip=True)
                    if num_text and not ep_title:
                        ep_title = f"{series_title} - {num_text}"
                if not ep_title:
                    ep_title = a_tag.get_text(strip=True)
                ep_title = ep_title.strip()

                # Episode poster
                ep_img = block.find("img")
                ep_poster = ""
                if ep_img:
                    ep_poster = ep_img.get(
                        "data-image") or ep_img.get("src") or ""
                    if ep_poster.startswith("data:"):
                        ep_poster = ep_img.get("data-image") or ""
                if ep_poster:
                    ep_poster = urllib.parse.urljoin(BASE_URL, ep_poster)
                else:
                    ep_poster = series_poster

                episodes.append({
                    "title": ep_title,
                    "url": ep_url,
                    "poster": ep_poster,
                    "backdrop": series_poster,
                    "type": "episode",
                    "series_title": series_title,
                    "series_poster": series_poster,
                    "series_backdrop": series_poster,
                })

            # Fallback if ep_blocks didn't capture episodes
            if not episodes:
                for a_tag in soup.find_all("a", href=lambda h: h and "/watch/" in h):
                    ep_url = urllib.parse.urljoin(BASE_URL, a_tag["href"])
                    if ep_url in seen_urls:
                        continue
                    seen_urls.add(ep_url)

                    ep_title = a_tag.get("title") or a_tag.get_text(strip=True)
                    episodes.append({
                        "title": ep_title,
                        "url": ep_url,
                        "poster": series_poster,
                        "backdrop": series_poster,
                        "type": "episode",
                        "series_title": series_title,
                        "series_poster": series_poster,
                        "series_backdrop": series_poster,
                    })

        except Exception as e:
            write_log(f"Esheeq get_series_episodes error: {e}")

        return episodes

    def get_movie_details(self, movie_url):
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
            # Single fast HTTP request to see_url (contains title, poster, plot, genres, and iframes)
            see_url = movie_url if movie_url.endswith(
                "/see/") else (movie_url.rstrip("/") + "/see/")
            write_log(f"Esheeq fetching details: {see_url}")
            resp = self.session.get(
                see_url, headers=self.get_headers(), timeout=8)
            resp.encoding = "utf-8"
            soup = BeautifulSoup(resp.content, "html.parser")

            # Fallback to main movie URL only if see page failed or had no iframes
            if resp.status_code != 200 or not soup.find_all("iframe"):
                write_log(f"Esheeq fallback to main movie page: {movie_url}")
                resp_main = self.session.get(
                    movie_url, headers=self.get_headers(), timeout=8)
                resp_main.encoding = "utf-8"
                soup_main = BeautifulSoup(resp_main.content, "html.parser")
            else:
                soup_main = soup

            # Title
            h1 = soup_main.find("h1") or soup.find("h1") or soup_main.find("div", class_="title")
            title = h1.get_text(strip=True) if h1 else ""
            if not title and soup_main.title:
                title = soup_main.title.get_text(strip=True).split("-")[0].strip()
            details["title"] = title

            # Poster
            poster_elem = soup_main.find(
                "div", class_=["poster", "posterThumb", "imgBg", "imgSer"])
            if not poster_elem:
                poster_elem = soup.find(
                    "div", class_=["poster", "posterThumb", "imgBg", "imgSer"])
            if poster_elem:
                img = poster_elem.find("img")
                if img:
                    poster = img.get("data-image") or img.get("src") or ""
                    if poster.startswith("data:"):
                        poster = img.get("data-image") or ""
                    details["poster"] = urllib.parse.urljoin(BASE_URL, poster)
                    details["backdrop"] = details["poster"]

            # Genres, categories, actors
            genres = [a.get_text(strip=True) for a in soup_main.find_all(
                "a", href=lambda h: h and "/genre/" in h)]
            actors = [a.get_text(strip=True) for a in soup_main.find_all(
                "a", href=lambda h: h and "/actor/" in h)]

            # Year extraction
            year_match = re.search(r"\b(19\d{2}|20\d{2})\b", title)
            if year_match:
                details["year"] = year_match.group(1)

            # Metadata line
            meta_parts = []
            if details["year"]:
                meta_parts.append(details["year"])
            if genres:
                meta_parts.extend(genres[:3])
            details["meta"] = " • ".join(
                meta_parts) if meta_parts else "تركي • HD"

            # Synopsis / Plot
            plot_elem = soup_main.find("div", class_=["info", "storyInfo", "desc"]) or soup.find(
                "div", class_=["info", "storyInfo", "desc"])
            if plot_elem:
                details["plot"] = plot_elem.get_text(strip=True)
            elif actors:
                details["plot"] = f"بطولة: {', '.join(actors[:5])}"

            # Parse watching server iframes from see page
            seen_embeds = set()
            index = 1
            for ifr in soup.find_all("iframe"):
                src = ifr.get("src")
                if not src or src in seen_embeds:
                    continue
                seen_embeds.add(src)

                # Normalize protocol-relative URLs
                if src.startswith("//"):
                    src = "https:" + src

                server_label = _get_server_label(src, index)
                details["options"].append({
                    "quality": server_label,
                    "watch_url": src,
                    "download_url": None,
                    "size": "سيرفر مشاهدة",
                })
                index += 1

        except Exception as e:
            write_log(f"Esheeq get_movie_details error: {e}")

        return details

    def get_video_stream_url(self, watch_url):
        try:
            write_log(f"Esheeq resolving stream: {watch_url}")
            res = self.url_parser.resolve(watch_url)
            if isinstance(res, dict):
                if not res.get("referer"):
                    res["referer"] = "https://esheeq.study/"
                return res
            if res:
                return {"type": "mp4", "stream_url": res, "referer": "https://esheeq.study/"}
            return None
        except Exception as e:
            write_log(f"Esheeq get_video_stream_url error: {e}")
            return None

    def get_direct_file_url(self, download_url):
        return self.get_video_stream_url(download_url)


# Module-level instances for MyStreamer contract
_provider_instance = EsheeqProvider()


def get_headers():
    return _provider_instance.get_headers()


def get_categories():
    return _provider_instance.get_categories()


def get_items_list(category_url):
    return _provider_instance.get_items_list(category_url)


def get_series_episodes(series_url):
    return _provider_instance.get_series_episodes(series_url)


def get_movie_details(movie_url):
    return _provider_instance.get_movie_details(movie_url)


def get_video_stream_url(watch_url):
    return _provider_instance.get_video_stream_url(watch_url)


def get_direct_file_url(download_url):
    return _provider_instance.get_direct_file_url(download_url)


def get_search_url(query):
    if not query:
        return ""
    return f"{BASE_URL}/?s={urllib.parse.quote(str(query).strip())}"


def search(query):
    url = get_search_url(query)
    return get_items_list(url) if url else []
