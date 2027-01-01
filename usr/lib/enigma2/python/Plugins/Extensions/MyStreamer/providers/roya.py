import re
import urllib.parse
import requests

from ..config import get_current_user_agent, write_log

BASE_URL = "https://roya.tv"
LIVE_STREAM_URL = "https://roya.tv/live-stream"
TICKET_API = "https://ticket.roya-tv.com/api/v5/fastchannel"
SCHEDULE_API = "https://backend.roya.tv/api/v01/homepage/schedule?device_size=Size03Q40&device_type=1"

session = requests.Session()
adapter = requests.adapters.HTTPAdapter(
    pool_connections=10, pool_maxsize=10, max_retries=3)
session.mount("http://", adapter)
session.mount("https://", adapter)


def get_headers():
    return {
        "User-Agent": get_current_user_agent(),
        "Referer": f"{BASE_URL}/",
        "Origin": BASE_URL,
    }


def clean_title(title):
    if not title:
        return ""
    return re.sub(r"\s+", " ", title).strip()


ROYA_CHANNELS = [
    {
        "id": "1",
        "key": "roya-tv",
        "name": "رؤيا TV الفضائية (Roya TV HD)",
        "category": "main",
        "stream_url": "https://live.kwikmotion.com/royatvpublic/royatv.smil/playlist.m3u8",
        "logo": "https://img.roya.tv/imagechanger/Size01Q40R927/storage/app/public/images/channels/iMoPuU3u5qnqMsL.png",
        "backdrop": "https://img.roya.tv/imagechanger/Size01Q40R169/storage/app/public/images/channels/Dbal4LnS8lWDLAF.png",
        "desc": "قناة رؤيا الفضائية الرئيسية - القناة الأردنية الرائدة للمعلومات والترفيه والبرامج الحوارية والإخبارية لجميع أفراد الأسرة.",
    },
    {
        "id": "2",
        "key": "roya-drama",
        "name": "رؤيا دراما (Roya Drama HD)",
        "category": "drama",
        "stream_url": "https://playlist.fasttvcdn.com/pl/a2le4pbpa6rpzv147haf4w/drama/playlist.m3u8",
        "logo": "https://roya.tv/images/roya-logo.png",
        "backdrop": "https://roya.tv/images/roya-logo.png",
        "desc": "قناة رؤيا دراما - باقة متميزة من أضخم الإنتاجات الدرامية والمسلسلات العربية والمصرية والسورية والخليجية على مدار الساعة بدقة عالية.",
    },
    {
        "id": "3",
        "key": "roya-comedy",
        "name": "رؤيا كوميدي (Roya Comedy HD)",
        "category": "comedy",
        "stream_url": "https://fast.kwikmotion.com/roya/comedy/playlist.m3u8",
        "logo": "https://img.roya.tv/imagechanger/Size01Q40R927/storage/app/public/images/channels/GACtHgmN6t9X6RO.png",
        "backdrop": "https://img.roya.tv/imagechanger/Size01Q40R927/storage/app/public/images/channels/GACtHgmN6t9X6RO.png",
        "desc": "قناة رؤيا كوميدي - أجمل البرامج والمسلسلات الكوميدية والاسكتشات والمقاطع الترفيهية لرسم الضحكة وإسعاد المشاهدين.",
    },
    {
        "id": "4",
        "key": "roya-kitchen",
        "name": "مطبخ رؤيا (Roya Kitchen HD)",
        "category": "cooking",
        "stream_url": "https://fast.kwikmotion.com/roya/kitchen/playlist.m3u8",
        "logo": "https://img.roya.tv/imagechanger/Size01Q40R927/storage/app/public/images/channels/y2AB2KZz3UMXtyK.png",
        "backdrop": "https://img.roya.tv/imagechanger/Size01Q40R927/storage/app/public/images/channels/y2AB2KZz3UMXtyK.png",
        "desc": "قناة مطبخ رؤيا - أشهى الأطباق والوصفات الرئيسية العربية والعالمية مع ألمع شيفات الوطن العربي على مدار 24 ساعة.",
    },
    {
        "id": "14",
        "key": "roya-kids",
        "name": "رؤيا كيدز للأطفال (Roya Kids HD)",
        "category": "kids",
        "stream_url": "https://fast.kwikmotion.com/roya/kids/playlist.m3u8",
        "logo": "https://img.roya.tv/imagechanger/Size01Q40R927/storage/app/public/images/channels/VSROVRDy7vqATP2.png",
        "backdrop": "https://img.roya.tv/imagechanger/Size01Q40R927/storage/app/public/images/channels/VSROVRDy7vqATP2.png",
        "desc": "قناة رؤيا كيدز - محتوى آمن وترفيهي وهادف للأطفال، أناشيد ورسوم متحركة وبرامج تعليمية تفاعلية تنمي مهارات الطفل.",
    },
    {
        "id": "6",
        "key": "roya-doc",
        "name": "رؤيا الوثائقية (Roya Documentaries HD)",
        "category": "other",
        "stream_url": "https://fast.kwikmotion.com/roya/documentaries/playlist.m3u8",
        "logo": "https://img.roya.tv/imagechanger/Size01Q40R927/storage/app/public/images/channels/O3Ghqm99JvIWQe7.png",
        "backdrop": "https://img.roya.tv/imagechanger/Size01Q40R169/storage/app/public/images/channels/KGvKaF7CNscV5bL.png",
        "desc": "قناة رؤيا الوثائقية - مجموعة مختارة من أروع الأفلام والبرامج الوثائقية العلمية والتاريخية والسياسية المترجمة والعربية.",
    },
    {
        "id": "8",
        "key": "roya-chefman",
        "name": "شيف مان (Chef Man HD)",
        "category": "cooking",
        "stream_url": "https://fast.kwikmotion.com/roya/chefman/playlist.m3u8",
        "logo": "https://img.roya.tv/imagechanger/Size01Q40R927/storage/app/public/images/channels/xUxUesrlmWmoLXa.png",
        "backdrop": "https://img.roya.tv/imagechanger/Size01Q40R927/storage/app/public/images/channels/xUxUesrlmWmoLXa.png",
        "desc": "قناة شيف مان - جولات الشيف تيمور الموج حول العالم لاستكشاف وتذوق أشهى وأغرب الأطباق والمأكولات الشعبية والعالمية.",
    },
    {
        "id": "9",
        "key": "roya-jalta",
        "name": "جلطة كوميدي (Jalta TV)",
        "category": "comedy",
        "stream_url": "https://fast.kwikmotion.com/roya/jalta/playlist.m3u8",
        "logo": "https://img.roya.tv/imagechanger/Size01Q40R927/storage/app/public/images/channels/iGOv0WSHSgqsrDU.png",
        "backdrop": "https://img.roya.tv/imagechanger/Size01Q40R169/storage/app/public/images/channels/2EkAxTby0IclIGI.png",
        "desc": "قناة جلطة - المسلسل الكوميدي الاجتماعي الشهير بطولة النجمة أمل الدباس والقدير زهير النوباني حول حياة العائلة واليوميات الطريفة.",
    },
    {
        "id": "10",
        "key": "roya-watan",
        "name": "وطن ع وتر (Watan Ala Watar TV)",
        "category": "comedy",
        "stream_url": "https://fast.kwikmotion.com/roya/watan-ala-watar/playlist.m3u8",
        "logo": "https://img.roya.tv/imagechanger/Size01Q40R927/storage/app/public/images/channels/ZdjIM7D9nb9wyQh.png",
        "backdrop": "https://img.roya.tv/imagechanger/Size01Q40R169/storage/app/public/images/channels/YXr2a7Ghuogyn49.png",
        "desc": "قناة وطن ع وتر - المسلسل النقدي الساخر بطولة عماد فراجين ومنال عوض، معالجة فكاهية جريئة لقضايا المجتمع العربي المعاصرة.",
    },
    {
        "id": "13",
        "key": "roya-setnakhat",
        "name": "ست النكهات (Set El Nakhat HD)",
        "category": "cooking",
        "stream_url": "https://fast.kwikmotion.com/roya/set_el_nakhat/playlist.m3u8",
        "logo": "https://img.roya.tv/imagechanger/Size01Q40R927/storage/app/public/images/channels/i3HD9nf6Cv6CGz0.png",
        "backdrop": "https://img.roya.tv/imagechanger/Size01Q40R927/storage/app/public/images/channels/i3HD9nf6Cv6CGz0.png",
        "desc": "قناة ست النكهات - منافسات الطهي الحماسية لاختيار أفضل شيف وتقديم أروع الوصفات والأطباق البيتية المبتكرة.",
    },
    {
        "id": "11",
        "key": "roya-hayba",
        "name": "مسلسل الهيبة (Al Hayba TV)",
        "category": "drama",
        "stream_url": "https://playlist.fasttvcdn.com/pl/toa2uuhhygheuly7xtuqrg/alhayba/playlist.m3u8",
        "logo": "https://roya.tv/images/roya-logo.png",
        "backdrop": "https://roya.tv/images/roya-logo.png",
        "desc": "قناة مسلسل الهيبة - عرض متواصل على مدار 24 ساعة لجميع أجزاء ومواسم ملحمة جبل شيخ الجبل ونخبة نجوم الدراما المشتركة.",
    },
    {
        "id": "12",
        "key": "roya-ayman",
        "name": "أيمن زيدان (Ayman Zaydan TV)",
        "category": "drama",
        "stream_url": "https://playlist.fasttvcdn.com/pl/toa2uuhhygheuly7xtuqrg/ayman-zaydan/playlist.m3u8",
        "logo": "https://roya.tv/images/roya-logo.png",
        "backdrop": "https://roya.tv/images/roya-logo.png",
        "desc": "قناة النجم العربي أيمن زيدان - باقة من أروع مسلسلات الفنان السوري القدير الكوميدية والتراجيدية الخالدة.",
    },
    {
        "id": "7",
        "key": "roya-qubbeh",
        "name": "حارة القبة (Haret Al Qubbeh TV)",
        "category": "drama",
        "stream_url": "https://playlist.fasttvcdn.com/pl/toa2uuhhygheuly7xtuqrg/haret-alqubbeh/playlist.m3u8",
        "logo": "https://roya.tv/images/roya-logo.png",
        "backdrop": "https://roya.tv/images/roya-logo.png",
        "desc": "قناة حارة القبة - مسلسل البيئة الشامية والدراما التاريخية الحافل بالتشويق والأسرار والصراعات المشوقة.",
    },
    {
        "id": "5",
        "key": "roya-redbull",
        "name": "ريد بول تي في (Red Bull TV Sports)",
        "category": "other",
        "stream_url": "https://playlist.fasttvcdn.com/pl/toa2uuhhygheuly7xtuqrg/redbull/playlist.m3u8",
        "logo": "https://roya.tv/images/roya-logo.png",
        "backdrop": "https://roya.tv/images/roya-logo.png",
        "desc": "قناة ريد بول تي في - تغطيات حية لبطولات الرياضات الخطرة والمغامرات والأكشن والإثارة حول العالم من Red Bull.",
    },
    {
        "id": "15",
        "key": "roya-ramadan",
        "name": "مسلسلات رمضان (Ramadan Series TV)",
        "category": "drama",
        "stream_url": "https://playlist.fasttvcdn.com/pl/b5o0n0yua1gaoemdl3kdtg/Ramadan-2026/playlist.m3u8",
        "logo": "https://roya.tv/images/roya-logo.png",
        "backdrop": "https://roya.tv/images/roya-logo.png",
        "desc": "قناة مسلسلات رمضان - أحدث الأعمال والمسلسلات الدرامية الرمضانية العربية والخليجية والمصرية على مدار الساعة.",
    },
]

CATEGORIES = [
    {
        "title": "جميع قنوات باقة رؤيا (All Roya Live Channels)",
        "url": f"{BASE_URL}/channels?cat=all",
        "type": "movie",
        "logo": "cat_live_logo.png",
    },
    {
        "title": "قنوات البث الفضائي والعام (Main Broadcasts)",
        "url": f"{BASE_URL}/channels?cat=main",
        "type": "movie",
        "logo": "cat_live_logo.png",
    },
    {
        "title": "قنوات الدراما والمسلسلات (Drama & Series)",
        "url": f"{BASE_URL}/channels?cat=drama",
        "type": "movie",
        "logo": "cat_series_logo.png",
    },
    {
        "title": "قنوات الكوميديا والترفيه (Comedy & Shows)",
        "url": f"{BASE_URL}/channels?cat=comedy",
        "type": "movie",
        "logo": "cat_movies_logo.png",
    },
    {
        "title": "قنوات الطبخ والطهي (Cooking & Kitchen)",
        "url": f"{BASE_URL}/channels?cat=cooking",
        "type": "movie",
        "logo": "cat_live_logo.png",
    },
    {
        "title": "قنوات الأطفال والناشئة (Kids & Animation)",
        "url": f"{BASE_URL}/channels?cat=kids",
        "type": "movie",
        "logo": "cat_live_logo.png",
    },
    {
        "title": "قنوات وثائقية ورياضية (Documentaries & Sports)",
        "url": f"{BASE_URL}/channels?cat=other",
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
    """Fetch current now-playing programs for Roya TV from backend API."""
    epg_data = {}
    try:
        resp = session.get(SCHEDULE_API, headers=get_headers(), timeout=6)
        if resp.status_code == 200:
            data = resp.json()
            for block in data.get("data", []):
                for item in block.get("items", []):
                    prog = item.get("programs", {})
                    p_name = prog.get("name", "").strip()
                    p_desc = prog.get("description", "").strip()
                    p_status = prog.get("status", "").strip()
                    flag = prog.get("status_flag", -99)
                    if flag == 0 or "تشاهدون الآن" in p_status:
                        epg_data["roya-tv"] = {
                            "title": p_name,
                            "status": p_status,
                            "desc": p_desc,
                            "is_live": True,
                        }
                        break
    except Exception as e:
        write_log(f"Roya _fetch_live_epg error: {e}")
    return epg_data


def _resolve_roya_stream(channel_id):
    """Fetch dynamic HLS m3u8 ticket URL from ticket.roya-tv.com API."""
    if not channel_id:
        return None
    try:
        url = f"{TICKET_API}/{channel_id}?device_type=1"
        r = session.get(url, headers=get_headers(), timeout=6)
        if r.status_code == 200:
            res = r.json()
            secured_url = res.get("data", {}).get("secured_url")
            if secured_url:
                write_log(f"Roya dynamic stream resolved for {channel_id}: {secured_url}")
                return secured_url
    except Exception as e:
        write_log(f"Roya _resolve_roya_stream error: {e}")
    return None


def get_items_list(category_url):
    items = []
    try:
        write_log(f"Roya fetching items: {category_url}")
        parsed = urllib.parse.urlparse(category_url)
        params = urllib.parse.parse_qs(parsed.query)
        cat_filter = params.get("cat", ["all"])[0]

        epg = _fetch_live_epg()

        for ch in ROYA_CHANNELS:
            ch_cat = ch.get("category", "")
            if cat_filter != "all" and cat_filter != "epg" and ch_cat != cat_filter:
                continue

            ch_name = ch["name"]
            ch_key = ch["key"]
            poster = ch["logo"]
            backdrop = ch.get("backdrop") or poster
            current_program = ""
            program_desc = ch["desc"]

            matched_epg = epg.get(ch_key)
            if matched_epg:
                p_title = matched_epg.get("title", "")
                if p_title:
                    current_program = f" | الآن: {p_title}"
                if matched_epg.get("desc"):
                    program_desc = matched_epg["desc"]

            display_title = f"🔴 [مباشر] {ch_name}{current_program}"
            item_url = f"{BASE_URL}/live-stream/{ch['id']}"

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

        write_log(f"Roya loaded {len(items)} live channels for category {cat_filter}")
    except Exception as e:
        write_log(f"Roya get_items_list error: {e}")

    return items


def get_series_episodes(series_url):
    # Live TV channels do not have seasons/episodes
    return []


def get_movie_details(movie_url):
    details = {
        "title": "",
        "poster": "",
        "backdrop": "",
        "rating": "100%",
        "year": "Live FHD",
        "quality": "1080p FHD",
        "meta": "بث مباشر • 1080p FHD • شبكة قنوات رؤيا الفضائية",
        "plot": "",
        "options": [],
    }

    try:
        write_log(f"Roya fetching channel details: {movie_url}")
        matched_ch = None
        cid_match = re.search(r"/live-stream/(\d+)", movie_url)
        if cid_match:
            cid = cid_match.group(1)
            for ch in ROYA_CHANNELS:
                if ch["id"] == cid:
                    matched_ch = ch
                    break

        if not matched_ch:
            for ch in ROYA_CHANNELS:
                if ch["key"] in movie_url:
                    matched_ch = ch
                    break

        if not matched_ch and ROYA_CHANNELS:
            matched_ch = ROYA_CHANNELS[0]

        ch_name = matched_ch["name"]
        details["title"] = f"🔴 بث مباشر - {ch_name}"
        details["poster"] = matched_ch["logo"]
        details["backdrop"] = matched_ch.get("backdrop") or matched_ch["logo"]
        details["plot"] = matched_ch["desc"]

        # 1. Resolve dynamic stream URL from ticket API
        dynamic_m3u8 = _resolve_roya_stream(matched_ch["id"])

        # 2. Static CDN stream fallback
        static_m3u8 = matched_ch.get("stream_url")

        if dynamic_m3u8:
            cdn_label = "Kwikmotion CDN" if "kwikmotion" in dynamic_m3u8 else "FastTV CDN"
            details["options"].append({
                "quality": f"[1080p FHD] البث المباشر الماستر ({cdn_label})",
                "watch_url": dynamic_m3u8,
                "download_url": dynamic_m3u8,
                "size": "Live Stream",
            })

        if static_m3u8 and static_m3u8 != dynamic_m3u8:
            details["options"].append({
                "quality": "[FHD Backup] البث المباشر الاحتياطي (Direct Stream)",
                "watch_url": static_m3u8,
                "download_url": static_m3u8,
                "size": "Live Backup",
            })

        if not details["options"] and static_m3u8:
            details["options"].append({
                "quality": "[1080p FHD] البث المباشر (Direct Stream)",
                "watch_url": static_m3u8,
                "download_url": static_m3u8,
                "size": "Live Stream",
            })

        write_log(f"Roya channel details loaded {len(details['options'])} options for {ch_name}")
    except Exception as e:
        write_log(f"Roya get_movie_details error: {e}")

    return details


def get_video_stream_url(watch_page_url):
    try:
        write_log(f"Roya resolving stream URL: {watch_page_url}")
        if isinstance(watch_page_url, dict) and watch_page_url.get("stream_url"):
            return watch_page_url

        if watch_page_url.startswith("http"):
            return {
                "type": "hls",
                "stream_url": watch_page_url,
                "referer": "https://roya.tv/",
                "user_agent": get_current_user_agent(),
            }
    except Exception as e:
        write_log(f"Roya get_video_stream_url error: {e}")
    return watch_page_url


def get_direct_file_url(download_page_url):
    return download_page_url


def get_search_url(query):
    if not query:
        return ""
    return f"search://roya/{urllib.parse.quote(str(query).strip())}"


def search(query):
    items = []
    try:
        write_log(f"Roya searching for: {query}")
        q_raw = query.lower().strip()
        q_norm = _normalize_name(query)
        all_channels = get_items_list(f"{BASE_URL}/channels?cat=all")
        for item in all_channels:
            raw_t = item.get("title", "").lower()
            raw_p = item.get("plot", "").lower()
            norm_t = _normalize_name(raw_t)
            norm_p = _normalize_name(raw_p)
            if (q_raw and (q_raw in raw_t or q_raw in raw_p)) or (q_norm and (q_norm in norm_t or q_norm in norm_p)):
                items.append(item)
    except Exception as e:
        write_log(f"Roya search error: {e}")
    return items
