class VStreamCatalog:
    base = "https://api.purstream.now/api/v1/"

    @staticmethod
    def get_headers():
        return {"Accept": "application/json"}

    def fetch(self, path):
        import requests
        try:
            with requests.get(self.base + path, headers=self.get_headers(), timeout=(4, 8)) as response:
                response.raise_for_status()
                result = response.json()["data"]["items"]
                if isinstance(result, (dict, list)):
                    return result
        except (requests.RequestException, KeyError, ValueError, TypeError):
            pass
        return {}

    @staticmethod
    def get_categories():
        return [
            {"title": "Films", "url": "vstream://movies/1", "logo": "cat_movies_logo.png"},
            {"title": "Séries", "url": "vstream://series/1", "logo": "cat_series_logo.png"},
        ]

    @staticmethod
    def make_rows(entries):
        result = []
        for obj in entries or []:
            if not isinstance(obj, dict) or obj.get("type") not in ("tv", "movie"):
                continue
            if not isinstance(obj.get("id"), int) or not obj.get("title"):
                continue
            kind = "series" if obj["type"] == "tv" else "movie"
            result.append(dict(
                provider="vstream",
                type=kind,
                title=str(obj["title"]),
                url="vstream://item/%s" % obj["id"],
                year=str(obj.get("release_date") or "")[:4],
                poster=obj.get("large_poster_path") or "",
                backdrop=obj.get("small_poster_path") or "",
            ))
        return result

    def get_items_list(self, address):
        import re
        match = re.fullmatch(r"vstream://(movies|series)/([1-9][0-9]{0,5})", address)
        if not match:
            return []
        category, number = match.groups()
        kind = "movie" if category == "movies" else "tv"
        page = int(number)
        group = self.fetch("catalog/movies?types=%s&sortBy=recently-added&page=%d" % (kind, page))
        rows = self.make_rows(group.get("data"))
        if rows:
            for delta, direction, title in ((-1, "prev", "Page précédente"), (1, "next", "Page suivante")):
                if 1 <= page + delta <= int(group.get("last_page") or page):
                    rows.append(dict(
                        type="pagination",
                        direction=direction,
                        title=title,
                        url="vstream://%s/%d" % (category, page + delta),
                    ))
        return rows

    @staticmethod
    def get_search_url(query):
        from urllib.parse import quote
        return "search://vstream/" + quote(query.strip(), safe="")

    def search(self, query):
        from urllib.parse import quote
        matches = {}
        if query.strip() not in ("", ".", ".."):
            for kind in ("movie", "tv"):
                group = self.fetch("search-bar/search/%s?types=%s" % (quote(query.strip(), safe=""), kind))
                for row in self.make_rows((group.get("movies") or {}).get("items")):
                    matches[row["url"]] = row
        return list(matches.values())

    @staticmethod
    def parse(address):
        import re
        key = re.fullmatch(r"vstream://item/([1-9][0-9]{0,8})(?:/([0-9]{1,4})(?:/([0-9]{1,6}))?)?", address or "")
        return tuple(int(k or 0) for k in key.groups()) if key else (0, 0, 0)

    def get_series_episodes(self, address):
        item, season, episode = self.parse(address)
        if not item or episode:
            return []
        if not season:
            sheet = self.fetch("media/%d/sheet" % item)
            count = sheet.get("seasons")
            if isinstance(count, int) and 1 < count < 1000:
                return [
                    dict(
                        type="series",
                        provider="vstream",
                        title="%s · Saison %d" % (sheet.get("title", ""), i),
                        url="%s/%d" % (address, i),
                        poster=(sheet.get("posters") or {}).get("large") or "",
                    )
                    for i in range(1, count + 1)
                ]
            season = 1
        return [
            dict(
                provider="vstream",
                type="episode",
                title="S%02d E%02d · %s" % (season, ep["episode"], ep.get("name") or ""),
                url="vstream://item/%d/%d/%d" % (item, season, ep["episode"]),
                poster=ep.get("poster") or "",
                plot=ep.get("overview") or "",
            )
            for ep in self.fetch("media/%d/season/%d" % (item, season)).get("episodes", []) or []
            if isinstance(ep, dict) and isinstance(ep.get("episode"), int) and ep["episode"] > 0
        ]

    # Resolved stream address -> [(language, label, address of the .vtt)]
    tracks = {}

    @staticmethod
    def has_audio(segment):
        """True when the first TS packets announce both a video and a sound track."""
        pmt = None
        for i in range(0, len(segment) - 187, 188):
            p = segment[i:i + 188]
            if p[0] != 0x47:
                return False
            if not p[1] & 0x40:
                continue
            o = 4 + (1 + p[4] if p[3] & 0x20 else 0)
            pid = (p[1] & 31) << 8 | p[2]
            if pid not in (0, pmt) or o >= 170:
                continue
            t = p[o + 1 + p[o]:]
            if pid == 0:
                pmt = (t[10] & 31) << 8 | t[11]
                continue
            end = min(((t[1] & 15) << 8 | t[2]) - 1, len(t) - 5)
            k = 12 + ((t[10] & 15) << 8 | t[11])
            kinds = set()
            while k < end:
                kinds.add(t[k])
                k += 5 + ((t[k + 3] & 15) << 8 | t[k + 4])
            return bool(kinds & {0x1b, 0x24}) and bool(kinds & {0x03, 0x04, 0x0f, 0x11, 0x81})
        return False

    @classmethod
    def _resolve_redirects(cls, address, user_agent):
        """Follow proxy redirects (e.g. falzey.lol video_proxy.php) while avoiding Telegram/login traps."""
        import requests
        from urllib.parse import urljoin, urlsplit

        trap_hosts = ("t.me", "telegram.me", "telegram.org")

        def _is_trap(url_str):
            try:
                sp = urlsplit(url_str)
                host = (sp.hostname or "").lower()
                if any(host == t or host.endswith("." + t) for t in trap_hosts):
                    return True
                if sp.path.lower().endswith("login.php"):
                    return True
            except Exception:
                return False
            return False

        cur = address
        try:
            for _ in range(5):
                parts = urlsplit(cur)
                headers = {"User-Agent": user_agent, "Range": "bytes=0-1"}
                with requests.get(cur, headers=headers, timeout=(4, 8), stream=True, allow_redirects=False) as r:
                    if r.status_code not in (301, 302, 303, 307, 308):
                        return cur if cls.check_url(cur) else address
                    raw_loc = r.headers.get("Location")
                    if not raw_loc:
                        return cur if cls.check_url(cur) else address
                    loc = urljoin(cur, raw_loc)

                if _is_trap(loc) or (not cls.check_url(loc) and (
                    "video_proxy" in parts.path.lower()
                    or "login" in parts.path.lower()
                    or parts.path.lower().endswith(".php")
                )):
                    origin = f"{parts.scheme}://{parts.netloc}"
                    retry_headers = {
                        "User-Agent": user_agent,
                        "Referer": origin + "/",
                        "Origin": origin,
                        "Range": "bytes=0-1",
                    }
                    with requests.get(cur, headers=retry_headers, timeout=(4, 8), stream=True, allow_redirects=False) as r2:
                        if r2.status_code in (301, 302, 303, 307, 308) and r2.headers.get("Location"):
                            loc = urljoin(cur, r2.headers["Location"])

                if _is_trap(loc):
                    return cur if cls.check_url(cur) else address

                cur = loc
        except (requests.RequestException, ValueError, TypeError):
            return address

        return cur if cls.check_url(cur) else address

    @classmethod
    def get_video_stream_url(cls, address):
        """The player loses the picture when the main list names plain .vtt files, so it gets the video list itself."""
        import re
        import requests
        from urllib.parse import urljoin
        address = cls.check_url(address)
        if not address:
            return address
        from ..config import get_current_user_agent
        agent_str = get_current_user_agent() or "Mozilla/5.0"
        address = cls._resolve_redirects(address, agent_str)
        if not address or not address.split("?")[0].lower().endswith(".m3u8"):
            return address
        subs, best = [], address
        try:
            agent = {"User-Agent": agent_str}
            with requests.get(address, headers=agent, timeout=(4, 8)) as r:
                r.raise_for_status()
                r.encoding = "utf-8"
                lines = [x.strip() for x in r.text.splitlines() if x.strip()]
            variants = []
            for n, line in enumerate(lines):
                if line.startswith("#EXT-X-MEDIA:") and "TYPE=SUBTITLES" in line:
                    f = dict(re.findall(r'([A-Z-]+)="([^"]*)"', line))
                    if f.get("URI", "").split("?")[0].lower().endswith(".vtt"):
                        subs.append((f.get("LANGUAGE", "").lower()[:2], f.get("NAME") or "?", urljoin(address, f["URI"])))
                elif line.startswith("#EXT-X-STREAM-INF:") and n + 1 < len(lines):
                    rate = re.search(r"[:,]BANDWIDTH=(\d+)", line)
                    variants.append((int(rate.group(1)) if rate else 0, urljoin(address, lines[n + 1])))
            if subs and variants:
                video = max(variants)[1]
                with requests.get(video, headers=agent, timeout=(4, 8)) as r:
                    r.raise_for_status()
                    first = next(x.strip() for x in r.text.splitlines() if x.strip() and not x.startswith("#"))
                with requests.get(urljoin(video, first), headers=agent, timeout=(4, 8), stream=True) as r:
                    r.raise_for_status()
                    if cls.has_audio(next(r.iter_content(18800), b"")):
                        best = video
        except (requests.RequestException, StopIteration, ValueError, IndexError, KeyError):
            pass
        if len(cls.tracks) > 50:
            cls.tracks.clear()
        cls.tracks[best] = subs
        return best

    get_direct_file_url = get_video_stream_url

    @staticmethod
    def save_subtitle(address, path):
        """Turns a .vtt into the .srt form that the plugin shows."""
        import re
        import requests
        from ..config import get_current_user_agent
        with requests.get(address, headers={"User-Agent": get_current_user_agent() or "Mozilla/5.0"}, timeout=(4, 12)) as r:
            r.raise_for_status()
            text = r.content.decode("utf-8-sig", "replace").replace("\r\n", "\n")
        cues = []
        for block in re.split(r"\n\s*\n", text):
            rows = block.strip().split("\n")
            at = next((i for i, x in enumerate(rows) if "-->" in x), None)
            if at is None or at + 1 >= len(rows):
                continue
            ends = re.findall(r"(?:(\d+):)?(\d\d):(\d\d)\.(\d{3})", rows[at])
            if len(ends) >= 2:
                span = " --> ".join("%02d:%s:%s,%s" % (int(h or 0), m, s, ms) for h, m, s, ms in ends[:2])
                cues.append("%d\n%s\n%s\n" % (len(cues) + 1, span, "\n".join(rows[at + 1:])))
        if cues:
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(cues))
        return len(cues)

    @staticmethod
    def check_url(address):
        from urllib.parse import urlsplit
        try:
            url = urlsplit(address)
            if (url.scheme == "https" and url.hostname and not url.username and not url.password
                    and url.path.lower().endswith((".m3u8", ".mp4", ".webm"))
                    and not any(ch in address for ch in ("|", "\r", "\n"))):
                return address
        except (ValueError, TypeError):
            pass
        return None

    def get_movie_details(self, address):
        item, season, episode = self.parse(address)
        result = {"options": []}
        if not item or bool(season) != bool(episode):
            return result
        sheet = self.fetch("media/%d/sheet" % item)
        images = sheet.get("posters") or {}
        title = sheet.get("title") or ""
        if episode:
            title += " · S%02d E%02d" % (season, episode)
        result.update(
            title=title,
            plot=sheet.get("overview") or "",
            poster=images.get("large") or "",
            backdrop=images.get("small") or "",
            year=str(sheet.get("releaseDate") or "")[:4],
        )
        path = "stream/%d" % item
        if episode:
            path += "/episode?season=%d&episode=%d" % (season, episode)
        for link in self.fetch(path).get("sources", []) or []:
            if not isinstance(link, dict):
                continue
            url = self.check_url(link.get("stream_url") or "")
            if url:
                result["options"].append(dict(
                    watch_url=url,
                    server=link.get("source_name") or "vStream",
                    quality=str(link.get("format") or "").upper(),
                ))
        if not result["options"]:
            result["plot"] = "Aucun lien direct disponible pour ce titre. " + result["plot"]
        return result
