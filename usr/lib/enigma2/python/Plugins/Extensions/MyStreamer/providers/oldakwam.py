# -*- coding: utf-8 -*-
import html
import re
import urllib.parse
import requests

from ..config import get_current_user_agent, write_log

BASE_URL = "https://old.akwam.ss"

session = requests.Session()
adapter = requests.adapters.HTTPAdapter(
    pool_connections=10, pool_maxsize=10, max_retries=3)
session.mount("http://", adapter)
session.mount("https://", adapter)


def _safe_url(url):
    if not url:
        return ""
    try:
        parts = urllib.parse.urlsplit(url)
        path = urllib.parse.quote(urllib.parse.unquote(parts.path))
        query = urllib.parse.quote(
            urllib.parse.unquote(parts.query), safe='=&?/')
        return urllib.parse.urlunsplit((parts.scheme, parts.netloc, path, query, parts.fragment))
    except Exception:
        return url


def get_headers(referer=None):
    ref = _safe_url(referer) if referer else f"{BASE_URL}/"
    return {
        "User-Agent": get_current_user_agent(),
        "Referer": ref,
        "Accept-Language": "ar,en-US;q=0.7,en;q=0.3",
    }


def clean_title(title):
    if not title:
        return ""
    t = str(title).strip()
    t = re.sub(
        r"[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]", " ", t)
    t = html.unescape(t)
    return t.strip()


CATEGORIES = [
    {
        "title": "الأفلام العربية (Arabic Movies)",
        "url": f"{BASE_URL}/cat/155/الأفلام-العربية",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "المسلسلات العربية (Arabic Series)",
        "url": f"{BASE_URL}/cat/80/المسلسلات-العربية",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "الأفلام الاجنبية (Foreign Movies)",
        "url": f"{BASE_URL}/cat/156/الأفلام-الاجنبية",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "المسلسلات الاجنبية (Foreign Series)",
        "url": f"{BASE_URL}/cat/166/المسلسلات-الاجنبية",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "الافلام الهندية (Indian Movies)",
        "url": f"{BASE_URL}/cat/168/الافلام-الهندية",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "المسلسلات المدبلجة (Dubbed Series)",
        "url": f"{BASE_URL}/cat/190/المسلسلات-المدبلجة",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "البرامج التلفزيونية (TV Shows)",
        "url": f"{BASE_URL}/cat/81/البرامج-التلفزيونية",
        "type": "series",
        "logo": "cat_tvshow_logo.png",
    },
    {
        "title": "المسلسلات الاسيوية (Asian Series)",
        "url": f"{BASE_URL}/cat/185/المسلسلات-الاسيوية",
        "type": "series",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "المصارعة الحرة (WWE / Wrestling)",
        "url": f"{BASE_URL}/cat/88/المصارعة-الحرة",
        "type": "movie",
        "logo": "cat_mix_logo.png",
    },
    {
        "title": "الانمي (Anime)",
        "url": f"{BASE_URL}/cat/83/الانمي",
        "type": "series",
        "logo": "cat_mix_logo.png",
    },
    {
        "title": "مسرحيات (Plays)",
        "url": f"{BASE_URL}/cat/149/مسرحيات",
        "type": "movie",
        "logo": "cat_mix_logo.png",
    },
    {
        "title": "اسلاميات و اناشيد (Islamic)",
        "url": f"{BASE_URL}/cat/84/اسلاميات-و-اناشيد",
        "type": "movie",
        "logo": "cat_mix_logo.png",
    },
    {
        "title": "افلام وثائقية (Documentaries)",
        "url": f"{BASE_URL}/cat/94/افلام-وثائقية",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "اخرى (Other)",
        "url": f"{BASE_URL}/cat/98/اخرى",
        "type": "movie",
        "logo": "cat_mix_logo.png",
    },
]


def get_categories():
    return CATEGORIES


def get_search_url(query):
    if not query:
        return ""
    q_clean = urllib.parse.quote(str(query).strip())
    return f"{BASE_URL}/search/{q_clean}"


def get_items_list(category_url):
    write_log(f"OldAkwam fetching items from: {category_url}")
    items = []
    real_url = _safe_url(category_url)
    try:
        r = session.get(real_url, headers=get_headers(),
                        timeout=12, verify=False)
        if r.status_code != 200:
            write_log(f"OldAkwam items fetch error: status {r.status_code}")
            return items

        content = r.text

        # Parse subject boxes
        pattern = r'<div class="subject_box[^"]*"[^>]*>\s*<a\s+href="([^"]+)"[^>]*>.*?<img\s+src="([^"]+)".*?<div class="subject_title[^"]*">\s*<h3>([^<]+)</h3>(?:.*?<span class="desc">([^<]*)</span>)?'
        for m in re.finditer(pattern, content, re.DOTALL):
            item_url = m.group(1).strip()
            poster = m.group(2).strip()
            raw_title = clean_title(m.group(3))
            desc = clean_title(m.group(4)) if m.group(4) else ""

            # Check if series
            is_series = False
            if any(k in raw_title for k in ("مسلسل", "موسم", "برنامج", "انمي", "أنمي")):
                is_series = True
            elif any(k in category_url for k in ("/cat/80/", "/cat/166/", "/cat/190/", "/cat/81/", "/cat/185/", "/cat/83/")):
                is_series = True

            year = "N/A"
            y_m = re.search(r"\b(19\d{2}|20\d{2})\b", raw_title)
            if y_m:
                year = y_m.group(1)

            qual = "HD"
            for q in ("1080p", "1080P", "720p", "720P", "480p", "480P", "WEB-DL", "BluRay", "HD"):
                if q.lower() in raw_title.lower() or q.lower() in desc.lower():
                    qual = q
                    break

            items.append({
                "title": raw_title,
                "url": item_url,
                "poster": poster,
                "backdrop": poster,
                "type": "series" if is_series else "movie",
                "year": year,
                "quality": qual,
                "desc": desc,
            })

        # Check for tags_box (search results layout on Old Akwam)
        if not items:
            tags_matches = re.finditer(
                r"<div class=['\"]tags_box['\"][^>]*>\s*<a\s+href=['\"]([^'\"]+)['\"][^>]*>.*?style=['\"][^'\"]*background-image:\s*url\(([^)]+)\)[^'\"]*['\"].*?<h[123][^>]*>([^<]+)</h[123]>",
                content,
                re.DOTALL
            )
            for m in tags_matches:
                item_url = m.group(1).strip()
                poster = m.group(2).strip().strip("'\"")
                raw_title = clean_title(m.group(3))
                is_series = any(k in raw_title for k in ("مسلسل", "موسم", "برنامج", "انمي", "أنمي"))

                year = "N/A"
                y_m = re.search(r"\b(19\d{2}|20\d{2})\b", raw_title)
                if y_m:
                    year = y_m.group(1)

                qual = "HD"
                for q in ("1080p", "1080P", "720p", "720P", "480p", "480P", "WEB-DL", "BluRay", "HD"):
                    if q.lower() in raw_title.lower():
                        qual = q
                        break

                items.append({
                    "title": raw_title,
                    "url": item_url,
                    "poster": poster,
                    "backdrop": poster,
                    "type": "series" if is_series else "movie",
                    "year": year,
                    "quality": qual,
                    "desc": "",
                })

        # Pagination
        # Example: <a class="next" href="https://old.akwam.ss/cat/155/الأفلام-العربية/page/2">التالي</a>
        next_m = re.search(
            r'<a\s+class=[\'"]next[\'"]\s+href=[\'"]([^\'"]+)[\'"]', content)
        if not next_m:
            next_m = re.search(
                r'href=[\'"]([^\'"]*page/\d+[^\'"]*)[\'"][^>]*>التالي</a>', content)
        if next_m:
            next_url = next_m.group(1).strip()
            if next_url != category_url:
                items.append({
                    "title": "الصفحة التالية >> (Next Page)",
                    "url": next_url,
                    "poster": "",
                    "type": "pagination",
                    "action": "load_more",
                })
    except Exception as e:
        write_log(f"OldAkwam get_items_list error: {e}")

    write_log(f"OldAkwam loaded {len(items)} items from {category_url}")
    return items


def get_series_episodes(series_url):
    write_log(f"OldAkwam fetching series episodes: {series_url}")
    episodes = []
    real_url = _safe_url(series_url.split("#")[0])
    try:
        r = session.get(real_url, headers=get_headers(),
                        timeout=12, verify=False)
        if r.status_code != 200:
            return episodes

        content = r.text

        # Find episode blocks
        ep_pattern = r'<div class="sub_episode_links">(.*?)</div>\s*</div>\s*</div>'
        ep_blocks = re.findall(ep_pattern, content, re.DOTALL)
        if not ep_blocks:
            ep_pattern2 = r'<div class="direct_link_box epsoide_box">(.*?)</div>\s*</div>\s*</div>'
            ep_blocks = re.findall(ep_pattern2, content, re.DOTALL)

        if ep_blocks:
            series_poster = ""
            p_m = re.search(
                r'<img[^>]*class=[\'"][^\'"]*main_img[^\'"]*[\'"][^>]*src=[\'"]([^\'"]+)[\'"]', content)
            if not p_m:
                p_m = re.search(
                    r'<a[^>]*class=[\'"][^\'"]*fancybox-thumbs[^\'"]*[\'"][^>]*href=[\'"]([^\'"]+)[\'"]', content)
            if p_m:
                series_poster = p_m.group(1).strip()

            # Akwam lists newest episode first, so reverse to have Episode 1 first
            for idx, b in enumerate(reversed(ep_blocks)):
                ep_num = idx + 1
                t_m = re.search(
                    r'<h2 class="sub_epsiode_title">\s*([^<]+)\s*</h2>', b)
                if t_m:
                    ep_title = clean_title(t_m.group(1))
                else:
                    fn_m = re.search(
                        r"<span class=['\"]sub_file_title['\"]>([^<]+)</span>", b)
                    if fn_m:
                        ep_title = clean_title(fn_m.group(1).split(
                            "-")[0].replace(".mkv", "").replace(".mp4", ""))
                    else:
                        ep_title = f"الحلقة {ep_num}"

                episodes.append({
                    "title": ep_title,
                    "url": f"{series_url.split('#')[0]}#ep_{ep_num}",
                    "poster": series_poster,
                    "series_poster": series_poster,
                    "type": "episode",
                    "rating": "N/A",
                })
    except Exception as e:
        write_log(f"OldAkwam get_series_episodes error: {e}")

    write_log(f"OldAkwam loaded {len(episodes)} episodes for {series_url}")
    return episodes


def get_movie_details(movie_url):
    write_log(f"OldAkwam fetching details: {movie_url}")
    details = {
        "title": "Old Akwam Media",
        "poster": "",
        "backdrop": "",
        "plot": "",
        "story": "",
        "meta": "",
        "category": "N/A",
        "genre": "N/A",
        "year": "N/A",
        "quality": "HD",
        "rating": "N/A",
        "options": [],
        "download_options": [],
    }

    is_episode = "#ep_" in movie_url
    target_ep_num = None
    if is_episode:
        try:
            target_ep_num = int(movie_url.split("#ep_")[1])
        except Exception:
            target_ep_num = 1

    clean_url = movie_url.split("#")[0]
    real_url = _safe_url(clean_url)
    try:
        r = session.get(real_url, headers=get_headers(),
                        timeout=12, verify=False)
        if r.status_code != 200:
            return details

        content = r.text

        # Title
        h1_m = re.search(
            r"<div class=['\"]sub_title['\"][^>]*>\s*<h1>([^<]+)</h1>", content)
        if not h1_m:
            h1_m = re.search(r"<h1[^>]*>([^<]+)</h1>", content)
        if h1_m:
            details["title"] = clean_title(h1_m.group(1))

        # Year
        y_m = re.search(r"\b(19\d{2}|20\d{2})\b", details["title"])
        if y_m:
            details["year"] = y_m.group(1)

        # Poster
        img_m = re.search(
            r'<img[^>]*class=[\'"][^\'"]*main_img[^\'"]*[\'"][^>]*src=[\'"]([^\'"]+)[\'"]', content)
        if not img_m:
            img_m = re.search(
                r'<a[^>]*class=[\'"][^\'"]*fancybox-thumbs[^\'"]*[\'"][^>]*href=[\'"]([^\'"]+)[\'"]', content)
        if not img_m:
            img_m = re.search(
                r"<div class=['\"]sub_left[^'\"]*['\"][^>]*>.*?<img[^>]*src=['\"]([^'\"]+)['\"]", content, re.DOTALL)
        if not img_m:
            img_m = re.search(
                r"<img[^>]*src=['\"](https?://old\.downet\.net/files/(?:thumbs/)?[^'\"]+)['\"]", content)
        if img_m:
            details["poster"] = img_m.group(1).strip()
            details["backdrop"] = img_m.group(1).strip()

        # Story / Plot
        desc_m = re.search(
            r"<div class=['\"]sub_desc['\"][^>]*>(.*?)</div>", content, re.DOTALL)
        if not desc_m:
            desc_m = re.search(
                r"<div class=['\"]subject_content['\"][^>]*>(.*?)</div>", content, re.DOTALL)
        if desc_m:
            raw_desc = re.sub(r"<[^>]+>", " ", desc_m.group(1))
            details["plot"] = clean_title(raw_desc)[:400]
            details["story"] = details["plot"]

        options = []
        download_options = []

        if is_episode and target_ep_num:
            # Parse episodes blocks
            ep_pattern = r'<div class="sub_episode_links">(.*?)</div>\s*</div>\s*</div>'
            ep_blocks = re.findall(ep_pattern, content, re.DOTALL)
            if not ep_blocks:
                ep_pattern2 = r'<div class="direct_link_box epsoide_box">(.*?)</div>\s*</div>\s*</div>'
                ep_blocks = re.findall(ep_pattern2, content, re.DOTALL)

            if ep_blocks:
                reversed_blocks = list(reversed(ep_blocks))
                if 1 <= target_ep_num <= len(reversed_blocks):
                    target_block = reversed_blocks[target_ep_num - 1]
                    t_m = re.search(
                        r'<h2 class="sub_epsiode_title">\s*([^<]+)\s*</h2>', target_block)
                    if t_m:
                        details["title"] += f" - {clean_title(t_m.group(1))}"

                    dl_pattern = r"<span class=['\"]sub_file_title['\"]>(.*?)</span>.*?<a[^>]*href=['\"](https?://old\.akwam\.ss/download/[^'\"]+)['\"]"
                    for fn_raw, dl_link in re.findall(dl_pattern, target_block, re.DOTALL):
                        size_m = re.search(r'<i>([^<]+)</i>', fn_raw)
                        size_str = size_m.group(1).strip() if size_m else ""
                        fn_clean = re.sub(r'<[^>]+>', '', fn_raw).strip()
                        qual = "HD"
                        for q in ("1080p", "1080P", "720p", "720P", "480p", "480P", "WEB-DL", "BluRay"):
                            if q.lower() in fn_clean.lower():
                                qual = q
                                break

                        opt = {
                            "quality": qual,
                            "size": size_str,
                            "server": "Akwam Direct",
                            "host": "downet",
                            "watch_url": dl_link,
                            "download_url": dl_link,
                        }
                        options.append(opt)
                        download_options.append(opt)
        else:
            # Movie options
            dl_pattern = r"<span class=['\"]sub_file_title['\"]>(.*?)</span>.*?<a[^>]*href=['\"](https?://old\.akwam\.ss/download/[^'\"]+)['\"]"
            for fn_raw, dl_link in re.findall(dl_pattern, content, re.DOTALL):
                size_m = re.search(r'<i>([^<]+)</i>', fn_raw)
                size_str = size_m.group(1).strip() if size_m else ""
                fn_clean = re.sub(r'<[^>]+>', '', fn_raw).strip()
                qual = "HD"
                for q in ("1080p", "1080P", "720p", "720P", "480p", "480P", "WEB-DL", "BluRay"):
                    if q.lower() in fn_clean.lower():
                        qual = q
                        break

                opt = {
                    "quality": qual,
                    "size": size_str,
                    "server": "Akwam Direct",
                    "host": "downet",
                    "watch_url": dl_link,
                    "download_url": dl_link,
                }
                options.append(opt)
                download_options.append(opt)

        details["options"] = options
        details["download_options"] = download_options
    except Exception as e:
        write_log(f"OldAkwam get_movie_details error: {e}")

    write_log(
        f"OldAkwam loaded {len(details['options'])} options for {details['title']}")
    return details


def get_video_stream_url(watch_url):
    write_log(f"OldAkwam resolving watch_url: {watch_url}")
    if not watch_url:
        return None

    # If already a direct mp4/mkv or cdn link
    if "downet.net" in watch_url or watch_url.endswith((".mp4", ".mkv", ".m3u8")):
        return f"{watch_url}#User-Agent={urllib.parse.quote(get_current_user_agent())}&Referer={BASE_URL}/"

    try:
        real_url = _safe_url(watch_url)
        # Step 1: GET to initialize cookies
        session.get(real_url, headers=get_headers(), timeout=10, verify=False)

        # Step 2: POST with XMLHttpRequest and Referer set to download page
        headers = get_headers(watch_url)
        headers["X-Requested-With"] = "XMLHttpRequest"
        resp = session.post(real_url, headers=headers,
                            timeout=12, verify=False)
        if resp.status_code == 200:
            data = resp.json()
            direct_link = data.get("direct_link")
            if direct_link:
                # normalize to https
                direct_link = direct_link.replace("http://", "https://")
                write_log(f"OldAkwam resolved direct link: {direct_link}")
                return f"{direct_link}#User-Agent={urllib.parse.quote(get_current_user_agent())}&Referer={BASE_URL}/"
    except Exception as e:
        write_log(f"OldAkwam get_video_stream_url error: {e}")

    return watch_url


def get_direct_file_url(download_url):
    return get_video_stream_url(download_url)


def search(query):
    write_log(f"OldAkwam search for: {query}")
    results = []
    if not query:
        return results

    search_url = f"{BASE_URL}/search/{str(query).strip()}"
    try:
        r = session.get(_safe_url(search_url),
                        headers=get_headers(), timeout=12, verify=False)
        if r.status_code != 200:
            return results

        content = r.text

        # 1. Check for tags_box (primary search results layout)
        tags_matches = re.finditer(
            r"<div class=['\"]tags_box['\"][^>]*>\s*<a\s+href=['\"]([^'\"]+)['\"][^>]*>.*?style=['\"][^'\"]*background-image:\s*url\(([^)]+)\)[^'\"]*['\"].*?<h[123][^>]*>([^<]+)</h[123]>",
            content,
            re.DOTALL
        )
        for m in tags_matches:
            item_url = m.group(1).strip()
            poster = m.group(2).strip().strip("'\"")
            raw_title = clean_title(m.group(3))
            is_series = any(k in raw_title for k in (
                "مسلسل", "موسم", "برنامج", "انمي", "أنمي"))

            results.append({
                "title": raw_title,
                "url": item_url,
                "poster": poster,
                "backdrop": poster,
                "type": "series" if is_series else "movie",
                "year": "N/A",
                "quality": "HD",
            })

        # 2. Fallback to subject_box if tags_box was empty
        if not results:
            pattern = r'<div class="subject_box[^"]*"[^>]*>\s*<a\s+href="([^"]+)"[^>]*>.*?<img\s+src="([^"]+)".*?<div class="subject_title[^"]*">\s*<h3>([^<]+)</h3>'
            for m in re.finditer(pattern, content, re.DOTALL):
                item_url = m.group(1).strip()
                poster = m.group(2).strip()
                raw_title = clean_title(m.group(3))
                is_series = any(k in raw_title for k in (
                    "مسلسل", "موسم", "برنامج", "انمي", "أنمي"))

                results.append({
                    "title": raw_title,
                    "url": item_url,
                    "poster": poster,
                    "backdrop": poster,
                    "type": "series" if is_series else "movie",
                    "year": "N/A",
                    "quality": "HD",
                })
    except Exception as e:
        write_log(f"OldAkwam search error: {e}")

    write_log(f"OldAkwam search found {len(results)} items")
    return results
