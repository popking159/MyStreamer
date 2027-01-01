# -*- coding: utf-8 -*-
"""
MyStreamer Backdrop Resolver & Cropper
Fetches and prepares widescreen backdrops (1920x600) for ItemDetailScreen:
- For TV shows/series/episodes: Searches TVMaze using API key "6AJfjpgWrsvqONrF2B8dimG1ZA8w8tqT"
  matching series name, season and episode. Falls back to TMDB TV show backdrop if needed.
- For Movies: Searches TMDB (The Movie Database) for high-resolution landscape backdrops.
- Crops/cuts the downloaded image to fit exactly 1920x600 (aspect ratio 3.2:1) without distortion.
"""

import os
import re
import io
import hashlib
import json
import logging
import urllib.request
import urllib.parse

try:
    from .config import write_log
except Exception:
    def write_log(msg):
        print(f"[MyStreamer] {msg}")

logging.getLogger("PIL").setLevel(logging.WARNING)
try:
    from PIL import Image
    HAS_PIL = True
    try:
        Image.init()
    except Exception:
        pass
except ImportError:
    HAS_PIL = False

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/128.0.0.0 Safari/537.36"
)

TVMAZE_API_KEY = "6AJfjpgWrsvqONrF2B8dimG1ZA8w8tqT"
TMDB_API_KEY = "3c3efcf47c3577558812bb9d64019d65"
TARGET_BACKDROP_WIDTH = 1920
TARGET_BACKDROP_HEIGHT = 600

ARABIC_NUMERALS = {
    "الاولى": 1, "الاول": 1, "الأولى": 1, "الأول": 1, "اولى": 1, "اول": 1,
    "الثانية": 2, "الثاني": 2, "الثانيه": 2, "تانية": 2, "تاني": 2,
    "الثالثة": 3, "الثالث": 3, "الثالثه": 3, "تالتة": 3, "تالت": 3,
    "الرابعة": 4, "الرابع": 4, "الرابعه": 4, "رابعة": 4, "رابع": 4,
    "الخامسة": 5, "الخامس": 5, "الخامسه": 5, "خامسة": 5, "خامس": 5,
    "السادسة": 6, "السادس": 6, "السادسه": 6, "سادسة": 6, "سادس": 6,
    "السابعة": 7, "السابع": 7, "السابعه": 7, "سابعة": 7, "سابع": 7,
    "الثامنة": 8, "الثامن": 8, "الثامنه": 8, "تامنة": 8, "تامن": 8,
    "التاسعة": 9, "التاسع": 9, "التاسعه": 9, "تاسعة": 9, "تاسع": 9,
    "العاشرة": 10, "العاشر": 10, "العاشره": 10, "عاشرة": 10, "عاشر": 10,
    "الحادية عشرة": 11, "الحادي عشر": 11,
    "الثانية عشرة": 12, "الثاني عشر": 12,
    "الثالثة عشرة": 13, "الثالث عشر": 13,
    "الرابعة عشرة": 14, "الرابع عشر": 14,
    "الخامسة عشرة": 15, "الخامس عشر": 15,
    "السادسة عشرة": 16, "السادس عشر": 16,
    "السابعة عشرة": 17, "السابع عشر": 17,
    "الثامنة عشرة": 18, "الثامن عشر": 18,
    "التاسعة عشرة": 19, "التاسع عشر": 19,
    "العشرون": 20, "العشرين": 20,
    "الثلاثون": 30, "الثلاثين": 30,
}


def clean_title(title):
    if not title:
        return ""
    t = str(title).strip()
    # Normalize unicode spaces & non-breaking spaces
    t = re.sub(
        r"[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]", " ", t)

    # 1. Strip leading common prefixes
    prefix_pat = r"^(?:(?:مشاهدة\s+(?:و\s*تحميل\s+)?)?|(?:تحميل\s+)?)?(?:فيلم|فلم|مسلسل|انمي|أنمي|برنامج|كرتون|سلسلة|عرض)\s+"
    changed = True
    while changed:
        before = t
        t = re.sub(prefix_pat, "", t, flags=re.I).strip()
        t = re.sub(r"^(?:مشاهدة\s+(?:و\s*تحميل\s+)?|تحميل\s+)",
                   "", t, flags=re.I).strip()
        changed = (t != before)

    # 2. Iteratively strip trailing common suffixes / badges
    patterns = [
        r"\s+مترجم\s+اون\s*لاين(?:\s+|$)",
        r"\s+مترجم\s+اونلاين(?:\s+|$)",
        r"\s+مترجم\s+أون\s*لاين(?:\s+|$)",
        r"\s+مترجم\s+أونلاين(?:\s+|$)",
        r"\s+مدبلج\s+اون\s*لاين(?:\s+|$)",
        r"\s+مدبلج\s+اونلاين(?:\s+|$)",
        r"\s+مدبلج\s+أون\s*لاين(?:\s+|$)",
        r"\s+مدبلج\s+أونلاين(?:\s+|$)",
        r"\s+مترجم\s+للعربية(?:\s+|$)",
        r"\s+مدبلج\s+للعربية(?:\s+|$)",
        r"\s+مترجم\s+كامل(?:\s+|$)",
        r"\s+مدبلج\s+كامل(?:\s+|$)",
        r"\s+مترجم\s+بالكامل(?:\s+|$)",
        r"\s+مدبلج\s+بالكامل(?:\s+|$)",
        r"\s+اون\s*لاين(?:\s+|$)",
        r"\s+اونلاين(?:\s+|$)",
        r"\s+أون\s*لاين(?:\s+|$)",
        r"\s+أونلاين(?:\s+|$)",
        r"\s+مترجم[ةه]?(?:\s+|$)",
        r"\s+مدبلج[ةه]?(?:\s+|$)",
        r"\s+كامل[ةه]?(?:\s+|$)",
        r"\s+نسخ[ةه]\s+[أا]صلي[ةه](?:\s+|$)",
        r"\s+بجود[ةه]\s+عالي[ةه](?:\s+|$)",
        r"\s+عالي\s+الجود[ةه](?:\s+|$)",
        r"\s+جود[ةه]\s+عالي[ةه](?:\s+|$)",
        r"\s+(?:1080p|720p|480p|2160p|4K|BluRay|WEB-DL|WEBRip|HDTC|CAM|HD|FHD|UHD|HDR|TS)(?:\s+|$)",
    ]

    changed = True
    while changed:
        before = t
        for pat in patterns:
            t = re.sub(pat, " ", t, flags=re.I).strip()
        t = re.sub(r"[\s\-_\|\:]+$", "", t).strip()
        changed = (t != before)

    return t or title


def extract_year(text):
    if not text:
        return None
    matches = re.findall(r"\b(19\d{2}|20\d{2})\b", str(text))
    return int(matches[-1]) if matches else None


def is_tv_item(movie_brief, details=None):
    brief = movie_brief or {}
    det = details or {}
    if brief.get("type") in ("episode", "series") or det.get("type") in ("episode", "series"):
        return True
    if brief.get("series_title") or det.get("series_title"):
        return True
    combined = f"{brief.get('title', '')} {det.get('title', '')} {brief.get('meta', '')} {det.get('meta', '')} {brief.get('url', '')}"
    if re.search(r"(?:مسلسل|حلقة|حلقات|الحلقة|الحلقه|الموسم|series|episode|season|s\d+e\d+|s\d+)", combined, re.I):
        return True
    return False


def parse_tv_info(movie_brief, details=None):
    brief = movie_brief or {}
    det = details or {}
    series_title = brief.get("series_title") or det.get("series_title")
    ep_title = brief.get("title") or det.get("title", "")
    combined = f"{series_title or ''} {ep_title} {brief.get('meta', '')} {det.get('meta', '')}"

    season = 1
    s_match = re.search(r"(?:الموسم|season|s)\s*(\d+)", combined, re.I)
    if s_match:
        season = int(s_match.group(1))
    else:
        for word, val in ARABIC_NUMERALS.items():
            if re.search(r"الموسم\s+" + re.escape(word), combined, re.I):
                season = val
                break

    episode = None
    e_match = re.search(r"(?:الحلق[ةه]|episode|ep|e)\s*(\d+)", combined, re.I)
    if e_match:
        episode = int(e_match.group(1))
    else:
        se_match = re.search(r"s\d+e(\d+)", combined, re.I)
        if se_match:
            episode = int(se_match.group(1))
        else:
            for word, val in ARABIC_NUMERALS.items():
                if re.search(r"الحلق[ةه]\s+" + re.escape(word), combined, re.I):
                    episode = val
                    break

    raw_show = series_title or ep_title
    show_clean = clean_title(raw_show)
    show_clean = re.sub(
        r"الموسم\s*(?:\d+|[^\s]+)", "", show_clean, flags=re.I).strip()
    show_clean = re.sub(r"الحلق[ةه]\s*(?:\d+|[^\s]+)",
                        "", show_clean, flags=re.I).strip()
    show_clean = re.sub(r"s\d+e\d+", "", show_clean, flags=re.I).strip()
    show_clean = re.sub(r"s\d+", "", show_clean, flags=re.I).strip()
    show_clean = re.sub(r"e\d+", "", show_clean, flags=re.I).strip()
    show_clean = re.sub(r"\s*-\s*$", "", show_clean).strip()
    show_clean = re.sub(
        r"\s*\b(19\d{2}|20\d{2})\b\s*$", "", show_clean).strip()
    return show_clean, season, episode


def parse_movie_info(movie_brief, details=None):
    brief = movie_brief or {}
    det = details or {}
    raw_title = det.get("title") or brief.get("title", "")
    meta = f"{brief.get('meta', '')} {det.get('meta', '')}"
    year = extract_year(f"{raw_title} {meta}")
    title_clean = clean_title(raw_title)
    if year:
        title_clean = re.sub(r"\b" + str(year) + r"\b",
                             "", title_clean).strip()
    title_clean = re.sub(r"\s*-\s*$", "", title_clean).strip()
    return title_clean, year


def fetch_tvmaze_backdrop(show_title, season=1, episode=None):
    if not show_title:
        return None
    write_log(
        f"[BackdropResolver] Querying TVMaze for show='{show_title}', season={season}, episode={episode}")
    search_queries = [show_title]
    latin_matches = re.findall(r"[A-Za-z0-9][A-Za-z0-9\s:\'-]{2,}", show_title)
    if latin_matches:
        candidate = latin_matches[0].strip()
        if candidate and candidate != show_title:
            search_queries.append(candidate)

    show_id = None
    for q in search_queries:
        try:
            url = f"https://api.tvmaze.com/singlesearch/shows?q={urllib.parse.quote(q)}&api_key={TVMAZE_API_KEY}"
            req = urllib.request.Request(
                url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8", "ignore"))
                if data.get("id"):
                    show_id = data["id"]
                    write_log(
                        f"[BackdropResolver] TVMaze matched '{data.get('name')}' (id={show_id})")
                    break
        except Exception:
            pass

        if not show_id:
            try:
                url = f"https://api.tvmaze.com/search/shows?q={urllib.parse.quote(q)}&api_key={TVMAZE_API_KEY}"
                req = urllib.request.Request(
                    url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=5) as resp:
                    items = json.loads(resp.read().decode("utf-8", "ignore"))
                    if items and items[0].get("show", {}).get("id"):
                        show_id = items[0]["show"]["id"]
                        write_log(
                            f"[BackdropResolver] TVMaze search matched '{items[0]['show'].get('name')}' (id={show_id})")
                        break
            except Exception:
                pass

    if not show_id:
        write_log(
            f"[BackdropResolver] TVMaze: show not found for '{show_title}'")
        return None

    # Episode still
    if episode is not None:
        try:
            ep_url = f"https://api.tvmaze.com/shows/{show_id}/episodebynumber?season={season}&number={episode}&api_key={TVMAZE_API_KEY}"
            req_ep = urllib.request.Request(
                ep_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req_ep, timeout=5) as resp_ep:
                ep_data = json.loads(resp_ep.read().decode("utf-8", "ignore"))
                img = ep_data.get("image") or {}
                ep_img_url = img.get("original") or img.get("medium")
                if ep_img_url:
                    write_log(
                        f"[BackdropResolver] TVMaze resolved episode still: {ep_img_url}")
                    return ep_img_url
        except Exception as e:
            write_log(f"[BackdropResolver] TVMaze episode lookup failed: {e}")

    # Show background or banner images
    try:
        img_url = f"https://api.tvmaze.com/shows/{show_id}/images?api_key={TVMAZE_API_KEY}"
        req_img = urllib.request.Request(
            img_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req_img, timeout=5) as resp_img:
            images = json.loads(resp_img.read().decode("utf-8", "ignore"))
            for target_type in ("background", "banner"):
                for im in images:
                    if im.get("type") == target_type:
                        res = im.get("resolutions", {}).get("original", {}).get(
                            "url") or im.get("resolutions", {}).get("medium", {}).get("url")
                        if res:
                            write_log(
                                f"[BackdropResolver] TVMaze resolved show {target_type}: {res}")
                            return res
    except Exception as e:
        write_log(f"[BackdropResolver] TVMaze show images failed: {e}")

    return None


def fetch_tmdb_tv_backdrop(show_title, season=1, episode=None):
    if not show_title:
        return None
    write_log(
        f"[BackdropResolver] Querying TMDB TV for show='{show_title}', season={season}, episode={episode}")
    search_queries = [show_title]
    latin_matches = re.findall(r"[A-Za-z0-9][A-Za-z0-9\s:\'-]{2,}", show_title)
    if latin_matches:
        candidate = latin_matches[0].strip()
        if candidate and candidate != show_title:
            search_queries.append(candidate)

    results = []
    for q in search_queries:
        for lang in ("ar", "en-US", ""):
            try:
                url = f"https://api.themoviedb.org/3/search/tv?api_key={TMDB_API_KEY}&query={urllib.parse.quote(q)}"
                if lang:
                    url += f"&language={lang}"
                req = urllib.request.Request(
                    url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=5) as resp:
                    res = json.loads(resp.read().decode(
                        "utf-8", "ignore")).get("results", [])
                    if res:
                        results = res
                        break
            except Exception:
                pass
        if results:
            break

    if not results:
        write_log(f"[BackdropResolver] TMDB TV: no results for '{show_title}'")
        return None

    tv_id = results[0].get("id")
    if tv_id and episode is not None:
        try:
            ep_url = f"https://api.themoviedb.org/3/tv/{tv_id}/season/{season}/episode/{episode}?api_key={TMDB_API_KEY}"
            req_ep = urllib.request.Request(
                ep_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req_ep, timeout=5) as resp_ep:
                still_path = json.loads(resp_ep.read().decode(
                    "utf-8", "ignore")).get("still_path")
                if still_path:
                    url = f"https://image.tmdb.org/t/p/original{still_path}"
                    write_log(
                        f"[BackdropResolver] TMDB TV resolved episode still: {url}")
                    return url
        except Exception as e:
            write_log(f"[BackdropResolver] TMDB TV episode lookup failed: {e}")

    for r in results:
        if r.get("backdrop_path"):
            url = f"https://image.tmdb.org/t/p/original{r['backdrop_path']}"
            write_log(
                f"[BackdropResolver] TMDB TV resolved show backdrop: {url}")
            return url

    if tv_id:
        try:
            img_url = f"https://api.themoviedb.org/3/tv/{tv_id}/images?api_key={TMDB_API_KEY}"
            req_img = urllib.request.Request(
                img_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req_img, timeout=5) as resp_img:
                bds = json.loads(resp_img.read().decode(
                    "utf-8", "ignore")).get("backdrops", [])
                if bds and bds[0].get("file_path"):
                    url = f"https://image.tmdb.org/t/p/original{bds[0]['file_path']}"
                    write_log(
                        f"[BackdropResolver] TMDB TV resolved image from /images: {url}")
                    return url
        except Exception:
            pass

    return None


def fetch_tmdb_movie_backdrop(movie_title, year=None):
    if not movie_title:
        return None
    write_log(
        f"[BackdropResolver] Querying TMDB Movie for title='{movie_title}', year={year}")
    search_queries = [movie_title]
    latin_matches = re.findall(
        r"[A-Za-z0-9][A-Za-z0-9\s:\'-]{2,}", movie_title)
    if latin_matches:
        candidate = latin_matches[0].strip()
        if candidate and candidate != movie_title:
            search_queries.append(candidate)

    results = []
    for q in search_queries:
        for use_year in ([year, None] if year else [None]):
            for lang in ("ar", "en-US", ""):
                try:
                    url = f"https://api.themoviedb.org/3/search/movie?api_key={TMDB_API_KEY}&query={urllib.parse.quote(q)}"
                    if use_year:
                        url += f"&year={use_year}"
                    if lang:
                        url += f"&language={lang}"
                    req = urllib.request.Request(
                        url, headers={"User-Agent": "Mozilla/5.0"})
                    with urllib.request.urlopen(req, timeout=5) as resp:
                        res = json.loads(resp.read().decode(
                            "utf-8", "ignore")).get("results", [])
                        if res:
                            results = res
                            break
                except Exception:
                    pass
            if results:
                break
        if results:
            break

    if not results:
        write_log(
            f"[BackdropResolver] TMDB Movie: no results for '{movie_title}'")
        return None

    for r in results:
        if r.get("backdrop_path"):
            url = f"https://image.tmdb.org/t/p/original{r['backdrop_path']}"
            write_log(
                f"[BackdropResolver] TMDB Movie resolved backdrop: {url}")
            return url

    movie_id = results[0].get("id")
    if movie_id:
        try:
            img_url = f"https://api.themoviedb.org/3/movie/{movie_id}/images?api_key={TMDB_API_KEY}"
            req_img = urllib.request.Request(
                img_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req_img, timeout=5) as resp_img:
                bds = json.loads(resp_img.read().decode(
                    "utf-8", "ignore")).get("backdrops", [])
                if bds and bds[0].get("file_path"):
                    url = f"https://image.tmdb.org/t/p/original{bds[0]['file_path']}"
                    write_log(
                        f"[BackdropResolver] TMDB Movie resolved image from /images: {url}")
                    return url
        except Exception:
            pass

    return None


def is_suitable_backdrop_file(image_path):
    if not image_path or not os.path.exists(image_path) or os.path.getsize(image_path) < 2000:
        return False
    if not HAS_PIL:
        return True
    try:
        with Image.open(image_path) as img:
            w, h = img.size
            if w < 400 or h < 200:
                return False
            ratio = w / float(h)
            if ratio < 1.25:
                write_log(
                    f"[BackdropResolver] Image aspect ratio {ratio:.2f} ({w}x{h}) is portrait/near-square, not widescreen")
                return False
            return True
    except Exception as e:
        write_log(f"[BackdropResolver] Error checking image suitability: {e}")
        return False


def crop_fit_backdrop(input_path, output_path, target_w=TARGET_BACKDROP_WIDTH, target_h=TARGET_BACKDROP_HEIGHT):
    if not HAS_PIL:
        write_log("[BackdropResolver] PIL/Pillow not available, skipping crop")
        return False
    try:
        with Image.open(input_path) as img:
            img = img.convert("RGB")
            w, h = img.size
            if w <= 0 or h <= 0:
                return False
            scale = max(target_w / float(w), target_h / float(h))
            new_w = int(round(w * scale))
            new_h = int(round(h * scale))
            resample = Image.Resampling.LANCZOS if hasattr(
                Image, "Resampling") else Image.ANTIALIAS
            img_resized = img.resize((new_w, new_h), resample)

            left = max(0, (new_w - target_w) // 2)
            top = max(0, int((new_h - target_h) * 0.35))
            right = left + target_w
            bottom = top + target_h
            if bottom > new_h:
                bottom = new_h
                top = max(0, bottom - target_h)
            if right > new_w:
                right = new_w
                left = max(0, right - target_w)

            cropped = img_resized.crop((left, top, right, bottom))
            cropped.save(output_path, "JPEG", quality=90)
            write_log(
                f"[BackdropResolver] Cropped {input_path} ({w}x{h}) -> {output_path} ({target_w}x{target_h})")
            return True
    except Exception as e:
        write_log(f"[BackdropResolver] Crop error: {e}")
        return False


def download_url_to_file(url, out_path, headers=None, timeout=10):
    if not url:
        return False
    hdrs = {"User-Agent": DEFAULT_USER_AGENT}
    if headers:
        hdrs.update(headers)

    # Automatically set Referer if missing to bypass hotlink protection (e.g. Cloudflare)
    if "Referer" not in hdrs:
        try:
            parsed = urllib.parse.urlsplit(url)
            if parsed.scheme and parsed.netloc:
                hdrs["Referer"] = f"{parsed.scheme}://{parsed.netloc}/"
        except Exception:
            pass

    if HAS_REQUESTS:
        try:
            r = requests.get(url, headers=hdrs, timeout=timeout)
            if r.status_code == 200 and len(r.content) > 1000:
                content = r.content
                if (content[:4] == b"RIFF" and b"WEBP" in content[:16]) or (b"ftypavif" in content[:16]):
                    if HAS_PIL:
                        try:
                            im = Image.open(io.BytesIO(content)).convert("RGB")
                            im.save(out_path, "JPEG", quality=92)
                            return True
                        except Exception as e_pil:
                            write_log(
                                f"[BackdropResolver] PIL webp conversion error: {e_pil}")
                with open(out_path, "wb") as f:
                    f.write(content)
                return True
        except Exception as e:
            write_log(
                f"[BackdropResolver] requests download error for {url}: {e}")

    try:
        parts = urllib.parse.urlsplit(url)
        path = urllib.parse.quote(parts.path)
        query = urllib.parse.quote(parts.query, safe="=&?+")
        safe_url = urllib.parse.urlunsplit(
            (parts.scheme, parts.netloc, path, query, parts.fragment))
        req = urllib.request.Request(safe_url, headers=hdrs)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            content = resp.read()
            if len(content) > 1000:
                if (content[:4] == b"RIFF" and b"WEBP" in content[:16]) or (b"ftypavif" in content[:16]):
                    if HAS_PIL:
                        try:
                            im = Image.open(io.BytesIO(content)).convert("RGB")
                            im.save(out_path, "JPEG", quality=92)
                            return True
                        except Exception as e_pil:
                            write_log(
                                f"[BackdropResolver] PIL webp conversion error: {e_pil}")
                with open(out_path, "wb") as f:
                    f.write(content)
                return True
    except Exception as e:
        write_log(f"[BackdropResolver] urllib download error for {url}: {e}")

    return False


def resolve_and_prepare_backdrop(movie_brief, details, cache_dir):
    """
    Main entry point:
    1. Returns cached cropped backdrop (1920x600) immediately if already generated.
    2. Tests if the page contains a suitable widescreen backdrop.
    3. If no suitable backdrop on the page:
       - Uses TVMaze API with key "6AJfjpgWrsvqONrF2B8dimG1ZA8w8tqT" for TV shows by series, season, episode.
       - Falls back to TMDB TV if TVMaze does not find the series.
       - Uses TMDB for movies.
    4. Downloads and crops the image to exactly 1920x600.
    5. Returns the local path of the prepared 1920x600 backdrop image.
    """
    brief = movie_brief or {}
    det = details or {}

    raw_ident = brief.get("url") or det.get(
        "url") or f"{brief.get('title')}_{det.get('title')}"
    item_hash = hashlib.md5(raw_ident.encode("utf-8")).hexdigest()[:16]
    cropped_path = os.path.join(cache_dir, f"backdrop_cropped_{item_hash}.jpg")

    if os.path.exists(cropped_path) and os.path.getsize(cropped_path) > 2000:
        write_log(
            f"[BackdropResolver] Returning existing cached cropped backdrop: {cropped_path}")
        return cropped_path

    # Check page backdrop
    page_backdrop = det.get("backdrop") or brief.get("backdrop")
    page_poster = det.get("poster") or brief.get("poster")
    raw_page_path = os.path.join(cache_dir, f"raw_page_bg_{item_hash}.jpg")

    if page_backdrop and page_backdrop != page_poster:
        if download_url_to_file(page_backdrop, raw_page_path):
            if is_suitable_backdrop_file(raw_page_path):
                write_log(
                    f"[BackdropResolver] Page provided a suitable backdrop: {page_backdrop}")
                if crop_fit_backdrop(raw_page_path, cropped_path):
                    return cropped_path
                return raw_page_path
            else:
                write_log(
                    f"[BackdropResolver] Page backdrop unsuitable (not landscape): {page_backdrop}")

    # Page backdrop missing or unsuitable -> query external metadata
    write_log(
        "[BackdropResolver] No suitable page backdrop. Resolving external backdrop...")
    resolved_url = None
    is_tv = is_tv_item(brief, det)

    if is_tv:
        show_title, season, episode = parse_tv_info(brief, det)
        write_log(
            f"[BackdropResolver] Item is TV show: '{show_title}' Season={season} Episode={episode}")
        # TVMaze first as requested
        resolved_url = fetch_tvmaze_backdrop(show_title, season, episode)
        if not resolved_url:
            write_log(
                "[BackdropResolver] TVMaze gave no result, falling back to TMDB TV...")
            resolved_url = fetch_tmdb_tv_backdrop(show_title, season, episode)
    else:
        movie_title, year = parse_movie_info(brief, det)
        write_log(
            f"[BackdropResolver] Item is Movie: '{movie_title}' Year={year}")
        resolved_url = fetch_tmdb_movie_backdrop(movie_title, year)

    if resolved_url:
        raw_ext_path = os.path.join(cache_dir, f"raw_ext_bg_{item_hash}.jpg")
        if download_url_to_file(resolved_url, raw_ext_path):
            if crop_fit_backdrop(raw_ext_path, cropped_path):
                return cropped_path
            return raw_ext_path

    # Fallback if raw page image exists
    if os.path.exists(raw_page_path) and os.path.getsize(raw_page_path) > 1000:
        return raw_page_path

    return None
