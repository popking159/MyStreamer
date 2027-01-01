import base64
import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log
from .urlparser import LiteUrlParser

BASE_URL = "https://syrialive.lol"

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


def _normalize_url(url, base=BASE_URL):
    if not url:
        return ""
    u = str(url).strip()
    if u.startswith("//"):
        return "https:" + u
    if not u.startswith("http://") and not u.startswith("https://"):
        return urllib.parse.urljoin(f"{base}/", u)
    return u


def _request_get(url, referer=None, timeout=10):
    norm_url = _normalize_url(url)
    try:
        resp = session.get(norm_url, headers=get_headers(referer=referer), timeout=timeout)
        if resp.status_code == 200:
            return resp
        write_log(f"SyriaLive _request_get status {resp.status_code} for {norm_url}")
    except Exception as e:
        write_log(f"SyriaLive _request_get error on {norm_url}: {e}")
    return None


def clean_title(title):
    if not title:
        return ""
    t = str(title).strip()
    t = re.sub(r"[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]", " ", t)
    t = re.sub(r"[\s\-–—|_]*(?:موقع\s+)?سوريا\s*لايف.*$", "", t, flags=re.IGNORECASE).strip()
    t = re.sub(r"[\s\-–—|_]*(?:syrialive|syria\s*live).*$", "", t, flags=re.IGNORECASE).strip()
    t = re.sub(r"\s+", " ", t).strip()
    return t


def get_categories():
    write_log("SyriaLive fetching categories")
    return [
        {
            "title": "مباريات اليوم (Today's Matches)",
            "url": f"{BASE_URL}/matches-today/",
            "icon": "cat_mix.png",
        },
        {
            "title": "مباريات الغد (Tomorrow's Matches)",
            "url": f"{BASE_URL}/matches-tomorrow/",
            "icon": "cat_mix.png",
        },
        {
            "title": "مباريات الأمس (Yesterday's Matches)",
            "url": f"{BASE_URL}/matches-yesterday/",
            "icon": "cat_mix.png",
        },
    ]


def _parse_match_card(card):
    if not card:
        return None

    a_tag = card.select_one("a.kora-card-main")
    if not a_tag or not a_tag.get("href"):
        a_tag = card.find("a", href=True)
    if not a_tag:
        return None

    match_url = _normalize_url(a_tag["href"], BASE_URL)

    # Teams
    t1_el = card.select_one(".right-team .team-name")
    tm1 = t1_el.get_text(strip=True) if t1_el else ""
    l1_el = card.select_one(".right-team .team-logo img")
    logo1 = ""
    if l1_el:
        logo1 = _normalize_url(l1_el.get("data-src") or l1_el.get("src") or "", BASE_URL)

    t2_el = card.select_one(".left-team .team-name")
    tm2 = t2_el.get_text(strip=True) if t2_el else ""
    l2_el = card.select_one(".left-team .team-logo img")
    logo2 = ""
    if l2_el:
        logo2 = _normalize_url(l2_el.get("data-src") or l2_el.get("src") or "", BASE_URL)

    if not tm1 and not tm2:
        return None

    # League
    league = card.get("data-league") or ""
    if not league:
        lg_el = card.select_one(".match-league")
        league = lg_el.get_text(strip=True) if lg_el else ""

    # Channel
    ch_el = card.select_one(".match-channel")
    ch_name = ch_el.get_text(strip=True) if ch_el else ""

    # Status, Score, Time
    st_el = card.select_one(".match-status")
    status = st_el.get_text(strip=True) if st_el else ""

    sc_el = card.select_one(".match-score")
    score = sc_el.get_text(strip=True) if sc_el else ""

    time_el = card.select_one(".match-time")
    match_time = time_el.get_text(strip=True) if time_el else ""

    classes = card.get("class", [])
    is_live = "is-live" in classes or "status-live" in classes or "جارية" in status
    is_fin = "is-ended" in classes or "is-end" in classes or "انتهت" in status
    status_txt = "مباشر" if is_live else ("انتهت" if is_fin else (status or "لم تبدأ"))

    match_name = f"{tm1} vs {tm2}"
    formatted_title = f"⚽ {match_name}"
    if score and (is_live or is_fin):
        formatted_title += f" ({score})"
    if match_time:
        formatted_title += f" | {match_time}"
    if ch_name and ch_name != "غير معروف":
        formatted_title += f" | {ch_name}"

    poster = logo1 or logo2
    backdrop = logo2 or logo1

    return {
        "title": formatted_title,
        "original_title": match_name,
        "url": match_url,
        "poster": poster,
        "backdrop": backdrop,
        "year": match_time,
        "duration": status_txt or match_time,
        "quality": "HD",
        "rating": score or ("LIVE" if is_live else ("انتهت" if is_fin else "Match")),
        "type": "movie",
        "is_match": True,
        "team1": tm1,
        "team2": tm2,
        "logo1": logo1,
        "logo2": logo2,
        "score": score,
        "match_time": match_time,
        "status": status_txt,
        "is_live": is_live,
        "is_finished": is_fin,
        "channel": ch_name,
        "commentator": "",
        "league": league,
    }


def get_items_list(url):
    write_log(f"SyriaLive fetching items: {url}")
    items = []
    resp = _request_get(url)
    if not resp:
        return items

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        match_cards = soup.select(".kora-match-card")
        seen_urls = set()

        for card in match_cards:
            parsed = _parse_match_card(card)
            if not parsed or parsed["url"] in seen_urls:
                continue
            seen_urls.add(parsed["url"])
            items.append(parsed)

    except Exception as e:
        write_log(f"SyriaLive get_items_list error: {e}")

    write_log(f"SyriaLive loaded {len(items)} matches from {url}")
    return items


def get_series_episodes(series_url):
    return []


def get_movie_details(url):
    write_log(f"SyriaLive fetching details: {url}")
    details = {
        "title": "",
        "original_title": "",
        "url": url,
        "poster": "",
        "backdrop": "",
        "plot": "",
        "rating": "LIVE",
        "year": "",
        "genre": "رياضة, بث مباشر",
        "quality": "HD",
        "options": [],
        "type": "movie",
        "is_match": True,
        "team1": "",
        "team2": "",
        "logo1": "",
        "logo2": "",
        "score": "",
        "status": "",
        "match_time": "",
        "league": "",
        "channel": "",
        "commentator": "",
    }

    resp = _request_get(url)
    if not resp:
        return details

    try:
        html = resp.text
        soup = BeautifulSoup(html, "html.parser")

        # Title
        h1 = soup.find("h1")
        raw_title = h1.get_text(strip=True) if h1 else ""
        if not raw_title and soup.title:
            raw_title = soup.title.get_text(strip=True)
        details["title"] = clean_title(raw_title)
        details["original_title"] = raw_title

        # Teams and scoreboard from .coMatch or .sl-match-hero
        hero = soup.find(class_=lambda c: c and ("coMatch" in c or "sl-match-hero" in c))
        if hero:
            teams = hero.select(".sl-team")
            if len(teams) >= 2:
                t1_name = teams[0].select_one(".sl-team-name")
                t2_name = teams[1].select_one(".sl-team-name")
                if t1_name:
                    details["team1"] = t1_name.get_text(strip=True)
                if t2_name:
                    details["team2"] = t2_name.get_text(strip=True)

                l1_img = teams[0].select_one(".sl-team-logo img")
                if l1_img:
                    details["logo1"] = _normalize_url(
                        l1_img.get("data-src") or l1_img.get("src") or "", BASE_URL)
                l2_img = teams[1].select_one(".sl-team-logo img")
                if l2_img:
                    details["logo2"] = _normalize_url(
                        l2_img.get("data-src") or l2_img.get("src") or "", BASE_URL)

            score_el = hero.select_one(".sl-score")
            if score_el:
                details["score"] = score_el.get_text(strip=True)

            st_el = hero.select_one(".sl-status-badge")
            if st_el:
                details["status"] = st_el.get_text(strip=True)

            lg_el = hero.select_one(".sl-match-league")
            if lg_el:
                details["league"] = lg_el.get_text(strip=True).replace("🏆", "").strip()

        # Metadata table
        for tr in soup.select("table tr"):
            cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
            if len(cells) >= 2:
                key, val = cells[0].strip(), cells[1].strip()
                if "بطولة" in key and not details["league"]:
                    details["league"] = val
                elif "قناة" in key and not details["channel"]:
                    details["channel"] = val
                elif "توقيت" in key and not details["match_time"]:
                    details["match_time"] = val
                elif "حالة" in key and not details["status"]:
                    details["status"] = val
                elif "معلق" in key and not details["commentator"]:
                    details["commentator"] = val

        # Commentator from body text if still empty
        if not details["commentator"] or any(k in details["commentator"] for k in ["غير معروف", "غير"]):
            comm_m = re.search(r"(?:المعلق المسجّل|معلق المباراة|المعلق)[:\s]*([^\n.<]+)", html)
            if comm_m:
                c_val = comm_m.group(1).strip()
                if any(k in c_val for k in ["غير معروف", "غير محدد"]):
                    details["commentator"] = ""
                else:
                    c_val = re.sub(r"[\-–—|_].*$", "", c_val).strip()
                    details["commentator"] = c_val
            else:
                details["commentator"] = ""

        # Poster & Backdrop
        poster = details["logo1"] or details["logo2"]
        if not poster:
            for img in soup.select(".team-logo img, .sl-single-match img, .match-container img"):
                p_src = img.get("data-src") or img.get("src") or ""
                if p_src and not p_src.startswith("data:"):
                    poster = _normalize_url(p_src, BASE_URL)
                    break
        details["poster"] = poster
        details["backdrop"] = details["logo2"] or poster

        # Plot
        plot_lines = []
        if details["league"]:
            plot_lines.append(f"🏆 البطولة: {details['league']}")
        if details["channel"]:
            plot_lines.append(f"📺 القناة: {details['channel']}")
        if details["commentator"]:
            plot_lines.append(f"🎙️ المعلق: {details['commentator']}")
        if details["match_time"]:
            plot_lines.append(f"⏰ التوقيت: {details['match_time']}")
        if details["status"]:
            plot_lines.append(f"📌 الحالة: {details['status']}")
        details["plot"] = "\n".join(plot_lines) if plot_lines else details["title"]

        # Find Match ID
        mid = None
        card_id = soup.select_one("[data-match-id]")
        if card_id:
            mid = card_id.get("data-match-id")
        if not mid:
            m = re.search(r"postid-(\d+)", html) or re.search(r'["\']id["\']\s*:\s*(\d+)', html)
            if m:
                mid = m.group(1)

        options = []
        player_url = None

        if mid:
            try:
                # 1. Fetch token
                tok_url = f"{BASE_URL}/wp-json/msp/v1/token?id={mid}"
                r_tok = session.get(tok_url, headers=get_headers(referer=url), timeout=6)
                if r_tok.status_code == 200:
                    tok_data = r_tok.json()
                    tok = tok_data.get("t")
                    if tok:
                        # 2. Fetch stream url
                        stream_url = f"{BASE_URL}/wp-json/msp/v1/stream?id={mid}&t={tok}"
                        r_stream = session.get(stream_url, headers=get_headers(referer=url), timeout=6)
                        if r_stream.status_code == 200:
                            player_url = r_stream.json().get("url")
            except Exception as e_api:
                write_log(f"SyriaLive msp API error: {e_api}")

        # If player_url is found (e.g. https://ttt.thgi.online/albaplayer/bein1/)
        if player_url:
            write_log(f"SyriaLive resolved player URL: {player_url}")
            if "albaplayer" in player_url:
                try:
                    r_alba = session.get(player_url, headers=get_headers(referer=url), timeout=6)
                    if r_alba.status_code == 200:
                        alba_soup = BeautifulSoup(r_alba.text, "html.parser")
                        menu = alba_soup.find("ul", class_="aplr-menu")
                        server_links = []
                        if menu:
                            for a in menu.find_all("a", href=True):
                                s_name = a.get_text(" ", strip=True)
                                s_href = _normalize_url(a["href"], player_url)
                                server_links.append((s_name, s_href))

                        if not server_links:
                            server_links.append(("البث الرئيسي", player_url))

                        for s_name, s_url in server_links:
                            options.append({
                                "title": f"[بث مباشر] - {s_name}",
                                "action": "watch",
                                "watch_url": s_url,
                                "server": s_name,
                                "host": s_name,
                                "server_name": s_name,
                                "quality": "HD",
                                "size": "LIVE",
                            })
                except Exception as e_alba:
                    write_log(f"SyriaLive albaplayer menu error: {e_alba}")
            else:
                options.append({
                    "title": "[بث مباشر] - البث المباشر",
                    "action": "watch",
                    "watch_url": player_url,
                    "server": "SyriaLive",
                    "host": "SyriaLive",
                    "server_name": "SyriaLive",
                    "quality": "HD",
                    "size": "LIVE",
                })

        # Fallback to iframes in the page or slot
        if not options:
            for ifr in soup.find_all("iframe"):
                src = ifr.get("src") or ifr.get("data-src")
                if src and src != "about:blank":
                    ifr_url = _normalize_url(src, BASE_URL)
                    options.append({
                        "title": "[بث مباشر] - مشغل بديل",
                        "action": "watch",
                        "watch_url": ifr_url,
                        "server": "Server",
                        "host": "Server",
                        "server_name": "Server",
                        "quality": "HD",
                        "size": "LIVE",
                    })

        details["options"] = options

    except Exception as e:
        write_log(f"SyriaLive get_movie_details error: {e}")

    write_log(f"SyriaLive loaded {len(details['options'])} options for: {details['title']}")
    return details


def get_video_stream_url(watch_url):
    write_log(f"SyriaLive resolving video stream: {watch_url}")
    if not watch_url:
        return None

    try:
        # If it's an albaplayer server link
        if "albaplayer" in watch_url:
            r = session.get(watch_url, headers=get_headers(referer=f"{BASE_URL}/"), timeout=8)
            text = r.text

            # 1. AlbaPlayerControl('base64_encoded_url', 'hls')
            m_ctrl = re.search(r'''AlbaPlayerControl\(['"]([^'"]+)['"],\s*['"]([^'"]+)['"]''', text)
            if m_ctrl:
                b64_val = m_ctrl.group(1).strip()
                try:
                    decoded = base64.b64decode(b64_val).decode("utf-8", errors="ignore").strip()
                    if decoded.startswith("http") or ".m3u8" in decoded:
                        return {
                            "type": "hls",
                            "stream_url": decoded,
                            "referer": watch_url,
                            "user_agent": get_current_user_agent(),
                        }
                except Exception:
                    pass

            # 2. Clappr source: "https://...m3u8"
            m_clappr = re.search(r'''source:\s*['"]([^'"]+\.m3u8[^'"]*)['"]''', text)
            if m_clappr:
                return {
                    "type": "hls",
                    "stream_url": m_clappr.group(1).strip(),
                    "referer": watch_url,
                    "user_agent": get_current_user_agent(),
                }

            # 3. Direct m3u8 in page
            m3u8s = re.findall(r'''https?://[^\s"'<>]+\.m3u8[^\s"'<>]*''', text)
            for m in m3u8s:
                if any(k in m for k in ["hls", "live", "stream", "playlist", "master"]):
                    return {
                        "type": "hls",
                        "stream_url": m,
                        "referer": watch_url,
                        "user_agent": get_current_user_agent(),
                    }

            # 4. Syria-player iframe (hex encoded document.write)
            m_syria = re.search(r'''<iframe[^>]+src=['"]([^'"]*syria-player[^'"]*)['"]''', text)
            if m_syria:
                syr_url = m_syria.group(1).strip()
                try:
                    syr_resp = session.get(syr_url, headers=get_headers(referer=watch_url), timeout=6)
                    hex_m = re.search(r'document\.write\("([^"]+)"\)', syr_resp.text)
                    if hex_m:
                        decoded = bytes.fromhex(hex_m.group(1).replace(r"\x", "")).decode("utf-8", errors="ignore")
                        s_m = re.findall(r'''https?://[^\s"'<>]+\.m3u8[^\s"'<>]*''', decoded)
                        if s_m:
                            return {
                                "type": "hls",
                                "stream_url": s_m[0],
                                "referer": syr_url,
                                "user_agent": get_current_user_agent(),
                            }
                except Exception as e_syr:
                    write_log(f"SyriaLive syria-player error: {e_syr}")

            # 5. Shootsimo iframe
            m_shoot = re.search(r'''<iframe[^>]+src=['"]([^'"]*shootsimo[^'"]*)['"]''', text)
            if m_shoot:
                sh_url = m_shoot.group(1).strip()
                try:
                    sh_resp = session.get(sh_url, headers=get_headers(referer=watch_url), timeout=6)
                    sh_m = re.findall(r'''https?://[^\s"'<>]+\.m3u8[^\s"'<>]*''', sh_resp.text)
                    if sh_m:
                        return {
                            "type": "hls",
                            "stream_url": sh_m[0],
                            "referer": sh_url,
                            "user_agent": get_current_user_agent(),
                        }
                except Exception as e_sh:
                    write_log(f"SyriaLive shootsimo error: {e_sh}")

            # 6. Check any inner iframe
            soup = BeautifulSoup(text, "html.parser")
            for ifr in soup.find_all("iframe"):
                src = ifr.get("src")
                if src and src != "about:blank":
                    parser = LiteUrlParser()
                    res = parser.resolve(src, referer=watch_url)
                    if res:
                        return res

        # Fallback to LiteUrlParser
        parser = LiteUrlParser()
        res = parser.resolve(watch_url, referer=f"{BASE_URL}/")
        if res:
            return res

    except Exception as e:
        write_log(f"SyriaLive resolve error on {watch_url}: {e}")

    return None
