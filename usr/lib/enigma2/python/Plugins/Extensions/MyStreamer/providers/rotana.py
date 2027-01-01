import re
import urllib.parse
from bs4 import BeautifulSoup
import requests

from ..config import get_current_user_agent, write_log

BASE_URL = "https://rotana.net"
CHANNELS_PAGE_URL = "https://rotana.net/ar/channels?tz=420"
HIBRID_EMBED_API = "https://embed.hibridstreaming.com/livestreams"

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


def clean_title(title):
    if not title:
        return ""
    return re.sub(r"\s+", " ", title).strip()


ROTANA_CHANNELS = [
    {
        "id": "431",
        "key": "rotana-cinema",
        "hibrid_id": "b5a938fd-a563-4bc8-b76e-237a10ab2787",
        "name": "روتانا سينما السعودية (Rotana Cinema KSA)",
        "category": "cinema",
        "stream_name": "cinema_net-7Y83PP5adWixDF93",
        "logo": "https://s3.eu-central-1.amazonaws.com/rotana.website/channels/1688402472.webp",
        "desc": "قناة روتانا سينما السعودية - مش حتقدر تغمض عينيك، تعرض أحدث وأروع الأفلام العربية والمصرية على مدار الساعة بتقنية FHD."
    },
    {
        "id": "439",
        "key": "rotana-cinemamasr",
        "hibrid_id": "bc104d91-69a0-438b-9332-2ee2ca13ec96",
        "name": "روتانا سينما مصر (Rotana Cinema Masr)",
        "category": "cinema",
        "stream_name": "cinemamasr_net-7Y83PP5adWixDF93",
        "logo": "https://rotana.net/logos/cinemamasr/blue.png",
        "desc": "قناة روتانا سينما مصر - باقة من أضخم الإنتاجات السينمائية المصرية والعربية الكلاسيكية والحديثة."
    },
    {
        "id": "437",
        "key": "rotana-comedy",
        "hibrid_id": "948d2945-406d-4441-b397-49e6052dd3ec",
        "name": "روتانا كوميدي (Rotana Comedy)",
        "category": "cinema",
        "stream_name": "comedy_net-7Y83PP5adWixDF93",
        "logo": "https://s3.eu-central-1.amazonaws.com/rotana.website/channels/1688402522.webp",
        "desc": "قناة روتانا كوميدي - الضحك من القلب مع أجمل المسرحيات والأفلام والمسلسلات الكوميدية العربية."
    },
    {
        "id": "438",
        "key": "rotana-classical",
        "hibrid_id": "9114496f-6a07-4728-98f0-4a5ca589d84e",
        "name": "روتانا كلاسيك (Rotana Classic)",
        "category": "cinema",
        "stream_name": "classical_net-7Y83PP5adWixDF93",
        "logo": "https://s3.eu-central-1.amazonaws.com/rotana.website/channels/1688402529.webp",
        "desc": "قناة روتانا كلاسيك - كنوز الفن الجميل، أروع الأفلام الكلاسيكية من زمن الفن الجميل بالأبيض والأسود والألوان."
    },
    {
        "id": "436",
        "key": "rotana-drama",
        "hibrid_id": "dce57c8a-bdba-4d1a-8d31-02d11177a9e8",
        "name": "روتانا دراما (Rotana Drama)",
        "category": "drama",
        "stream_name": "drama_net-7Y83PP5adWixDF93",
        "logo": "https://s3.eu-central-1.amazonaws.com/rotana.website/channels/1688402515.webp",
        "desc": "قناة روتانا دراما - أحدث وأقوى المسلسلات الدرامية المصرية والخليجية والسورية والتركية."
    },
    {
        "id": "435",
        "key": "rotana-khaleejiya",
        "hibrid_id": "37b6b475-5687-49ae-a390-4d2f028fa2bc",
        "name": "روتانا خليجية (Rotana Khalijea HD)",
        "category": "drama",
        "stream_name": "khaleejiya_net-7Y83PP5adWixDF93",
        "logo": "https://s3.eu-central-1.amazonaws.com/rotana.website/channels/1688402508.webp",
        "desc": "قناة روتانا خليجية - صوت وصورة الخليج العربي، برامج حوارية واجتماعية ومسلسلات خليجية متميزة."
    },
    {
        "id": "434",
        "key": "rotana-lbc",
        "hibrid_id": "6ae6192c-7a82-4c93-afdf-8bc98bf635bb",
        "name": "إل بي سي (LBC)",
        "category": "drama",
        "stream_name": "lbc_net-7Y83PP5adWixDF93",
        "logo": "https://s3.eu-central-1.amazonaws.com/rotana.website/channels/1688402500.webp",
        "desc": "قناة LBC الفضائية - برامج ترفيهية ومنوعة ومسلسلات لبنانية وعربية حصرية."
    },
    {
        "id": "443",
        "key": "rotana-clip",
        "hibrid_id": "c15e6866-3035-481e-8d7a-bc800b080bef",
        "name": "روتانا كليب (Rotana Clip)",
        "category": "music",
        "stream_name": "clip_net-7Y83PP5adWixDF93",
        "logo": "https://s3.eu-central-1.amazonaws.com/rotana.website/channels/1688402593.webp",
        "desc": "قناة روتانا كليب - أحدث الفيديو كليبات والأغاني العربية الحصرية لنجوم الوطن العربي."
    },
    {
        "id": "444",
        "key": "rotana-music",
        "hibrid_id": "ec1a640e-0afe-4048-859b-04ab5c88d3cc",
        "name": "روتانا موسيقى (Rotana Music)",
        "category": "music",
        "stream_name": "music_net-7Y83PP5adWixDF93",
        "logo": "https://s3.eu-central-1.amazonaws.com/rotana.website/channels/1688402600.webp",
        "desc": "قناة روتانا موسيقى - الموسيقى العربية الأصيلة والحفلات الغنائية الكبرى وجلسات الطرب."
    },
    {
        "id": "446",
        "key": "rotana-risala",
        "hibrid_id": "f771974a-2569-467d-9bfe-9bc921c05a63",
        "name": "قناة الرسالة (Al Resalah)",
        "category": "islamic",
        "stream_name": "risala_net-7Y83PP5adWixDF93",
        "logo": "https://s3.eu-central-1.amazonaws.com/rotana.website/channels/1688402619.webp",
        "desc": "قناة الرسالة الفضائية - برامج إسلامية هادفة وفكر معتدل وتلاوات عطرة من القرآن الكريم."
    },
]

CATEGORIES = [
    {
        "title": "جميع قنوات روتانا (All Rotana Live Channels)",
        "url": f"{BASE_URL}/channels?cat=all",
        "type": "movie",
        "logo": "cat_live_logo.png",
    },
    {
        "title": "قنوات الأفلام والسينما (Movies & Cinema)",
        "url": f"{BASE_URL}/channels?cat=cinema",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "قنوات الدراما والمنوعات (Drama & Shows)",
        "url": f"{BASE_URL}/channels?cat=drama",
        "type": "movie",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "قنوات الأغاني والموسيقى (Music & Clips)",
        "url": f"{BASE_URL}/channels?cat=music",
        "type": "movie",
        "logo": "cat_live_logo.png",
    },
    {
        "title": "قنوات إسلامية وثقافية (Islamic & Cultural)",
        "url": f"{BASE_URL}/channels?cat=islamic",
        "type": "movie",
        "logo": "cat_live_logo.png",
    },
    {
        "title": "دليل البرامج وما يُعرض الآن (Live EPG / Now Playing)",
        "url": f"{BASE_URL}/channels?cat=epg",
        "type": "movie",
        "logo": "cat_live_logo.png",
    },
]


def get_categories():
    return CATEGORIES


def _normalize_name(name):
    if not name:
        return ""
    s = re.sub(r"\(.*?\)", "", name).strip().lower()
    s = s.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي")
    return re.sub(r"\s+", " ", s).strip()


def _fetch_live_epg():
    """Fetch current now-playing programs for each channel from rotana.net."""
    epg_data = {}
    try:
        resp = session.get(CHANNELS_PAGE_URL, headers=get_headers(), timeout=10)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.content, "html.parser")
            for b in soup.find_all(class_="exampleModalLongButton"):
                ch_name = b.get("data-channel-name", "").strip()
                title = b.get("data-title", "").strip()
                time_str = b.get("data-time", "").strip()
                desc = b.get("data-desc", "").strip()
                image = b.get("data-image", "").strip()
                is_live = str(b.get("data-live", "")).strip()

                if ch_name and (is_live == "1" or ch_name not in epg_data):
                    epg_data[ch_name] = {
                        "title": title,
                        "time": time_str,
                        "desc": desc,
                        "image": image,
                        "is_live": is_live == "1",
                    }
    except Exception as e:
        write_log(f"Rotana _fetch_live_epg error: {e}")
    return epg_data


def _fetch_channel_picons():
    """Extract official channel picon logos from div.img-box img with id=changeLogo{key}."""
    picons = {}
    try:
        resp = session.get(CHANNELS_PAGE_URL, headers=get_headers(), timeout=10)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.content, "html.parser")
            for img in soup.find_all("img"):
                img_id = img.get("id", "")
                src = img.get("src", "")
                if not src:
                    continue
                if img_id.startswith("changeLogo"):
                    key = img_id[len("changeLogo"):].strip()
                    picons[key] = src
    except Exception as e:
        write_log(f"Rotana _fetch_channel_picons error: {e}")
    return picons


def get_items_list(category_url):
    items = []
    try:
        write_log(f"Rotana fetching items: {category_url}")
        parsed = urllib.parse.urlparse(category_url)
        params = urllib.parse.parse_qs(parsed.query)
        cat_filter = params.get("cat", ["all"])[0]

        # Fetch current live program guide and channel picons
        epg = _fetch_live_epg()
        picons = _fetch_channel_picons()

        for ch in ROTANA_CHANNELS:
            ch_cat = ch.get("category", "")
            if cat_filter != "all" and cat_filter != "epg" and ch_cat != cat_filter:
                continue

            ch_name = ch["name"]
            ch_key = ch["key"]
            # Channel picon is the poster (no movie poster)
            picon = picons.get(ch_key) or ch["logo"]
            poster = picon
            backdrop = picon
            current_program = ""
            program_desc = ch["desc"]

            # Match EPG program using normalized channel name
            norm_ch = _normalize_name(ch_name)
            matched_epg = None
            for e_k, e_v in epg.items():
                norm_ek = _normalize_name(e_k)
                if norm_ek == norm_ch or norm_ek in norm_ch or norm_ch in norm_ek:
                    matched_epg = e_v
                    break

            if matched_epg:
                p_title = matched_epg.get("title", "")
                p_time = matched_epg.get("time", "")
                if p_title:
                    current_program = f" | الآن: {p_title}"
                    if p_time:
                        current_program += f" ({p_time})"
                if matched_epg.get("desc"):
                    program_desc = matched_epg["desc"]

            display_title = f"🔴 [مباشر] {ch_name}{current_program}"
            item_url = f"{BASE_URL}/channel/{ch_key}"

            items.append({
                "title": display_title,
                "url": item_url,
                "poster": poster,
                "backdrop": backdrop,
                "type": "movie",
                "year": "Live FHD",
                "quality": "1080p FHD",
                "rating": "100%",
                "thumb_alt": display_title,
                "plot": program_desc,
            })

        write_log(f"Rotana loaded {len(items)} live channels for category {cat_filter}")
    except Exception as e:
        write_log(f"Rotana get_items_list error: {e}")

    return items


def get_series_episodes(series_url):
    # Live TV channels do not have seasons/episodes
    return []


def _resolve_hibrid_livestream(hibrid_id):
    """Fetch live m3u8 playlist URL from Hibrid Streaming API."""
    if not hibrid_id:
        return None
    try:
        url = f"{HIBRID_EMBED_API}/{hibrid_id}"
        hdrs = {
            "User-Agent": get_current_user_agent(),
            "Referer": "https://rotana.net/",
            "Origin": "https://rotana.net",
            "X-Embed-Version": "VOD Embed v1.0",
        }
        r = session.get(url, headers=hdrs, timeout=8)
        if r.status_code == 200:
            data = r.json()
            stream_url = data.get("url")
            if stream_url:
                write_log(f"Rotana dynamic stream URL resolved: {stream_url}")
                return stream_url
    except Exception as e:
        write_log(f"Rotana _resolve_hibrid_livestream error: {e}")
    return None


def get_movie_details(movie_url):
    details = {
        "title": "",
        "poster": "",
        "backdrop": "",
        "rating": "100%",
        "year": "Live FHD",
        "quality": "1080p FHD",
        "meta": "بث مباشر • 1080p FHD • شبكة قنوات روتانا",
        "plot": "",
        "options": [],
    }

    try:
        write_log(f"Rotana fetching channel details: {movie_url}")
        # Find matching channel from ROTANA_CHANNELS
        matched_ch = None
        for ch in ROTANA_CHANNELS:
            if ch["key"] in movie_url or f"channel/{ch['id']}" in movie_url:
                matched_ch = ch
                break

        if not matched_ch and ROTANA_CHANNELS:
            matched_ch = ROTANA_CHANNELS[0]

        ch_name = matched_ch["name"]
        details["title"] = f"🔴 بث مباشر - {ch_name}"
        details["poster"] = matched_ch["logo"]
        details["backdrop"] = matched_ch["logo"]
        details["plot"] = matched_ch["desc"]

        # 1. Resolve dynamic master HLS stream URL from Hibrid API
        hibrid_id = matched_ch["hibrid_id"]
        live_m3u8 = _resolve_hibrid_livestream(hibrid_id)

        # 2. Direct fallback stream URL
        stream_name = matched_ch.get("stream_name", "")
        fallback_m3u8 = f"https://rotana.hibridcdn.net/rotananet/{stream_name}/playlist.m3u8" if stream_name else None

        if live_m3u8:
            details["options"].append({
                "quality": "[1080p FHD] البث المباشر الماستر (Hibrid Cloudflare CDN)",
                "watch_url": live_m3u8,
                "download_url": live_m3u8,
                "size": "Live Stream",
            })

        if fallback_m3u8 and fallback_m3u8 != live_m3u8:
            details["options"].append({
                "quality": "[FHD Backup] البث المباشر الاحتياطي (Direct CDN)",
                "watch_url": fallback_m3u8,
                "download_url": fallback_m3u8,
                "size": "Live Backup",
            })

        if not details["options"] and fallback_m3u8:
            details["options"].append({
                "quality": "[1080p FHD] البث المباشر (Direct Stream)",
                "watch_url": fallback_m3u8,
                "download_url": fallback_m3u8,
                "size": "Live Stream",
            })

        write_log(f"Rotana channel details loaded {len(details['options'])} options for {ch_name}")
    except Exception as e:
        write_log(f"Rotana get_movie_details error: {e}")

    return details


def get_video_stream_url(watch_page_url):
    try:
        write_log(f"Rotana resolving stream URL: {watch_page_url}")
        if isinstance(watch_page_url, dict) and watch_page_url.get("stream_url"):
            return watch_page_url

        if watch_page_url.startswith("http"):
            return {
                "type": "hls",
                "stream_url": watch_page_url,
                "referer": "https://rotana.net/",
                "user_agent": get_current_user_agent(),
            }
    except Exception as e:
        write_log(f"Rotana get_video_stream_url error: {e}")
    return watch_page_url


def get_direct_file_url(download_page_url):
    return download_page_url


def search(query):
    items = []
    try:
        write_log(f"Rotana searching for: {query}")
        q_clean = query.lower().strip()
        all_channels = get_items_list(f"{BASE_URL}/channels?cat=all")
        for item in all_channels:
            t = item.get("title", "").lower()
            p = item.get("plot", "").lower()
            if q_clean in t or q_clean in p:
                items.append(item)
    except Exception as e:
        write_log(f"Rotana search error: {e}")
    return items
