import base64
import hashlib
import json
import re
import time
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://animezid.org"

session = requests.Session()
adapter = requests.adapters.HTTPAdapter(
    pool_connections=10, pool_maxsize=10, max_retries=3)
session.mount("http://", adapter)
session.mount("https://", adapter)


def get_headers(referer=None):
    return {
        "User-Agent": get_current_user_agent(),
        "Referer": referer or f"{BASE_URL}/",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "ar,en-US;q=0.7,en;q=0.3",
    }


def _normalize_url(url):
    if not url:
        return ""
    u = str(url).strip()
    if u.startswith("//"):
        return "https:" + u
    if not u.startswith("http://") and not u.startswith("https://"):
        return urllib.parse.urljoin(f"{BASE_URL}/", u)
    return u


def _request_get(url, referer=None, timeout=12, allow_redirects=True):
    norm_url = _normalize_url(url)
    try:
        resp = session.get(norm_url, headers=get_headers(referer=referer), timeout=timeout, allow_redirects=allow_redirects)
        if resp.status_code in (200, 302, 301):
            return resp
        write_log(f"AnimeZid _request_get status {resp.status_code} for {norm_url}")
    except Exception as e:
        write_log(f"AnimeZid _request_get error on {norm_url}: {e}")
    return None


def clean_title(title):
    if not title:
        return ""
    t = str(title).strip()
    t = re.sub(r"[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]", " ", t)

    prefix_pat = (
        r"^(?:مشاهدة\s+و?تحميل\s+|مشاهدة\s+|تحميل\s+|استماع\s+|عرض\s+|برنامج\s+|مسلسل\s+|انمي\s+|أنمي\s+|فيلم\s+|كرتون\s+)+"
    )
    t = re.sub(prefix_pat, "", t, flags=re.IGNORECASE)

    suffix_pat = (
        r"\s*(?:مدبلج\s+للعربية|مدبلج\s+بالعربية|مدبلج\s+بالعربي|مدبلج\s+بالمصري|مدبلج|مترجم|اون\s*لاين|كامل|برابط\s*واحد|مباشر|"
        r"بجودة\s+عالية|نسخة\s+أصلية|حصريا|تحميل\s+مباشر|\bHD\b|\bFHD\b|\bWEB-DL\b|\bBluRay\b|\b720p\b|\b1080p\b|\b4K\b)+\s*$"
    )
    prev = None
    while prev != t:
        prev = t
        t = re.sub(suffix_pat, "", t, flags=re.IGNORECASE).strip()

    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"\s*[-–|:]\s*$", "", t).strip()
    return t


def _extract_host_name(url):
    if not url:
        return "Server"
    try:
        domain = urllib.parse.urlparse(url).netloc.replace("www.", "").lower()
        parts = domain.split(".")
        if len(parts) >= 2:
            name = parts[-2].capitalize()
        else:
            name = domain.capitalize()

        mapping = {
            "Streamruby": "StreamRuby",
            "Rubyvidhub": "StreamRuby",
            "Megamax": "MegaMax",
            "Uqload": "Uqload",
            "Abyssplayer": "Abyss",
            "Rpmhub": "RPMShare",
            "Upnshare": "UPNShare",
            "Streamp2p": "StreamP2P",
            "Streamwish": "StreamWish",
            "Doodstream": "DoodStream",
            "Dood": "DoodStream",
            "Playmate": "PlayMate",
            "Vidtube": "VidTube",
            "Koramaup": "KoramaUP",
            "Bowfile": "BowFile",
            "Clicknupload": "ClicknUpload",
            "1cloudfile": "1CloudFile",
            "1fichier": "1Fichier",
            "Freedl": "FreeDL",
            "Telebox": "TeleBox",
            "Vidmoly": "Vidmoly",
            "Mixdrop": "MixDrop",
            "Voe": "VOE",
            "Vk": "VK",
            "Vkvideo": "VKVideo",
        }
        for k, v in mapping.items():
            if k.lower() in domain:
                return v
        return name
    except Exception:
        return "Server"


def get_categories():
    write_log("AnimeZid fetching categories")
    categories = []
    seen_urls = set()

    excluded_slugs = [
        "login.php",
        "register.php",
        "memberships.php",
        "referrals.php",
        "contact.php",
        "terms.php",
        "privacy.php",
        "#",
        "javascript:",
    ]

    resp = _request_get(BASE_URL)
    if resp:
        try:
            soup = BeautifulSoup(resp.text, "html.parser")
            # Required main category selector: <div class="collapse navbar-collapse" id="azMainNav">
            nav = soup.find(id="azMainNav") or soup.find("div", class_=lambda c: c and "azMainNav" in c)
            if nav:
                for a in nav.find_all("a", href=True):
                    raw_href = a["href"].strip()
                    title = a.get_text(" ", strip=True)

                    if not raw_href or any(ex in raw_href.lower() for ex in excluded_slugs):
                        continue

                    if title in ["عرض الكل", "الرئيسية", "تسجيل الدخول", "اشترك الآن", "العضويات", "دعواتي ومكافآتي"]:
                        if title == "عرض الكل":
                            continue

                    norm_url = _normalize_url(raw_href)
                    if norm_url in seen_urls:
                        continue
                    seen_urls.add(norm_url)

                    # Icon selection
                    icon = "cat_mix.png"
                    lower_title = title.lower()
                    url_path_query = norm_url.replace(BASE_URL, "").lower()
                    if any(k in lower_title or k in url_path_query for k in ["فلم", "افلام", "أفلام", "movie"]):
                        icon = "cat_movies.png"
                    elif any(k in lower_title or k in url_path_query for k in ["مسلسل", "series", "anime", "cartoon", "انمي", "كرتون", "سبيستون"]):
                        icon = "cat_series.png"

                    categories.append({
                        "title": title,
                        "url": norm_url,
                        "icon": icon,
                    })
        except Exception as e:
            write_log(f"AnimeZid dynamic get_categories error: {e}")

    # Fallback categories if dynamic extraction returned empty or partial
    if not categories:
        fallback = [
            ("الرئيسية", f"{BASE_URL}/", "cat_mix.png"),
            ("الأفلام", f"{BASE_URL}/category.php?cat=movies", "cat_movies.png"),
            ("أحدث الافلام المضافة", f"{BASE_URL}/category.php?cat=new-movies", "cat_movies.png"),
            ("ديزني بالمصري", f"{BASE_URL}/category.php?cat=disney-masr", "cat_movies.png"),
            ("أفلام انيميشن مدبلجة", f"{BASE_URL}/category.php?cat=dubbed-animation", "cat_movies.png"),
            ("أفلام انيميشن مترجمة", f"{BASE_URL}/category.php?cat=subbed-animation", "cat_movies.png"),
            ("أفلام أجنبية", f"{BASE_URL}/category.php?cat=english-movies", "cat_movies.png"),
            ("أفلام لايف اكشن مدبلجة", f"{BASE_URL}/category.php?cat=dubbed-movies", "cat_movies.png"),
            ("ديزني بالعربية الفصحى", f"{BASE_URL}/category.php?cat=disney-arabic", "cat_movies.png"),
            ("أفلام رأس السنة", f"{BASE_URL}/category.php?cat=new-year-movies", "cat_movies.png"),
            ("المسلسلات", f"{BASE_URL}/category.php?cat=series", "cat_series.png"),
            ("سبيستون", f"{BASE_URL}/category.php?cat=spacetoon", "cat_series.png"),
            ("مسلسلات انمي مدبلجة", f"{BASE_URL}/category.php?cat=dubbed-anime", "cat_series.png"),
            ("مسلسلات ديزني", f"{BASE_URL}/category.php?cat=disney-series", "cat_series.png"),
            ("مسلسلات انيميشن مترجمة", f"{BASE_URL}/category.php?cat=translated-anime", "cat_series.png"),
            ("مسلسلات كرتون", f"{BASE_URL}/category.php?cat=cartoon", "cat_series.png"),
            ("الأنمي", f"{BASE_URL}/category.php?cat=anime", "cat_series.png"),
            ("الأكثر مشاهدة", f"{BASE_URL}/topvideos.php", "cat_mix.png"),
        ]
        for title, url, icon in fallback:
            categories.append({
                "title": title,
                "url": url,
                "icon": icon,
            })

    write_log(f"AnimeZid loaded {len(categories)} categories")
    return categories


def _parse_card(card):
    a_tag = card.find("a", href=True)
    if not a_tag:
        return None

    raw_href = a_tag["href"]
    item_url = _normalize_url(raw_href)
    if not item_url or item_url == f"{BASE_URL}/":
        return None

    # Title
    t_el = card.find(class_=lambda c: c and "title" in c.lower())
    raw_title = t_el.get_text(" ", strip=True) if t_el else ""
    if not raw_title:
        raw_title = a_tag.get("aria-label") or a_tag.get("title") or ""
    if not raw_title:
        img = card.find("img")
        if img:
            raw_title = img.get("alt") or ""
    if not raw_title:
        return None

    # Poster
    img = card.find("img")
    poster = ""
    if img:
        poster = (
            img.get("data-src")
            or img.get("data-echo")
            or img.get("data-original")
            or img.get("src")
            or ""
        )
    poster = _normalize_url(poster)

    # Year
    year = ""
    m_year = re.search(r"(?:19|20)\d{2}", raw_title)
    if m_year:
        year = m_year.group(0)
    else:
        meta_spans = card.select(".az-card__meta span")
        for sp in meta_spans:
            m = re.search(r"(?:19|20)\d{2}", sp.get_text())
            if m:
                year = m.group(0)
                break

    # Duration
    duration = ""
    meta_spans = card.select(".az-card__meta span")
    for sp in meta_spans:
        txt = sp.get_text(strip=True)
        if re.search(r"\d+:\d+", txt):
            duration = txt
            break

    # Quality
    quality = "HD"
    q_badge = card.find(class_=lambda c: c and "quality" in c.lower())
    if q_badge:
        quality = q_badge.get_text(strip=True)

    # Rating
    rating = "N/A"
    r_badge = card.find(class_=lambda c: c and "rating" in c.lower())
    if r_badge:
        rating = r_badge.get_text(" ", strip=True).replace("★", "").strip()

    is_series = "/series/" in item_url or "مسلسل" in raw_title

    return {
        "title": clean_title(raw_title),
        "original_title": raw_title,
        "url": item_url,
        "poster": poster,
        "backdrop": poster,
        "year": year,
        "quality": quality,
        "rating": rating,
        "duration": duration,
        "type": "series" if is_series else "movie",
    }


def get_items_list(url):
    write_log(f"AnimeZid fetching items: {url}")
    items = []
    resp = _request_get(url)
    if not resp:
        return items

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        cards = soup.select("article.az-card, .az-card, .az-showcase-card, .pm-video-thumb, .pm-ul-browse-videos li")
        seen_urls = set()

        for card in cards:
            parsed = _parse_card(card)
            if not parsed or parsed["url"] in seen_urls:
                continue
            seen_urls.add(parsed["url"])
            items.append(parsed)

        # Fallback card detection if specialized classes were modified
        if not items:
            for art in soup.find_all("article"):
                parsed = _parse_card(art)
                if parsed and parsed["url"] not in seen_urls:
                    seen_urls.add(parsed["url"])
                    items.append(parsed)

        # Pagination handling
        pag = soup.find("ul", class_=lambda c: c and "pagination" in c.lower())
        if pag:
            next_link = None
            for a in pag.find_all("a", href=True):
                txt = a.get_text(strip=True)
                href = a["href"]
                if any(k in txt for k in ["»", "التالي", "Next"]) and href != "#":
                    next_link = href
                    break

            if not next_link:
                curr_li = pag.find("li", class_=lambda c: c and "active" in c.lower())
                curr_page = 1
                if curr_li:
                    m_cp = re.search(r"(\d+)", curr_li.get_text())
                    if m_cp:
                        curr_page = int(m_cp.group(1))

                target_page = str(curr_page + 1)
                for a in pag.find_all("a", href=True):
                    if a.get_text(strip=True) == target_page and a["href"] != "#":
                        next_link = a["href"]
                        break

            if next_link:
                next_url = _normalize_url(next_link)
                if next_url != url:
                    items.append({
                        "title": "الصفحة التالية >> (Next Page)",
                        "url": next_url,
                        "poster": "",
                        "type": "pagination",
                        "action": "load_more",
                    })

    except Exception as e:
        write_log(f"AnimeZid get_items_list error: {e}")

    write_log(f"AnimeZid loaded {len(items)} items from {url}")
    return items


def get_series_episodes(series_url):
    write_log(f"AnimeZid fetching episodes for series: {series_url}")
    episodes = []
    seen = set()
    resp = _request_get(series_url)
    if not resp:
        return episodes

    try:
        soup = BeautifulSoup(resp.text, "html.parser")

        # 1. Check for season links in az-series-seasons-grid
        season_links = []
        grid = soup.find(class_=lambda c: c and ("az-series-seasons-grid" in c or "seasons" in c.lower()))
        if grid:
            for a in grid.find_all("a", href=True):
                h = _normalize_url(a["href"])
                txt = a.get_text(" ", strip=True)
                if h not in [s[0] for s in season_links]:
                    season_links.append((h, txt))

        if season_links:
            for s_url, s_title in season_links:
                try:
                    sr = _request_get(s_url, referer=series_url)
                    if not sr:
                        continue
                    ssoup = BeautifulSoup(sr.text, "html.parser")
                    m_s = re.search(r"(الموسم\s+\d+|الجزء\s+\S+)", s_title)
                    s_label = m_s.group(1) if m_s else s_title.split("حلقة")[0].strip()

                    cards = ssoup.select("article.az-card, .az-card, article, div[class*='episode']")
                    for card in cards:
                        a = card.find("a", href=True)
                        if not a or "watch.php" not in a["href"]:
                            continue
                        ep_url = _normalize_url(a["href"])
                        if ep_url in seen:
                            continue
                        seen.add(ep_url)

                        ep_txt = card.get_text(" ", strip=True)
                        m_ep = re.search(r"الحلقة\s*(\d+)", ep_txt)
                        ep_num = m_ep.group(1) if m_ep else ""
                        display_title = f"{s_label} - الحلقة {ep_num}" if ep_num else f"{s_label} - {ep_txt[:30]}"

                        img = card.find("img")
                        thumb = _normalize_url(img.get("src") or "") if img else ""

                        episodes.append({
                            "title": display_title,
                            "url": ep_url,
                            "poster": thumb,
                            "type": "episode",
                            "quality": "HD",
                            "rating": "N/A",
                            "_ep_num": int(ep_num) if ep_num.isdigit() else 9999,
                        })
                except Exception as se:
                    write_log(f"AnimeZid season link error for {s_url}: {se}")

            if episodes:
                episodes.sort(key=lambda x: x.get("_ep_num", 0))
                for ep in episodes:
                    ep.pop("_ep_num", None)
                return episodes

        # 2. Extract directly from current series page
        cards = soup.select("article.az-card, .az-card, article, div[class*='episode']")
        for card in cards:
            a = card.find("a", href=True)
            if not a or "watch.php" not in a["href"]:
                continue
            ep_url = _normalize_url(a["href"])
            if ep_url in seen:
                continue
            seen.add(ep_url)

            ep_txt = card.get_text(" ", strip=True)
            m_ep = re.search(r"الحلقة\s*(\d+)", ep_txt)
            ep_num = m_ep.group(1) if m_ep else ""
            display_title = f"الحلقة {ep_num}" if ep_num else (ep_txt[:40] or "الحلقة")

            img = card.find("img")
            thumb = _normalize_url(img.get("src") or "") if img else ""

            episodes.append({
                "title": display_title,
                "url": ep_url,
                "poster": thumb,
                "type": "episode",
                "quality": "HD",
                "rating": "N/A",
                "_ep_num": int(ep_num) if ep_num.isdigit() else 9999,
            })

        # 3. Fallback: all links with watch.php?vid=
        if not episodes:
            for a in soup.find_all("a", href=True):
                h = _normalize_url(a["href"])
                if "watch.php?vid=" in h and h not in seen:
                    seen.add(h)
                    t_txt = a.get_text(" ", strip=True)
                    m_ep = re.search(r"الحلقة\s*(\d+)", t_txt)
                    ep_num = m_ep.group(1) if m_ep else ""
                    display_title = f"الحلقة {ep_num}" if ep_num else (t_txt or "الحلقة")
                    episodes.append({
                        "title": display_title,
                        "url": h,
                        "poster": "",
                        "type": "episode",
                        "quality": "HD",
                        "rating": "N/A",
                        "_ep_num": int(ep_num) if ep_num.isdigit() else 9999,
                    })

        episodes.sort(key=lambda x: x.get("_ep_num", 0))
        for ep in episodes:
            ep.pop("_ep_num", None)

    except Exception as e:
        write_log(f"AnimeZid get_series_episodes error: {e}")

    write_log(f"AnimeZid found {len(episodes)} episodes for: {series_url}")
    return episodes


_DEFAULT_PROOF_SALT = "a7c3e91f5d20b846"
_CACHED_PROOF_SALT = None


def _unseal_playback_token(pb_a, pb_b):
    pb_a = (pb_a or "").strip().lower()
    pb_b = (pb_b or "").strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", pb_a) or not re.fullmatch(r"[0-9a-f]{64}", pb_b):
        return ""
    return bytes(x ^ y for x, y in zip(bytes.fromhex(pb_a), bytes.fromhex(pb_b))).hex()


def _get_proof_salt(soup_play, play_url):
    global _CACHED_PROOF_SALT
    if _CACHED_PROOF_SALT:
        return _CACHED_PROOF_SALT
    try:
        for sc in soup_play.find_all("script", src=True):
            src = sc["src"]
            if "visitor" in src.lower():
                js_url = _normalize_url(src)
                r_js = session.get(js_url, headers=get_headers(referer=play_url), timeout=8)
                if r_js.status_code == 200:
                    m_salt = re.search(r"playbackProofSalt\s*=\s*['\"]([0-9a-fA-F]+)['\"]", r_js.text)
                    if m_salt:
                        _CACHED_PROOF_SALT = m_salt.group(1)
                        return _CACHED_PROOF_SALT
    except Exception:
        pass
    return _DEFAULT_PROOF_SALT


def _decode_pb_payload(payload, pb_v, session_token):
    if not (pb_v & 2) or not isinstance(payload, dict):
        return payload
    d_val = payload.get("d")
    n_val = payload.get("n")
    if not isinstance(d_val, str) or not isinstance(n_val, str):
        return payload
    cipher = base64.b64decode(d_val)
    keystream = bytearray()
    counter = 0
    while len(keystream) < len(cipher):
        keystream.extend(
            hashlib.sha256(f"{session_token}|enc|{n_val}|{counter}".encode("utf-8")).digest()
        )
        counter += 1
    plain = bytes(c ^ k for c, k in zip(cipher, keystream))
    return json.loads(plain.decode("utf-8"))


def _post_pb(target_url, body, play_url, csrf, playback_token, pb_v, proof_salt, extra_headers=None):
    parsed_t = urllib.parse.urlparse(target_url)
    origin = f"{parsed_t.scheme}://{parsed_t.netloc}" if parsed_t.scheme and parsed_t.netloc else BASE_URL
    session_token = csrf or playback_token

    if pb_v & 16 and session_token:
        pc_val = hashlib.sha256(f"pc|{session_token}".encode("utf-8")).hexdigest()[:32]
        session.cookies.set("az_pc", pc_val, domain=parsed_t.netloc, path="/web-playback")

    headers = {
        "User-Agent": get_current_user_agent(),
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "ar,en-US;q=0.7,en;q=0.3",
        "Content-Type": "application/json",
        "Referer": play_url,
        "Origin": origin,
        "Sec-Fetch-Site": "same-origin",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Dest": "empty",
    }
    if csrf:
        headers["X-Playback-CSRF"] = csrf
    elif playback_token:
        prefix = f"{proof_salt}|" if (pb_v & 4) else ""
        proof = hashlib.sha256(f"{prefix}{playback_token}|{parsed_t.path}".encode("utf-8")).hexdigest()
        headers["X-Playback-Proof"] = proof

    if extra_headers:
        headers.update(extra_headers)

    resp = session.post(target_url, json=body, headers=headers, timeout=10)
    if resp.status_code not in (200, 201):
        write_log(f"AnimeZid _post_pb HTTP {resp.status_code} on {target_url}: {resp.text[:200]}")
        return None
    try:
        return _decode_pb_payload(resp.json(), pb_v, session_token)
    except Exception as e:
        write_log(f"AnimeZid _post_pb decode error: {e}")
        return None


def _open_playback_session(vid, play_url):
    r_play = _request_get(play_url, referer=f"{BASE_URL}/")
    if not r_play:
        return None
    soup_play = BeautifulSoup(r_play.text, "html.parser")
    main = soup_play.find(id="main-content")
    if not main:
        return None

    create_url = main.get("data-playback-create-url") or f"{BASE_URL}/web-playback/sessions"
    csrf = (main.get("data-playback-csrf") or "").strip()
    pb_token = _unseal_playback_token(main.get("data-pb-a"), main.get("data-pb-b"))
    if not csrf and not pb_token:
        return None

    try:
        pb_v = int(main.get("data-pb-v") or "0")
    except Exception:
        pb_v = 0
    uniq_id = main.get("data-video-uniq") or vid
    proof_salt = _get_proof_salt(soup_play, play_url) if (pb_v & 4) else _DEFAULT_PROOF_SALT

    extra = {}
    if pb_v & 8:
        warm_res = _post_pb(
            create_url, {"content_id": uniq_id, "warm": 1},
            play_url, csrf, pb_token, pb_v, proof_salt,
        )
        if not warm_res or not isinstance(warm_res.get("w"), str):
            return None
        time.sleep(1.15)
        extra["X-Playback-Warm"] = warm_res["w"]

    sess_data = _post_pb(
        create_url, {"content_id": uniq_id},
        play_url, csrf, pb_token, pb_v, proof_salt, extra_headers=extra,
    )
    if not sess_data or not sess_data.get("session_id"):
        return None

    return {
        "create_url": create_url,
        "csrf": csrf,
        "pb_token": pb_token,
        "pb_v": pb_v,
        "proof_salt": proof_salt,
        "session_id": sess_data["session_id"],
        "sources": sess_data.get("sources", []),
    }


def _get_playback_session(vid, play_url):
    try:
        ctx = _open_playback_session(vid, play_url)
        if ctx:
            return ctx["session_id"], ctx["sources"], (ctx["create_url"], ctx["csrf"] or ctx["pb_token"])
    except Exception as e:
        write_log(f"AnimeZid _get_playback_session error for vid={vid}: {e}")
    return None, None, None


def get_movie_details(url):
    write_log(f"AnimeZid fetching details: {url}")
    details = {
        "title": "",
        "original_title": "",
        "url": url,
        "poster": "",
        "backdrop": "",
        "plot": "",
        "rating": "N/A",
        "year": "",
        "genre": "",
        "quality": "HD",
        "options": [],
        "type": "movie",
    }

    resp = _request_get(url)
    if not resp:
        return details

    try:
        html = resp.text
        soup = BeautifulSoup(html, "html.parser")

        # If it's a series page (/series/...)
        if "/series/" in url:
            details["type"] = "series"
            h1 = soup.find("h1") or soup.find("h2")
            raw_title = h1.get_text(strip=True) if h1 else soup.title.get_text(strip=True).split("-")[0].strip()
            details["original_title"] = raw_title
            details["title"] = clean_title(raw_title)

            meta_img = soup.find("meta", property="og:image")
            poster = meta_img["content"] if meta_img and meta_img.get("content") else ""
            if not poster:
                p_img = soup.select_one(".az-series-header img, img")
                if p_img:
                    poster = p_img.get("data-src") or p_img.get("src") or ""
            details["poster"] = _normalize_url(poster)
            details["backdrop"] = details["poster"]

            desc = soup.find(id="pm-description") or soup.find(class_=lambda c: c and "description" in c.lower())
            if desc:
                details["plot"] = desc.get_text(" ", strip=True)

            return details

        # For normal video / episode / movie (watch.php?vid=...)
        h1 = soup.find("h1")
        raw_title = h1.get_text(strip=True) if h1 else ""
        if not raw_title and soup.title:
            raw_title = soup.title.get_text(strip=True).split("-")[0].strip()

        details["original_title"] = raw_title
        details["title"] = clean_title(raw_title)

        # Poster & Backdrop
        poster = ""
        meta_img = soup.find("meta", property="og:image")
        if meta_img and meta_img.get("content"):
            poster = meta_img["content"]
        if not poster:
            p_img = soup.select_one(".az-watch__poster img, .pm-video-thumb img, img")
            if p_img:
                poster = p_img.get("data-src") or p_img.get("src") or ""
        details["poster"] = _normalize_url(poster)
        details["backdrop"] = details["poster"]

        # Plot
        desc = soup.find(id="pm-description") or soup.find(class_=lambda c: c and ("story" in c.lower() or "desc" in c.lower()))
        if desc:
            details["plot"] = desc.get_text(" ", strip=True)
        else:
            meta_desc = soup.find("meta", property="og:description")
            if meta_desc and meta_desc.get("content"):
                details["plot"] = meta_desc["content"].strip()

        # Year
        m_year = re.search(r"(?:19|20)\d{2}", raw_title + " " + details["plot"])
        if m_year:
            details["year"] = m_year.group(0)

        # Rating
        rate_el = soup.find(class_=lambda c: c and "rating" in c.lower())
        if rate_el:
            details["rating"] = rate_el.get_text(strip=True).replace("★", "").strip()

        # Quality
        q_m = re.search(r"(1080p|720p|480p|4K|2160p|BluRay|WEB-DL|WEBRip|HDCAM|HDTC|CAM|Full-HD|FHD|HD)", raw_title + " " + html, re.I)
        if q_m:
            details["quality"] = q_m.group(1).upper()

        if "مسلسل" in raw_title or "/series/" in html:
            details["type"] = "series"

        # Extract vid
        vid = ""
        m_vid = re.search(r"[?&]vid=([a-zA-Z0-9]+)", url)
        if m_vid:
            vid = m_vid.group(1)
        else:
            m_vid = re.search(r"[?&]vid=([a-zA-Z0-9]+)", html)
            if m_vid:
                vid = m_vid.group(1)

        options = []
        if vid:
            play_url = f"{BASE_URL}/play.php?vid={vid}"
            session_id, sources, _ = _get_playback_session(vid, play_url)
            if sources:
                for s in sources:
                    s_type = s.get("type", "embedded_web")
                    provider = s.get("provider") or "Server"
                    src_id = s.get("id")
                    if not src_id:
                        continue

                    if s_type == "embedded_web":
                        host_name = _extract_host_name(f"https://{provider.lower()}.com") or provider
                        options.append({
                            "title": f"[مشاهدة] - {host_name}",
                            "action": "watch",
                            "watch_url": f"{BASE_URL}/web-playback/resolve?vid={vid}&sid={src_id}&prov={urllib.parse.quote(host_name)}&type=watch",
                            "server": host_name,
                            "host": host_name,
                            "server_name": host_name,
                            "quality": details.get("quality") or "HD",
                            "size": details.get("quality") or "HD",
                        })
                    elif s_type == "download":
                        q_str = s.get("label") or (f"{s.get('quality')}p" if s.get("quality") else "HD")
                        host_name = provider
                        title_str = f"[تحميل] - {host_name} ({q_str})"
                        options.append({
                            "title": title_str,
                            "action": "download",
                            "download_url": f"{BASE_URL}/web-playback/resolve?vid={vid}&sid={src_id}&prov={urllib.parse.quote(host_name)}&type=download",
                            "server": host_name,
                            "host": host_name,
                            "server_name": host_name,
                            "quality": q_str,
                            "size": q_str,
                        })

        details["options"] = options

    except Exception as e:
        write_log(f"AnimeZid get_movie_details error: {e}")

    write_log(f"AnimeZid loaded {len(details['options'])} options for: {details['title']}")
    return details


def _resolve_source_launch(vid, sid):
    play_url = f"{BASE_URL}/play.php?vid={vid}"
    ctx = _open_playback_session(vid, play_url)
    if not ctx:
        return None

    create_url = ctx["create_url"]
    pb_v = ctx["pb_v"]
    session_id = ctx["session_id"]

    resolve_url = f"{create_url}/{urllib.parse.quote(str(session_id))}/sources/{urllib.parse.quote(str(sid))}/resolve"
    if pb_v & 1:
        for src in ctx["sources"]:
            if str(src.get("id")) == str(sid) and isinstance(src.get("r"), str) and src["r"].startswith("/web-playback/sessions/"):
                resolve_url = urllib.parse.urljoin(create_url, src["r"])
                break

    r_res = _post_pb(
        resolve_url, {},
        play_url, ctx["csrf"], ctx["pb_token"], pb_v, ctx["proof_salt"],
    )
    if not r_res:
        return None

    launch_url = r_res.get("launch_url")
    if not launch_url:
        return None
    if launch_url.startswith("/"):
        launch_url = urllib.parse.urljoin(create_url, launch_url)

    launch_headers = get_headers(referer=play_url)
    launch_headers.update({
        "Sec-Fetch-Site": "same-origin",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Dest": "iframe",
        "Sec-Fetch-User": "?1",
        "Upgrade-Insecure-Requests": "1",
    })
    r_launch = session.get(launch_url, headers=launch_headers, timeout=10, allow_redirects=False)
    final_url = r_launch.headers.get("Location") or r_launch.url
    write_log(f"AnimeZid resolved {sid} -> {final_url}")
    return final_url


def get_video_stream_url(watch_url):
    write_log(f"AnimeZid resolving video stream: {watch_url}")
    if not watch_url:
        return None

    final_embed = watch_url
    if "web-playback/resolve" in watch_url:
        parsed_q = urllib.parse.parse_qs(urllib.parse.urlparse(watch_url).query)
        vid = parsed_q.get("vid", [""])[0]
        sid = parsed_q.get("sid", [""])[0]
        if vid and sid:
            final_embed = _resolve_source_launch(vid, sid) or watch_url

    if not final_embed or not final_embed.startswith("http"):
        return None

    try:
        parser = LiteUrlParser()
        res = parser.resolve(final_embed)
        if res:
            return res
    except Exception as e:
        write_log(f"AnimeZid LiteUrlParser exception for {final_embed}: {e}")

    return {
        "type": "hls" if ".m3u8" in final_embed else "mp4",
        "stream_url": final_embed,
        "referer": BASE_URL,
        "user_agent": get_current_user_agent(),
    }


def get_direct_file_url(download_url):
    write_log(f"AnimeZid resolving download url: {download_url}")
    if not download_url:
        return None

    final_url = download_url
    if "web-playback/resolve" in download_url:
        parsed_q = urllib.parse.parse_qs(urllib.parse.urlparse(download_url).query)
        vid = parsed_q.get("vid", [""])[0]
        sid = parsed_q.get("sid", [""])[0]
        if vid and sid:
            final_url = _resolve_source_launch(vid, sid) or download_url

    if not final_url:
        return None

    try:
        parser = LiteUrlParser()
        res = parser.resolve(final_url)
        if res and isinstance(res, dict) and res.get("stream_url"):
            return res["stream_url"]
    except Exception:
        pass

    return final_url


def search(query):
    write_log(f"AnimeZid searching for: {query}")
    if not query:
        return []
    search_url = f"{BASE_URL}/search.php?keywords={urllib.parse.quote(query)}"
    return get_items_list(search_url)
