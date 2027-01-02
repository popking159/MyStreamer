import re
from .providers.vstream import VStreamCatalog
from .providers import akwam, qfilm, egybests, esheeq, aflam, moviegate, fivetv, cimalina, movizland, egydead, tukcima, myseed, txcima, lodynet, zaflam, mywecima, mycima, okanime, aflamfree, ahwaktv, animezid, getkoora, kooraweb, koorahd, shaahid4u, krmzy, shahiidanime, shooflive, cimawbs, brstej, astvd, syrialive, tvsiir, cimalight, fushaar, rotana, oldakwam, roya, egynow, larooza, hwnaturkya, topcinema, aloytv, cimacub, moviztime, kirmalk
#  from .providers.base import ItemList

_PROVIDERS = {
    "vstream": {
        "title": "vStream",
        "logo": "vstream_as3190.png",
        "scraper": VStreamCatalog(),
    },
    "akwam": {
        "title": "Akwam (أكوام)",
        "logo": "akwam_provider.png",
        "scraper": akwam,
    },
    "qfilm": {
        "title": "QFilm (كيو فيلم)",
        "logo": "qfilm_provider.png",
        "scraper": qfilm,
    },
    "egybests": {
        "title": "EgyBest (ايجي بست)",
        "logo": "egybest_provider.png",
        "scraper": egybests,
    },
    "esheeq": {
        "title": "Esheeq (قصة عشق)",
        "logo": "esheeq_provider.png",
        "scraper": esheeq,
    },
    "aflam": {
        "title": "Aflam Top (افلام توب)",
        "logo": "aflam_provider.png",
        "scraper": aflam,
    },
    "moviegate": {
        "title": "MovieGate (بوابة الأفلام)",
        "logo": "moviegate_provider.png",
        "scraper": moviegate,
    },
    "fivetv": {
        "title": "5TV (فايف تي في)",
        "logo": "fivetv_provider.png",
        "scraper": fivetv,
    },
    "cimalina": {
        "title": "CimaLina (سيما لينا)",
        "logo": "cimalina_provider.png",
        "scraper": cimalina,
    },
    "movizland": {
        "title": "MovizLand (موفيز لاند)",
        "logo": "movizland_provider.png",
        "scraper": movizland,
    },
    "egydead": {
        "title": "EgyDead (ايجي  ديد)",
        "logo": "egydead_provider.png",
        "scraper": egydead,
    },
    "tukcima": {
        "title": "TukCima (توك توك سينما)",
        "logo": "tukcima_provider.png",
        "scraper": tukcima,
    },
    "myseed": {
        "title": "MySeed (ماي سيد)",
        "logo": "myseed_provider.png",
        "scraper": myseed,
    },
    "txcima": {
        "title": "TxCima (تاكسي السيما)",
        "logo": "txcima_provider.png",
        "scraper": txcima,
    },
    "lodynet": {
        "title": "LodyNet (لودي نت)",
        "logo": "lodynet_provider.png",
        "scraper": lodynet,
    },
    "zaflam": {
        "title": "Zaflam (زي أفلام)",
        "logo": "zaflam_provider.png",
        "scraper": zaflam,
    },
    "mywecima": {
        "title": "MyWeCima (ماي وي سيما)",
        "logo": "mywecima_provider.png",
        "scraper": mywecima,
    },
    "mycima": {
        "title": "MyCima (ماي سيما)",
        "logo": "mycima_provider.png",
        "scraper": mycima,
    },
    "okanime": {
        "title": "OkAnime (أوك أنمي)",
        "logo": "okanime_provider.png",
        "scraper": okanime,
    },
    "aflamfree": {
        "title": "AflamFree (أفلام فري)",
        "logo": "aflamfree_provider.png",
        "scraper": aflamfree,
    },
    "ahwaktv": {
        "title": "AhwakTV (أهواك تي في)",
        "logo": "ahwaktv_provider.png",
        "scraper": ahwaktv,
    },
    "animezid": {
        "title": "AnimeZid (أنمي زد)",
        "logo": "animezid_provider.png",
        "scraper": animezid,
    },
    "getkoora": {
        "title": "GetKoora (جيت كورة - بث مباشر)",
        "logo": "getkoora_provider.png",
        "scraper": getkoora,
    },
    "kooraweb": {
        "title": "KooraWeb (كورة اون لاين - بث مباشر)",
        "logo": "kooraweb_provider.png",
        "scraper": kooraweb,
    },
    "koorahd": {
        "title": "KooraHD (كورة لايف - بث مباشر)",
        "logo": "koorahd_provider.png",
        "scraper": koorahd,
    },
    "shaahid4u": {
        "title": "Shaahid4U (شاهد فور يو)",
        "logo": "shaahid4u_provider.png",
        "scraper": shaahid4u,
    },
    "krmzy": {
        "title": "Krmzy (موقع قرمزي)",
        "logo": "krmzy_provider.png",
        "scraper": krmzy,
    },
    "shahiidanime": {
        "title": "ShahiidAnime (شاهد انمي)",
        "logo": "shahiid_anime_provider.png",
        "scraper": shahiidanime,
    },
    "shooflive": {
        "title": "ShoofLive (شوف لايف)",
        "logo": "shooflive_provider.png",
        "scraper": shooflive,
    },
    "cimawbs": {
        "title": "CimaWbs (سيما وبس)",
        "logo": "cimawbs_provider.png",
        "scraper": cimawbs,
    },
    "brstej": {
        "title": "Brstej (موقع برستيج)",
        "logo": "brstej_provider.png",
        "scraper": brstej,
    },
    "astvd": {
        "title": "AsiaDrama (اسيا دراما)",
        "logo": "astvd_provider.png",
        "scraper": astvd,
    },
    "syrialive": {
        "title": "SyriaLive (سوريا لايف - بث مباشر)",
        "logo": "syrialive_provider.png",
        "scraper": syrialive,
    },
    "tvsiir": {
        "title": "Sir TV (سير تيفي - بث مباشر)",
        "logo": "tvsiir_provider.png",
        "scraper": tvsiir,
    },
    "cimalight": {
        "title": "CimaLight (سيما لايت)",
        "logo": "cimalight_provider.png",
        "scraper": cimalight,
    },
    "fushaar": {
        "title": "Fushaar (فشار)",
        "logo": "fushaar_provider.png",
        "scraper": fushaar,
    },
    "rotana": {
        "title": "Rotana Live (قنوات روتانا بث مباشر)",
        "logo": "rotana_provider.png",
        "scraper": rotana,
    },
    "oldakwam": {
        "title": "Akwam Old (أكوام القديم)",
        "logo": "oldakwam_provider.png",
        "scraper": oldakwam,
    },
    "roya": {
        "title": "Roya TV (قنوات رؤيا بث مباشر)",
        "logo": "roya_provider.png",
        "scraper": roya,
    },
    "egynow": {
        "title": "EgyNow (إيجي ناو - بث مباشر)",
        "logo": "egynow_provider.png",
        "scraper": egynow,
    },
    "larooza": {
        "title": "Larooza (فيديو لاروزا)",
        "logo": "larooza_provider.png",
        "scraper": larooza,
    },
    "hwnaturkya": {
        "title": "HwnaTurkya (هنا تركيا)",
        "logo": "hwnaturkya_provider.png",
        "scraper": hwnaturkya,
    },
    "topcinema": {
        "title": "TopCinema (توب سينما)",
        "logo": "topcinema_provider.png",
        "scraper": topcinema,
    },
    "aloytv": {
        "title": "AlooyTV (الوي تي في)",
        "logo": "aloytv_provider.png",
        "scraper": aloytv,
    },
    "cimacub": {
        "title": "CimaClub (سيما كلوب)",
        "logo": "cimacub_provider.png",
        "scraper": cimacub,
    },
    "moviztime": {
        "title": "MovizTime (وقت الأفلام)",
        "logo": "moviztime_provider.png",
        "scraper": moviztime,
    },
    "kirmalk": {
        "title": "Kirmalk (كرمالك)",
        "logo": "kirmalk_provider.png",
        "scraper": kirmalk,
    },
}
_active_provider_id = "akwam"


def get_providers():
    return [
        {"id": provider_id,
            "title": provider["title"], "logo": provider["logo"]}
        for provider_id, provider in _PROVIDERS.items()
    ]


def set_provider(provider_id):
    global _active_provider_id
    if provider_id not in _PROVIDERS:
        raise ValueError(f"Unknown MyStreamer provider: {provider_id}")
    _active_provider_id = provider_id


def get_provider_id():
    return _active_provider_id


def _provider(provider_id=None):
    return _PROVIDERS[provider_id or _active_provider_id]["scraper"]


def get_headers(provider_id=None):
    return _provider(provider_id).get_headers()


def get_categories(provider_id=None):
    return _provider(provider_id).get_categories()


def get_akwam_categories():
    return _PROVIDERS["akwam"]["scraper"].get_categories()


def clean_title(title):
    if not title:
        return ""
    t = str(title).strip()
    # Normalize unicode spaces & non-breaking spaces
    t = re.sub(r"[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]", " ", t)

    # 1. Strip leading common prefixes
    prefix_pat = r"^(?:(?:نسخ[ةه]\s+[^|]+\|\s*)|(?:مشاهدة\s+(?:و\s*تحميل\s+)?)?|(?:تحميل\s+)?)?(?:فيلم|فلم|مسلسل|انمي|أنمي|برنامج|كرتون|سلسلة|عرض)\s+"
    changed = True
    while changed:
        before = t
        t = re.sub(prefix_pat, "", t, flags=re.I).strip()
        t = re.sub(r"^(?:مشاهدة\s+(?:و\s*تحميل\s+)?|تحميل\s+)", "", t, flags=re.I).strip()
        t = re.sub(r"^نسخ[ةه]\s+[^|]+\|\s*", "", t, flags=re.I).strip()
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


PROVIDER_SEARCH_PATTERNS = {
    "akwam": "https://akwam.ss/search?q={q}",
    "oldakwam": "https://old.akwam.ss/search/{q}",
    "moviegate": "https://moviegate.one/?s={q}",
    "egybests": "https://egybests.live/?s={q}",
    "esheeq": "https://esheeq.study/?s={q}",
    "aflam": "https://aflam.top/?s={q}",
    "fivetv": "https://5tv.asia/search/?q={q}",
    "cimalina": "https://tv.cemalen.shop/?s={q}",
    "movizland": "https://www.moviz.land/?s={q}",
    "egydead": "https://egydead.wiki/?s={q}",
    "tukcima": "https://tukcima.com/?s={q}",
    "myseed": "https://m.myseed.tv/find/?word={q}",
    "txcima": "https://1xb.txcima.com/?s={q}",
    "lodynet": "https://lodynet.watch/?s={q}",
    "zaflam": "https://zaflam.com/search/api?q={q}",
    "mywecima": "https://mywecima.work/search.php?keywords={q}",
    "mycima": "https://cima.my-cima.net/search.php?keywords={q}",
    "okanime": "https://ww3.okanime.xyz/api/search?q={q}",
    "aflamfree": "https://aflamfree.one/?s={q}",
    "ahwaktv": "https://yam.ahwaktv.net/search.php?keywords={q}",
    "animezid": "https://animezid.org/search.php?keywords={q}",
    "shaahid4u": "https://shahed4u.here/search?s={q}",
    "krmzy": "https://krmzy.org/?s={q}",
    "shahiidanime": "https://shahiid-anime.net/?s={q}",
    "shooflive": "https://q2.shooflive.sbs/?s={q}",
    "cimawbs": "https://cimawbs.best/search.php?keywords={q}",
    "brstej": "https://brsteej.lol/search.php?keywords={q}",
    "astvd": "https://astvd.com/?s={q}",
    "cimalight": "https://e.cimalight.co/search.php?keywords={q}",
    "fushaar": "https://fussshaar.rest/search.php?keywords={q}",
    "qfilm": "https://a.qfilm.tv/search.php?keywords={q}",
    "rotana": "search://rotana/{q}",
    "tvsiir": "search://tvsiir/{q}",
    "getkoora": "search://getkoora/{q}",
    "kooraweb": "search://kooraweb/{q}",
    "koorahd": "search://koorahd/{q}",
    "syrialive": "search://syrialive/{q}",
    "roya": "search://roya/{q}",
    "topcinema": "https://topcinemaa.vip/?s={q}",
    "aloytv": "https://aloytv.cam/?s={q}",
    "cimacub": "https://w.cimacub.com/?s={q}",
    "larooza": "https://laroza-tv.click/search.php?keywords={q}",
    "moviztime": "https://moviztime.world/?s={q}",
    "kirmalk": "https://kirmalk.com/search.php?keywords={q}",
    "vstream": "search://vstream/{q}",
}


def get_search_url(query, provider_id=None):
    if not query:
        return ""
    q_str = str(query).strip()
    scraper_mod = _provider(provider_id)
    if hasattr(scraper_mod, "get_search_url"):
        try:
            s_url = scraper_mod.get_search_url(q_str)
            if s_url:
                return s_url
        except Exception:
            pass
    p_id = provider_id or _active_provider_id
    pattern = PROVIDER_SEARCH_PATTERNS.get(p_id)
    if pattern:
        import urllib.parse
        enc = urllib.parse.quote_plus(q_str) if "q=" in pattern else urllib.parse.quote(q_str)
        return pattern.format(q=enc)
    return ""


def get_items_list(page_url, provider_id=None):
    curr_pid = provider_id or _active_provider_id
    if page_url.startswith("search://"):
        import urllib.parse
        parts = page_url[9:].split("/", 1)
        p_id = parts[0] if len(parts) > 1 else _active_provider_id
        q = urllib.parse.unquote(parts[1] if len(parts) > 1 else parts[0])
        return search(q, provider_id=p_id)

    items = _provider(provider_id).get_items_list(page_url)
    for it in items:
        if isinstance(it, dict) and it.get("title") and it.get("type") != "pagination":
            it["title"] = clean_title(it["title"])
            if "provider" not in it:
                it["provider"] = curr_pid
    return items


def get_series_episodes(series_url, provider_id=None):
    curr_pid = provider_id or _active_provider_id
    episodes = _provider(provider_id).get_series_episodes(series_url)
    if isinstance(episodes, list):
        for ep in episodes:
            if isinstance(ep, dict) and "provider" not in ep:
                ep["provider"] = curr_pid
    return episodes


def get_movie_details(movie_url, provider_id=None):
    details = _provider(provider_id).get_movie_details(movie_url)
    if isinstance(details, dict) and details.get("title"):
        details["title"] = clean_title(details["title"])
    return details


def get_video_stream_url(watch_page_url, provider_id=None):
    return _provider(provider_id).get_video_stream_url(watch_page_url)


def get_direct_file_url(download_page_url, provider_id=None):
    return _provider(provider_id).get_direct_file_url(download_page_url)


def search(query, provider_id=None):
    curr_pid = provider_id or _active_provider_id
    scraper_mod = _provider(provider_id)
    if hasattr(scraper_mod, "search"):
        try:
            results = scraper_mod.search(query)
            if results:
                for it in results:
                    if isinstance(it, dict) and it.get("title"):
                        it["title"] = clean_title(it["title"])
                        if "provider" not in it:
                            it["provider"] = curr_pid
                return results
        except Exception:
            pass
    s_url = get_search_url(query, provider_id=provider_id)
    if s_url and not s_url.startswith("search://"):
        return get_items_list(s_url, provider_id=provider_id)
    return []
