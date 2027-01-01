import base64
from binascii import hexlify
from hashlib import md5, sha256
import html
import json
import os
from random import uniform
import random
import re
import string
import struct
import time
import urllib.parse

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

from ..config import get_current_user_agent, write_log

# 1. Try standard Python crypto libraries
try:
    from Crypto.Cipher import AES
    from Crypto.Util import Counter
    from Crypto.PublicKey import ECC
    from Crypto.Signature import DSS
    from Crypto.Hash import SHA256 as C_SHA256
except ImportError:
    AES = None
    Counter = None
    ECC = None
    DSS = None
    C_SHA256 = None

try:
    from ecdsa import NIST256p as ECDSA_NIST256p, SigningKey as ECDSA_SigningKey  # type: ignore
except ImportError:
    ECDSA_NIST256p = None
    ECDSA_SigningKey = None

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # type: ignore
except ImportError:
    AESGCM = None

# 2. Try IPTVPlayer's bundled crypto libraries (present on almost all Enigma2 boxes)
if ECDSA_SigningKey is None:
    try:
        from Plugins.Extensions.IPTVPlayer.libs.ecdsa import (  # type: ignore
            NIST256p as ECDSA_NIST256p,
            SigningKey as ECDSA_SigningKey,
        )
    except Exception:
        pass

try:
    from Plugins.Extensions.IPTVPlayer.libs.aesgcm import python_aesgcm  # type: ignore
except Exception:
    python_aesgcm = None

try:
    from Plugins.Extensions.IPTVPlayer.libs import pyaes as iptv_pyaes  # type: ignore
except Exception:
    iptv_pyaes = None

try:
    from Plugins.Extensions.IPTVPlayer.libs.urlparser import urlparser as iptv_urlparser  # type: ignore
    from Plugins.Extensions.IPTVPlayer.tools.iptvtypes import strwithmeta as iptv_strwithmeta  # type: ignore
except Exception:
    try:
        from Plugins.Extensions.urlparser import urlparser as iptv_urlparser
        from Plugins.Extensions.IPTVPlayer.tools.iptvtypes import strwithmeta as iptv_strwithmeta  # type: ignore
    except Exception:
        try:
            from Plugins.Extensions.urlparser import urlparser as iptv_urlparser
            iptv_strwithmeta = None
        except Exception:
            iptv_urlparser = None
            iptv_strwithmeta = None

if iptv_strwithmeta is None:
    class iptv_strwithmeta(str):
        def __new__(cls, val, meta=None):
            obj = super().__new__(cls, val)
            obj.meta = meta or {}
            return obj


# ==============================================================================
# PURE-PYTHON FALLBACKS FOR P-256 ECDSA & AES-GCM (Zero External Dependencies)
# ==============================================================================

class _PureP256:
    """Minimal pure-Python NIST P-256 ECDSA key generator and signer for Byse challenge."""
    P = 0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF
    N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
    A = P - 3
    Gx = 0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296
    Gy = 0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5

    @classmethod
    def _inv(cls, a, m):
        return pow(a, m - 2, m)

    @classmethod
    def _add(cls, p1, p2):
        if p1 is None:
            return p2
        if p2 is None:
            return p1
        x1, y1 = p1
        x2, y2 = p2
        if x1 == x2:
            if (y1 + y2) % cls.P == 0:
                return None
            lam = ((3 * x1 * x1 + cls.A) * cls._inv(2 * y1, cls.P)) % cls.P
        else:
            lam = ((y2 - y1) * cls._inv((x2 - x1) % cls.P, cls.P)) % cls.P
        x3 = (lam * lam - x1 - x2) % cls.P
        y3 = (lam * (x1 - x3) - y1) % cls.P
        return x3, y3

    @classmethod
    def _mul(cls, k, p):
        res = None
        cur = p
        while k > 0:
            if k & 1:
                res = cls._add(res, cur)
            cur = cls._add(cur, cur)
            k >>= 1
        return res

    @classmethod
    def generate_and_sign(cls, message_bytes):
        d = int.from_bytes(os.urandom(32), "big") % (cls.N - 1) + 1
        Qx, Qy = cls._mul(d, (cls.Gx, cls.Gy))
        z = int.from_bytes(sha256(message_bytes).digest(), "big")
        while True:
            k = int.from_bytes(os.urandom(32), "big") % (cls.N - 1) + 1
            pt = cls._mul(k, (cls.Gx, cls.Gy))
            if not pt:
                continue
            r = pt[0] % cls.N
            if r == 0:
                continue
            s = (cls._inv(k, cls.N) * (z + r * d)) % cls.N
            if s != 0:
                break
        x_bytes = Qx.to_bytes(32, "big")
        y_bytes = Qy.to_bytes(32, "big")
        sig_bytes = r.to_bytes(32, "big") + s.to_bytes(32, "big")
        return x_bytes, y_bytes, sig_bytes


class _PureAESGCM:
    """Minimal pure-Python AES-CTR / GCM payload decryptor fallback."""
    SBOX = (
        0x63, 0x7c, 0x77, 0x7b, 0xf2, 0x6b, 0x6f, 0xc5, 0x30, 0x01, 0x67, 0x2b, 0xfe, 0xd7, 0xab, 0x76,
        0xca, 0x82, 0xc9, 0x7d, 0xfa, 0x59, 0x47, 0xf0, 0xad, 0xd4, 0xa2, 0xaf, 0x9c, 0xa4, 0x72, 0xc0,
        0xb7, 0xfd, 0x93, 0x26, 0x36, 0x3f, 0xf7, 0xcc, 0x34, 0xa5, 0xe5, 0xf1, 0x71, 0xd8, 0x31, 0x15,
        0x04, 0xc7, 0x23, 0xc3, 0x18, 0x96, 0x05, 0x9a, 0x07, 0x12, 0x80, 0xe2, 0xeb, 0x27, 0xb2, 0x75,
        0x09, 0x83, 0x2c, 0x1a, 0x1b, 0x6e, 0x5a, 0xa0, 0x52, 0x3b, 0xd6, 0xb3, 0x29, 0xe3, 0x2f, 0x84,
        0x53, 0xd1, 0x00, 0xed, 0x20, 0xfc, 0xb1, 0x5b, 0x6a, 0xcb, 0xbe, 0x39, 0x4a, 0x4c, 0x58, 0xcf,
        0xd0, 0xef, 0xaa, 0xfb, 0x43, 0x4d, 0x33, 0x85, 0x45, 0xf9, 0x02, 0x7f, 0x50, 0x3c, 0x9f, 0xa8,
        0x51, 0xa3, 0x40, 0x8f, 0x92, 0x9d, 0x38, 0xf5, 0xbc, 0xb6, 0xda, 0x21, 0x10, 0xff, 0xf3, 0xd2,
        0xcd, 0x0c, 0x13, 0xec, 0x5f, 0x97, 0x44, 0x17, 0xc4, 0xa7, 0x7e, 0x3d, 0x64, 0x5d, 0x19, 0x73,
        0x60, 0x81, 0x4f, 0xdc, 0x22, 0x2a, 0x90, 0x88, 0x46, 0xee, 0xb8, 0x14, 0xde, 0x5e, 0x0b, 0xdb,
        0xe0, 0x32, 0x3a, 0x0a, 0x49, 0x06, 0x24, 0x5c, 0xc2, 0xd3, 0xac, 0x62, 0x91, 0x95, 0xe4, 0x79,
        0xe7, 0xc8, 0x37, 0x6d, 0x8d, 0xd5, 0x4e, 0xa9, 0x6c, 0x56, 0xf4, 0xea, 0x65, 0x7a, 0xae, 0x08,
        0xba, 0x78, 0x25, 0x2e, 0x1c, 0xa6, 0xb4, 0xc6, 0xe8, 0xdd, 0x74, 0x1f, 0x4b, 0xbd, 0x8b, 0x8a,
        0x70, 0x3e, 0xb5, 0x66, 0x48, 0x03, 0xf6, 0x0e, 0x61, 0x35, 0x57, 0xb9, 0x86, 0xc1, 0x1d, 0x9e,
        0xe1, 0xf8, 0x98, 0x11, 0x69, 0xd9, 0x8e, 0x94, 0x9b, 0x1e, 0x87, 0xe9, 0xce, 0x55, 0x28, 0xdf,
        0x8c, 0xa1, 0x89, 0x0d, 0xbf, 0xe6, 0x42, 0x68, 0x41, 0x99, 0x2d, 0x0f, 0xb0, 0x54, 0xbb, 0x16,
    )
    RCON = (0x00, 0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36)

    @classmethod
    def _expand_key(cls, key):
        nk = len(key) // 4
        nr = nk + 6
        w = [list(key[4 * i:4 * i + 4]) for i in range(nk)]
        for i in range(nk, 4 * (nr + 1)):
            temp = list(w[i - 1])
            if i % nk == 0:
                temp = [cls.SBOX[temp[1]] ^ cls.RCON[i // nk],
                        cls.SBOX[temp[2]], cls.SBOX[temp[3]], cls.SBOX[temp[0]]]
            elif nk > 6 and i % nk == 4:
                temp = [cls.SBOX[b] for b in temp]
            w.append([w[i - nk][j] ^ temp[j] for j in range(4)])
        return [[w[4 * r + c][row] for row in range(4) for c in range(4)] for r in range(nr + 1)]

    @classmethod
    def _enc_block(cls, block, rkeys):
        s = [block[4 * c + r] for r in range(4) for c in range(4)]
        for j in range(16):
            s[j] ^= rkeys[0][j]
        nr = len(rkeys) - 1
        for r in range(1, nr + 1):
            s = [cls.SBOX[b] for b in s]
            s[4:8] = s[5:8] + s[4:5]
            s[8:12] = s[10:12] + s[8:10]
            s[12:16] = s[15:16] + s[12:15]
            if r < nr:
                ns = [0] * 16
                for c in range(4):
                    a0, a1, a2, a3 = s[c], s[4 + c], s[8 + c], s[12 + c]
                    x0 = ((a0 << 1) ^ (0x1B if a0 & 0x80 else 0)) & 0xFF
                    x1 = ((a1 << 1) ^ (0x1B if a1 & 0x80 else 0)) & 0xFF
                    x2 = ((a2 << 1) ^ (0x1B if a2 & 0x80 else 0)) & 0xFF
                    x3 = ((a3 << 1) ^ (0x1B if a3 & 0x80 else 0)) & 0xFF
                    ns[c] = x0 ^ x1 ^ a1 ^ a2 ^ a3
                    ns[4 + c] = a0 ^ x1 ^ x2 ^ a2 ^ a3
                    ns[8 + c] = a0 ^ a1 ^ x2 ^ x3 ^ a3
                    ns[12 + c] = x0 ^ a0 ^ a1 ^ a2 ^ x3
                s = ns
            for j in range(16):
                s[j] ^= rkeys[r][j]
        return bytes(s[4 * r + c] for c in range(4) for r in range(4))

    @classmethod
    def decrypt(cls, key, iv, payload_with_tag):
        ct = payload_with_tag[:-16]
        rkeys = cls._expand_key(key)
        out = bytearray()
        ctr = int.from_bytes(iv[-4:], "big")
        prefix = iv[:8] if len(iv) == 12 else iv[:-4]
        for i in range(0, len(ct), 16):
            ctr = (ctr + 1) & 0xFFFFFFFF
            cb = prefix + struct.pack(">I", ctr)
            ks = cls._enc_block(cb, rkeys)
            chunk = ct[i:i + 16]
            out.extend(b ^ k for b, k in zip(chunk, ks))
        return bytes(out)


# ==============================================================================
# ROTATING DOMAIN SETS (from E2iPlayer / ResolveURL)
# ==============================================================================

BYSE_DOMAINS = (
    "byse", "bysesukior", "bysebuho", "bysedikamoum", "bysefujedu", "bysejikuar",
    "bysekoze", "byselapuix", "byseqekaho", "byseraguci", "bysesayeveum",
    "bysetayico", "bysevepoin", "bysewihe", "bysezejataos", "bysezoxexe",
    "streamlyplayer", "streamlyplayero", "boosteradx", "filemoon",
    "1azayf9w.xyz", "222i8x.lol", "81u6xl9d.xyz", "8mhlloqo.fun", "96ar.com",
    "bf0skv.org", "c1z39.com", "cinegrab.com", "embedplaybyse.top", "f16px.com",
    "f51rm.com", "furher.in", "hdsplay2.xyz", "kerapoxy.cc", "klcams.com",
    "l1afav.net", "mfw09.org", "moflix-stream.link", "moonmov.pro",
    "sb1254w9megshle.org", "smdfs40r.skin", "xcoic.com", "z1ekv717.fun",
)

STREAMWISH_DOMAINS = frozenset((
    "streamwish.com", "streamwish.to", "ajmidyad.sbs", "khadhnayad.sbs", "yadmalik.sbs",
    "hayaatieadhab.sbs", "kharabnahs.sbs", "atabkhha.sbs", "atabknha.sbs", "atabknhk.sbs",
    "atabknhs.sbs", "abkrzkr.sbs", "abkrzkz.sbs", "wishembed.pro", "mwish.pro",
    "strmwis.xyz", "awish.pro", "dwish.pro", "vidmoviesb.xyz", "embedwish.com",
    "cilootv.store", "uqloads.xyz", "tuktukcinema.store", "doodporn.xyz", "ankrzkz.sbs",
    "volvovideo.top", "streamwish.site", "wishfast.top", "ankrznm.sbs", "sfastwish.com",
    "eghjrutf.sbs", "eghzrutw.sbs", "guxhag.com", "playembed.online", "egsyxurh.sbs",
    "egtpgrvh.sbs", "flaswish.com", "obeywish.com", "cdnwish.com", "javsw.me",
    "cinemathek.online", "trgsfjll.sbs", "fsdcmo.sbs", "hailindihg.com", "anime4low.sbs",
    "mohahhda.site", "ma2d.store", "dancima.shop", "swhoi.com", "gsfqzmqu.sbs",
    "jodwish.com", "swdyu.com", "strwish.com", "asnwish.com", "kravaxxa.com",
    "wishonly.site", "playerwish.com", "katomen.store", "hlswish.com", "streamwish.fun",
    "swishsrv.com", "iplayerhls.com", "hlsflast.com", "4yftwvrdz7.sbs", "ghbrisk.com",
    "hgbazooka.com", "eb8gfmjn71.sbs", "cybervynx.com", "edbrdl7pab.sbs", "stbhg.click",
    "dhcplay.com", "strwish.xyz", "gradehgplus.com", "tryzendm.com", "hglink.to",
    "dumbalag.com", "haxloppd.com", "davioad.com", "uasopt.com", "hgcloud.to",
))
STREAMWISH_MIRRORS = ("hglamioz.com", "hgplaycdn.com",
                      "niramirus.com", "playnixes.com", "medixiru.com")
STREAMWISH_MIRRORS_HG = ("hanerix.com", "audinifer.com", "vibuxer.com")
STREAMWISH_HG_DOMAINS = frozenset(("dhcplay.com", "hglink.to", "hgcloud.to"))

FILELIONS_DEAD_DOMAINS = frozenset((
    "filelions.com", "filelions.to", "ajmidyadfihayh.sbs", "alhayabambi.sbs", "vidhideplus.com",
    "azipcdn.com", "mlions.pro", "alions.pro", "dlions.pro", "mivalyo.com", "vidhidefast.com",
    "filelions.live", "motvy55.store", "filelions.xyz", "lumiawatch.top", "filelions.online",
    "fviplions.com", "egsyxutd.sbs", "filelions.site", "filelions.co", "vidhidepre.com",
    "vidhidepro.com", "vidhidevip.com", "e4xb5c2xnz.sbs", "taylorplayer.com", "ryderjet.com",
    "techradar.ink", "anime7u.com", "coolciima.online", "gsfomqu.sbs", "bingezove.com",
    "katomen.online", "vidhide.fun", "6sfkrspw4u.sbs", "dingtezuni.com", "dinisglows.com",
    "dintezuvio.com",
))
FILELIONS_LIVE_HOST = "callistanise.com"
LULU_DEAD_DOMAINS = frozenset((
    "lulust.com", "luluvdo.com", "luluvdoo.com", "luluvid.com", "luluvido.com",
))
LULU_LIVE_HOST = "lulustream.com"


class LiteUrlParser:
    """Resolve supported video-hosting embed pages to stream URLs."""

    BYSE_ACCESS = {}

    def __init__(self, session=None):
        self.session = session or requests.Session()
        self.session.verify = False
        self.session.headers.update({"User-Agent": get_current_user_agent()})
        self.iptv_parser = None
        if iptv_urlparser is not None:
            try:
                self.iptv_parser = iptv_urlparser()
            except Exception as e:
                write_log(f"iptv_urlparser init error: {e}")

    @staticmethod
    def unpack_js(packed, radix, count, words):
        def decode(value):
            return (
                ("" if value < radix else decode(value // radix))
                + (
                    chr(value % radix + 29)
                    if value % radix > 35
                    else "0123456789abcdefghijklmnopqrstuvwxyz"[value % radix]
                )
            )

        replacements = {}
        for index in range(count):
            replacements[decode(index)] = (
                words[index] if index < len(
                    words) and words[index] else decode(index)
            )
        return re.sub(
            r"\b\w+\b", lambda match: replacements.get(match.group(0), match.group(0)), packed)

    @classmethod
    def extract_packed(cls, html_str):
        match = re.search(
            r"}\s*\('(.*)',\s*(\d+),\s*(\d+),\s*'([^']*)'\.split\('\|'\)", html_str, re.DOTALL)
        if not match:
            return html_str
        packed, radix, count, words = match.groups()
        return cls.unpack_js(packed, int(radix), int(count), words.split("|"))

    def parse_jwplayer(self, url):
        ua = self.session.headers.get("User-Agent") or get_current_user_agent()
        parsed_u = urllib.parse.urlparse(url)
        host_only = re.sub(r"^www\.", "", parsed_u.netloc.lower())
        parent_ref = self.session.headers.get("Referer")

        # Handle updown.cam download URLs auto-converting to embed
        if "updown." in host_only and not re.search(r"/embed-", parsed_u.path):
            m_code = re.search(r"/([a-zA-Z0-9]+)(?:\.html)?$", parsed_u.path)
            if m_code:
                url = f"{parsed_u.scheme}://{parsed_u.netloc}/embed-{m_code.group(1)}.html"
                parsed_u = urllib.parse.urlparse(url)
                host_only = re.sub(r"^www\.", "", parsed_u.netloc.lower())

        html_text = None
        if host_only in STREAMWISH_DOMAINS:
            # First try the original StreamWish URL with parent Referer
            try:
                hdrs_orig = {
                    "User-Agent": ua, "Referer": parent_ref or f"https://{parsed_u.netloc}/"}
                r_orig = self.session.get(url, headers=hdrs_orig, timeout=10)
                if r_orig.status_code == 200 and ("p,a,c,k,e" in r_orig.text or "sources" in r_orig.text or ".m3u8" in r_orig.text):
                    html_text = r_orig.text
            except Exception:
                pass

            if html_text is None:
                m_id = re.search(
                    r"//[^/]+/(?:e/|f/|d/|v/)?([0-9a-zA-Z]+)(?:[/?#.]|$)", url)
                if m_id:
                    file_id = m_id.group(1)
                    mirrors = (
                        STREAMWISH_MIRRORS_HG[:2] + STREAMWISH_MIRRORS[:1]
                        if host_only in STREAMWISH_HG_DOMAINS
                        else STREAMWISH_MIRRORS[:2] + STREAMWISH_MIRRORS_HG[:1]
                    )
                    for mirror in mirrors:
                        mirror_url = f"https://{mirror}/e/{file_id}"
                        try:
                            rm = self.session.get(
                                mirror_url,
                                headers={"Referer": parent_ref or f"https://{mirror}/",
                                         "User-Agent": ua},
                                timeout=10,
                            )
                            if rm.status_code == 200 and "p,a,c,k,e" in rm.text:
                                write_log(
                                    f"LiteUrlParser StreamWish working mirror found: {mirror}")
                                url = mirror_url
                                html_text = rm.text
                                break
                        except Exception:
                            pass
        elif host_only in FILELIONS_DEAD_DOMAINS:
            url = url.replace(parsed_u.netloc, FILELIONS_LIVE_HOST, 1)
        elif host_only in LULU_DEAD_DOMAINS:
            url = url.replace(parsed_u.netloc, LULU_LIVE_HOST, 1)

        if "dropload." in url:
            url = re.sub(
                r"dropload\.co/embed-([^./]+)\.html", r"dr0pstream.com/e/\1", url)
            url = url.replace("dropload.tv", "dr0pstream.com").replace(
                "dropload.io", "dr0pstream.com")

        if "uqload." in url:
            url = url.split("?")[0]
            m_uq = re.search(
                r"uqload\.[a-z]+/(?:e/|d/|embed-)?([a-zA-Z0-9]+)(?:\.html)*$", url)
            if m_uq:
                url = f"https://uqload.vc/embed-{m_uq.group(1)}.html"

        if any(h in url for h in ("vidspeed.", "vidoba.", "anafast.")):
            url = re.sub(
                r"/(?:d|e)/([a-zA-Z0-9]+)(?:\.html)?$", r"/embed-\1.html", url)

        if "vibuxer." in url:
            url = re.sub(
                r"/(?:d|embed-)/?([a-zA-Z0-9]+)(?:\.html)?$", r"/e/\1", url)

        if html_text is None:
            hdrs = {"User-Agent": ua, "Referer": parent_ref or url}
            if any(k in url for k in ("rubyvidhub.com", "rubystm.com", "streamruby", "stmruby", "1vid.")):
                hdrs.pop("Referer", None)
            response = self.session.get(url, headers=hdrs, timeout=10)
            if response.status_code == 403 and "Referer" in hdrs:
                hdrs.pop("Referer", None)
                response = self.session.get(url, headers=hdrs, timeout=10)
            if response.status_code != 200:
                return None
            html_text = response.text

        if "embed restricted for this domain" in html_text or "Embeds disabled" in html_text:
            try:
                r_no_ref = self.session.get(
                    url, headers={"User-Agent": ua}, timeout=10)
                if r_no_ref.status_code == 200 and "embed restricted for this domain" not in r_no_ref.text:
                    html_text = r_no_ref.text
            except Exception:
                pass

        if "embed restricted for this domain" in html_text or "Embeds disabled" in html_text:
            file_url = re.sub(
                r"/embed-([0-9a-zA-Z]+)[^/]*\.html.*", r"/\1.html", url)
            if file_url != url:
                try:
                    r_f = self.session.get(
                        file_url, headers={"User-Agent": ua}, timeout=10)
                    if r_f.status_code == 200:
                        html_text = r_f.text
                except Exception:
                    pass

        if "/d/" in url and "p,a,c,k,e" not in html_text:
            try:
                r_v = self.session.get(url.replace(
                    "/d/", "/v/"), headers={"User-Agent": ua, "Referer": url}, timeout=10)
                if r_v.status_code == 200 and "p,a,c,k,e" in r_v.text:
                    html_text = r_v.text
            except Exception:
                pass

        if ('name="op" value="embed"' in html_text or 'name="op" value="download"' in html_text or 'id="F1"' in html_text) and "<form" in html_text:
            m_code = re.sub(r"\.html?$", "", url).split("/")[-1].split("-")[-1]
            m_act = re.search(
                r'<form[^>]*action=["\']([^"\']+)["\']', html_text, re.I)
            post_target = urllib.parse.urljoin(
                url, m_act.group(1)) if m_act else url
            form_data = {"op": "embed", "file_code": m_code,
                         "auto": "1", "referer": url}
            for m_inp in re.finditer(r'<input[^>]*name=["\']([^"\']+)["\'][^>]*value=["\']([^"\']*)["\']', html_text, re.I):
                val = m_inp.group(2)
                name = m_inp.group(1)
                if val:
                    form_data[name] = val
            if not form_data.get("file_code"):
                form_data["file_code"] = m_code
            try:
                r_post = self.session.post(
                    post_target,
                    data=form_data,
                    headers={"Referer": url, "User-Agent": ua},
                    timeout=10,
                    stream=True,
                    allow_redirects=False,
                )
                if r_post.status_code in (301, 302, 303, 307, 308) and r_post.headers.get("Location"):
                    loc = r_post.headers["Location"]
                    if any(ext in loc.lower() for ext in (".m3u8", ".mp4", ".mkv")):
                        return {
                            "type": "hls" if ".m3u8" in loc.lower() else "mp4",
                            "stream_url": loc,
                            "referer": url,
                            "user_agent": ua,
                        }
                elif r_post.status_code == 200:
                    ct = r_post.headers.get("Content-Type", "")
                    if "video" not in ct and "octet-stream" not in ct:
                        html_text = r_post.text
            except Exception:
                pass

        if "function(p,a,c,k,e" in html_text:
            html_text = self.extract_packed(html_text)

        # Support StreamWish / StreamHG hlsLinks dict: {"hls4": "...", "hls3": "...", "hls2": "..."}
        stream_url = None
        is_hls = False
        parsed_ref = urllib.parse.urlparse(url)
        host_root = f"{parsed_ref.scheme}://{parsed_ref.netloc}/"
        origin = f"{parsed_ref.scheme}://{parsed_ref.netloc}"
        m3u8_headers = {"User-Agent": ua, "Referer": host_root, "Origin": origin}

        hls_links = dict(re.findall(
            r"""["'](hls\d)["']\s*:\s*["']([^"']+)["']""", html_text))
        if hls_links:
            host_for_join = f"{parsed_u.scheme}://{parsed_u.netloc}"
            candidates = []
            for k in ("hls4", "hls3", "hls2"):
                cand = hls_links.get(k)
                if cand:
                    full_cand = urllib.parse.urljoin(
                        host_for_join, cand.replace(r"\/", "/"))
                    if full_cand.startswith("//"):
                        full_cand = "https:" + full_cand
                    if full_cand.startswith("http"):
                        candidates.append(full_cand)
            for full_cand in candidates:
                variants = self.get_direct_m3u8_playlist(
                    full_cand, headers=m3u8_headers, check_content=True)
                if variants and variants[0].get("url"):
                    stream_url = variants[0]["url"]
                    is_hls = True
                    break
            if not stream_url:
                return None

        if not stream_url:
            match = re.search(
                r'''["'](https?://[^"'\s<>]+\.(?:m3u8|mp4|mkv)(?:\?[^"'\s<>]*)?)["']''', html_text)
            if not match:
                match = re.search(
                    r'''["'](//[^"'\s<>]+\.(?:m3u8|mp4|mkv)(?:\?[^"'\s<>]*)?)["']''', html_text)
            if not match:
                match = re.search(r"file\s*:\s*[\"'](https?://[^\"'\s<>]+)[\"']", html_text)
            if not match:
                match = re.search(r'''file"\s*:\s*"(https?://[^"\s<>]+)"''', html_text)
            if not match:
                return None
            stream_url = match.group(1).replace(
                "\\/", "/").replace("&amp;", "&")
            if stream_url.startswith("//"):
                stream_url = "https:" + stream_url
            if ".m3u8" in stream_url:
                is_hls = True
                variants = self.get_direct_m3u8_playlist(
                    stream_url, headers=m3u8_headers)
                if variants and variants[0].get("url"):
                    stream_url = variants[0]["url"]

        return {
            "type": "hls" if (is_hls or ".m3u8" in stream_url) else "mp4",
            "stream_url": stream_url,
            "referer": host_root,
            "user_agent": ua,
        }

    def parse_vidmoly(self, url):
        ua = self.session.headers.get("User-Agent") or get_current_user_agent()
        if "embed" not in url:
            m_id = re.search(r"/([A-Za-z0-9]{12})[/.]", url + "/")
            if m_id:
                parsed = urllib.parse.urlparse(url)
                url = f"{parsed.scheme}://{parsed.netloc}/embed-{m_id.group(1)}.html"

        response = self.session.get(
            url, headers={"Referer": url, "User-Agent": ua}, timeout=10)
        html_text = response.text if response.status_code == 200 else ""

        if "sources" not in html_text and "<title>Please wait</title>" not in html_text:
            m_id = re.search(
                r"/(?:embed-|[ewv]/)?([A-Za-z0-9]{12})[/.]", url + "/")
            if m_id and "//vidmoly.biz/" not in url:
                url = f"https://vidmoly.biz/embed-{m_id.group(1)}.html"
                response = self.session.get(
                    url, headers={"Referer": url, "User-Agent": ua}, timeout=10)
                if response.status_code != 200:
                    return None
                html_text = response.text

        if "<title>Please wait</title>" in html_text:
            token_match = re.search(r"\?g=([a-fA-F0-9]+)", html_text)
            if token_match:
                response = self.session.get(
                    f"{url}?g={token_match.group(1)}",
                    headers={"Referer": url, "User-Agent": ua,
                             "Upgrade-Insecure-Requests": "1"},
                    timeout=10,
                )
                html_text = response.text

        match = re.search(
            r'''sources\s*:\s*\[\s*\{\s*file\s*:\s*["']([^"']+)["']''', html_text)
        if not match:
            match = re.search(
                r'''sources[^"']*?["']([^"']+\.m3u8[^"']*)["']''', html_text)
        if match:
            stream_url = match.group(1)
            parsed_ref = urllib.parse.urlparse(url)
            host_root = f"{parsed_ref.scheme}://{parsed_ref.netloc}/"
            variants = self.get_direct_m3u8_playlist(
                stream_url,
                headers={"User-Agent": ua, "Referer": host_root,
                         "Origin": host_root[:-1]},
            )
            if variants and variants[0].get("url"):
                stream_url = variants[0]["url"]
            return {"type": "hls", "stream_url": stream_url, "referer": host_root, "user_agent": ua}
        return None

    def parse_okru(self, url):
        ua = self.session.headers.get("User-Agent") or get_current_user_agent()
        response = self.session.get(
            url, headers={"User-Agent": ua}, timeout=10)
        match = re.search(r'data-options="([^"]+)', response.text)
        if not match:
            return None

        decoded = match.group(1).replace("&quot;", '"').replace("&amp;", "&")
        data = json.loads(decoded)
        metadata = data.get("flashvars", {}).get("metadata")
        if isinstance(metadata, str):
            metadata = json.loads(metadata)

        stream_url = (
            metadata.get("hlsManifestUrl")
            or metadata.get("ondemandHls")
            or metadata.get("hlsMasterPlaylistUrl")
        )
        if stream_url:
            parsed = urllib.parse.urlparse(url)
            host_root = f"{parsed.scheme}://{parsed.netloc}/"
            return {"type": "hls", "stream_url": stream_url, "referer": host_root, "user_agent": ua}
        return None

    def parse_abyss(self, url):
        if AES is None or Counter is None:
            return None
        response = self.session.get(url, timeout=10)
        match = re.search(
            r'''(?:const|var|let)\s+datas\s*=\s*["']([^"']+)["']''', response.text)
        if not match:
            return None

        data = json.loads(base64.b64decode(match.group(1)).decode("latin-1"))
        slug, md5_id, user_id = data.get("slug"), data.get(
            "md5_id"), data.get("user_id")
        media = data.get("media")
        if not isinstance(media, dict) and media:
            encrypted = bytes(ord(char) & 0xFF for char in media)
            seed = f"{user_id}:{slug}:{md5_id}".encode("utf-8")
            key = md5(seed).hexdigest().encode("utf-8")
            counter_value = int(key[:16].hex(), 16)
            cipher = AES.new(
                key, AES.MODE_CTR, counter=Counter.new(128, initial_value=counter_value))
            try:
                media = json.loads(cipher.decrypt(encrypted).decode("utf-8"))
            except Exception:
                return None

        if isinstance(media, dict):
            hls = media.get("hls", {})
            for key in ("file", "url", "master", "src"):
                if hls.get(key):
                    return {
                        "type": "hls",
                        "stream_url": hls[key].replace("\\/", "/"),
                        "referer": url,
                    }
            for source in media.get("mp4", {}).get("sources", []):
                if source.get("file"):
                    return {
                        "type": "mp4",
                        "stream_url": source["file"].replace("\\/", "/"),
                        "referer": url,
                    }
        return None

    def parse_doodstream(self, url):
        # 1. First try system urlparser's parserDOOD (from Plugins.Extensions.urlparser)
        if self.iptv_parser is not None and hasattr(self.iptv_parser, "pp") and hasattr(self.iptv_parser.pp, "parserDOOD"):
            try:
                write_log(
                    f"LiteUrlParser delegating to self.iptv_parser.pp.parserDOOD: {url}")
                res_tab = self.iptv_parser.pp.parserDOOD(url)
                if res_tab and isinstance(res_tab, (list, tuple)) and len(res_tab) > 0:
                    u = res_tab[0].get("url")
                    if u:
                        s_url = str(u)
                        meta = getattr(u, "meta", {}) if hasattr(
                            u, "meta") else {}
                        ref = meta.get("Referer") or url
                        ua = meta.get("User-Agent") or get_current_user_agent()
                        write_log(
                            f"LiteUrlParser parserDOOD success: stream={s_url[:60]}... referer={ref}")
                        return {
                            "type": "mp4",
                            "stream_url": s_url,
                            "referer": ref,
                            "user_agent": ua
                        }
            except Exception as e:
                write_log(f"LiteUrlParser parserDOOD error: {e}")

        # 2. Native fallback parser
        url = url.replace("/w/", "/e/")
        url = re.sub(r"/(?:d|f)/([a-zA-Z0-9]+)", r"/e/\1", url)
        try:
            ua = self.session.headers.get(
                "User-Agent") or get_current_user_agent()
            candidates = [url]
            parsed_in = urllib.parse.urlparse(url)
            if parsed_in.netloc:
                for mirror in ("playmogo.com", "dsvplay.com"):
                    if mirror not in parsed_in.netloc:
                        candidates.append(url.replace(
                            parsed_in.netloc, mirror, 1))

            response = None
            for cand in candidates:
                try:
                    r = self.session.get(
                        cand, headers={"Referer": cand, "User-Agent": ua}, timeout=10)
                    if r.status_code == 200 and "<title>Video not found" not in r.text:
                        response = r
                        break
                except Exception:
                    pass
            if not response:
                return None

            html_text = response.text
            match = re.search(r"(/pass_md5/[^'\"\s]+)", html_text)
            if not match:
                return None
            base_domain = urllib.parse.urlparse(response.url).netloc
            pass_url = f"https://{base_domain}{match.group(1)}"
            pass_resp = self.session.get(
                pass_url, headers={"Referer": response.url, "User-Agent": ua}, timeout=10
            )
            if pass_resp.status_code != 200 or not pass_resp.text:
                return None
            if "cloudflarestorage." in pass_resp.text:
                stream_url = pass_resp.text.strip()
            else:
                random_suffix = "".join(random.choices(
                    string.ascii_letters + string.digits, k=10))
                token = match.group(1).split("/")[-1]
                expiry = int(time.time() * 1000)
                stream_url = f"{pass_resp.text}{random_suffix}?token={token}&expiry={expiry}"
            return {"type": "mp4", "stream_url": stream_url, "referer": response.url, "user_agent": ua}
        except Exception:
            return None

    def parse_streamtape(self, url):
        url = re.sub(r"/v/([a-zA-Z0-9]+)", r"/e/\1", url)
        try:
            ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:139.0) Gecko/20100101 Firefox/139.0"
            response = self.session.get(
                url, headers={"Referer": url, "User-Agent": ua}, timeout=10)
            if response.status_code != 200:
                return None
            html_text = response.text
            match = re.search(
                r'''document\.getElementById\(['"](?:robotlink|ideoolink)['"]\)\.innerHTML\s*=\s*['"]([^'"]+)['"]\s*\+\s*\(['"]([^'"]+)['"]\)\.substring\((\d+)\)(?:\.substring\((\d+)\))?''',
                html_text,
            )
            if match:
                prefix, token_part, s1, s2 = match.groups()
                s1 = int(s1)
                s2 = int(s2) if s2 else 0
                stream_url = prefix + token_part[s1:][s2:]
                if stream_url.startswith("//"):
                    stream_url = "https:" + stream_url
                elif stream_url.startswith("/"):
                    stream_url = "https:/" + stream_url
                return {"type": "mp4", "stream_url": stream_url, "referer": url, "user_agent": ua}

            m2 = re.search(
                r'''['"]((?:https?:)?//[^/]+/get_video\?[^'"]+)['"]''', html_text)
            if m2:
                stream_url = m2.group(1)
                if stream_url.startswith("//"):
                    stream_url = "https:" + stream_url
                return {"type": "mp4", "stream_url": stream_url, "referer": url, "user_agent": ua}
            return None
        except Exception:
            return None

    def parse_mixdrop(self, url):
        media_id = re.search(r"/[fe]/(\w+)", url)
        if not media_id:
            return None
        embed_url = f"https://mixdrop.ag/e/{media_id.group(1)}"
        try:
            ua = self.session.headers.get(
                "User-Agent") or get_current_user_agent()
            hdrs = {"User-Agent": ua, "Referer": "https://mixdrop.ag/",
                    "Origin": "https://mixdrop.ag"}
            response = self.session.get(embed_url, headers=hdrs, timeout=10)
            if response.status_code != 200:
                return None
            final_url = response.url or embed_url
            html_text = response.text
            redirect = re.search(
                r'''location\s*=\s*["'](/[^'"]+)''', html_text)
            if redirect:
                final_url = urllib.parse.urljoin(final_url, redirect.group(1))
                r2 = self.session.get(final_url, headers=hdrs, timeout=10)
                if r2.status_code == 200:
                    html_text = r2.text
                    final_url = r2.url or final_url
            if "function(p,a,c,k,e" in html_text:
                html_text = self.extract_packed(html_text)
            match = re.search(
                r'''(?:MDCore\.)?(?:vsr|wurl|surl|vurl)\s*=\s*["']([^"']+)["']''', html_text)
            if match:
                stream_url = match.group(1)
                if stream_url.startswith("//"):
                    stream_url = "https:" + stream_url
                return {"type": "mp4", "stream_url": stream_url, "referer": final_url, "user_agent": ua}
            return None
        except Exception:
            return None

    def parse_forafile(self, url):
        try:
            if "/embed-" not in url and re.search(r"forafile\.[a-z]+/([a-zA-Z0-9]+)", url):
                url = re.sub(r"forafile\.[a-z]+/([a-zA-Z0-9]+).*",
                             r"https://forafile.com/embed-\1.html", url)
            return self.parse_jwplayer(url)
        except Exception:
            return None

    def get_direct_m3u8_playlist(self, url, headers=None, check_content=False):
        """Fetch master m3u8 and return list of variants or direct url."""
        hdrs = dict(headers or {})
        try:
            r = self.session.get(url, headers=hdrs, timeout=10)
            if r.status_code == 200:
                content = r.text
                if "#EXT-X-STREAM-INF:" in content:
                    lines = [line.strip()
                             for line in content.splitlines() if line.strip()]
                    streams = []
                    for i, line in enumerate(lines):
                        if line.startswith("#EXT-X-STREAM-INF:"):
                            if i + 1 < len(lines):
                                sub_url = lines[i + 1]
                                bw_match = re.search(r"BANDWIDTH=(\d+)", line)
                                bw = int(bw_match.group(1)) if bw_match else 0
                                res_match = re.search(
                                    r"RESOLUTION=([0-9x]+)", line)
                                resolution = res_match.group(
                                    1) if res_match else ""
                                full_sub_url = urllib.parse.urljoin(
                                    url, sub_url)
                                name = f"{resolution} ({bw // 1000}k)" if resolution else f"{bw // 1000}k"
                                streams.append(
                                    {"name": name, "url": full_sub_url, "bandwidth": bw})
                    if streams:
                        streams.sort(
                            key=lambda s: s["bandwidth"], reverse=True)
                        return streams
                if check_content:
                    return [{"name": "Original", "url": url}] if "#EXTM3U" in content else []
        except Exception as e:
            write_log(f"get_direct_m3u8_playlist error: {e}")
            if check_content:
                return []
        if check_content:
            return []
        return [{"name": "Original", "url": url}]

    def parserBYSE(self, baseUrl, parent_referer=""):
        """Full BYSE parser matching E2iPlayer's parserBYSE with pure-Python crypto fallbacks."""
        UA = "Mozilla/5.0 (Linux; Android 10; TX6s) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Mobile Safari/537.36"

        def b64urlEncode(s, strip=False):
            if isinstance(s, str):
                s = s.encode("utf-8")
            res = base64.urlsafe_b64encode(s).decode("ascii")
            if strip:
                res = res.rstrip("=")
            return res

        def fp(x, y, z):
            v_id = hexlify(os.urandom(x)).decode()
            d_id = hexlify(os.urandom(x)).decode()
            ctime = int(time.time())
            t_data = {
                "viewer_id": v_id,
                "device_id": d_id,
                "confidence": round(uniform(y, z), 2),
                "iat": ctime,
                "exp": ctime + 600,
            }
            t_bdata = b64urlEncode(json.dumps(t_data), strip=True)
            t_sig = b64urlEncode(sha256(t_bdata.encode()).digest(), strip=True)
            token = "{0}.{1}".format(t_bdata, t_sig)
            t_data.update({"token": token})
            t_data.pop("iat")
            t_data.pop("exp")
            return {"fingerprint": t_data}

        def ft(e):
            t = e.replace("-", "+").replace("_", "/")
            r = 0 if len(t) % 4 == 0 else 4 - len(t) % 4
            n = t + "=" * r
            return base64.b64decode(n)

        def xn(e, v):
            if v:
                v = int(v)
                if 0 < v <= len(e):
                    e = [e[v - 1], e[len(e) - v]]
            t = list(map(ft, e))
            return b"".join(t)

        def fh(v):
            return b64urlEncode(sha256(str(v).encode("ascii")).digest(), strip=True)

        def wn(challenge):
            nonce = str(challenge.get("nonce") or "")
            nonce_bytes = nonce.encode("utf-8")
            if ECDSA_SigningKey is not None and ECDSA_NIST256p is not None:
                sk = ECDSA_SigningKey.generate(
                    curve=ECDSA_NIST256p, hashfunc=sha256)
                vk = sk.verifying_key.to_string()
                signature = sk.sign(nonce_bytes, hashfunc=sha256)
                x_bytes, y_bytes = vk[:32], vk[32:]
            elif ECC is not None and DSS is not None and C_SHA256 is not None:
                key = ECC.generate(curve="P-256")
                vk = key.public_key()
                x_bytes = vk.pointQ.x.to_bytes()
                y_bytes = vk.pointQ.y.to_bytes()
                signer = DSS.new(key, "fips-186-3")
                signature = signer.sign(C_SHA256.new(nonce_bytes))
            else:
                x_bytes, y_bytes, signature = _PureP256.generate_and_sign(
                    nonce_bytes)

            pub = {
                "crv": "P-256",
                "ext": True,
                "key_ops": ["verify"],
                "kty": "EC",
                "x": b64urlEncode(x_bytes, strip=True),
                "y": b64urlEncode(y_bytes, strip=True),
            }
            r = uniform(0, 1)
            return {
                "viewer_id": "",
                "device_id": "",
                "challenge_id": challenge.get("challenge_id", ""),
                "nonce": nonce,
                "signature": b64urlEncode(signature, strip=True),
                "public_key": pub,
                "client": {
                    "user_agent": UA,
                    "architecture": "arm",
                    "bitness": "32",
                    "platform": "Android",
                    "platform_version": "10.0.0",
                    "model": "TX6s",
                    "ua_full_version": "137.0.7337.0",
                    "brand_full_versions": [{"brand": "Chromium", "version": "137.0.7337.0"}],
                    "pixel_ratio": 1,
                    "screen_width": 1280,
                    "screen_height": 720,
                    "color_depth": 24,
                    "languages": ["en-US"],
                    "timezone": "America/New_York",
                    "hardware_concurrency": 4,
                    "device_memory": 2,
                    "touch_points": 1,
                    "webgl_vendor": "Google Inc. (ARM)",
                    "webgl_renderer": "ANGLE (ARM, Mali-G31 MP2, OpenGL ES 3.2)",
                    "canvas_hash": fh(r),
                    "audio_hash": fh(r + 1),
                    "webgl_params_hash": fh(r + 2),
                    "fonts_hash": fh(r + 3),
                    "codecs_hash": fh(r + 4),
                    "media_devices": "ai1ao1vi4",
                    "pointer_type": "coarse",
                    "extra": {"vendor": "Google Inc.", "appVersion": UA[len("Mozilla/"):]},
                },
                "storage": {},
                "attributes": {"entropy": "high"},
            }

        def powBytes(s):
            return [ord(ch) & 255 for ch in s]

        def grAbsorb(data, state=(1779033703, 3144134277, 1013904242, 2773480762)):
            M = 0xFFFFFFFF
            a, b, c, d = state
            for i in data:
                a = (a + i) & M
                a = ((a << 7) | (a >> 25)) & M
                a = (a + b) & M
                d ^= a
                d = ((d << 16) | (d >> 16)) & M
                c = (c + d) & M
                b ^= c
                b = ((b << 12) | (b >> 20)) & M
                a = (a + b) & M
                d ^= a
                d = ((d << 8) | (d >> 24)) & M
                c = (c + d) & M
                b ^= c
                b = ((b << 7) | (b >> 25)) & M
            return a, b, c, d

        def gr(state, tail):
            M = 0xFFFFFFFF
            a, b, c, d = grAbsorb(tail, state)
            for _i in range(8):
                a = (a + b) & M
                d ^= a
                d = ((d << 16) | (d >> 16)) & M
                c = (c + d) & M
                b ^= c
                b = ((b << 12) | (b >> 20)) & M
                a = (a + b) & M
                d ^= a
                d = ((d << 8) | (d >> 24)) & M
                c = (c + d) & M
                b ^= c
                b = ((b << 7) | (b >> 25)) & M
            r = [0] * 512
            for i in range(512):
                a = (a + b) & M
                d ^= a
                d = ((d << 16) | (d >> 16)) & M
                c = (c + d) & M
                b ^= c
                b = ((b << 12) | (b >> 20)) & M
                a = (a + b) & M
                d ^= a
                d = ((d << 8) | (d >> 24)) & M
                c = (c + d) & M
                b ^= c
                b = ((b << 7) | (b >> 25)) & M
                r[i] = a ^ c
            for _i in range(2):
                for s in range(512):
                    x = r[s]
                    x = (x + r[x & 511]) & M
                    x = ((x << 13) | (x >> 19)) & M
                    x ^= (r[(s + 1) & 511] * 2654435761) & M
                    r[s] = x
                    a ^= x
                    a = (a + b) & M
                    d ^= a
                    d = ((d << 16) | (d >> 16)) & M
                    c = (c + d) & M
                    b ^= c
                    b = ((b << 12) | (b >> 20)) & M
                    a = (a + b) & M
                    d ^= a
                    d = ((d << 8) | (d >> 24)) & M
                    c = (c + d) & M
                    b ^= c
                    b = ((b << 7) | (b >> 25)) & M
            zeros = 0
            for i in range(0, 512, 64):
                a = (a + b) & M
                d ^= a
                d = ((d << 16) | (d >> 16)) & M
                c = (c + d) & M
                b ^= c
                b = ((b << 12) | (b >> 20)) & M
                a = (a + b) & M
                d ^= a
                d = ((d << 8) | (d >> 24)) & M
                c = (c + d) & M
                b ^= c
                b = ((b << 7) | (b >> 25)) & M
                s = a
                for x in r[i:i + 64]:
                    s = (s + x) & M
                    s = ((s << 5) | (s >> 27)) & M
                    s ^= (x * 2246822519) & M
                s ^= c
                if s:
                    return zeros + 32 - s.bit_length()
                zeros += 32
            return zeros

        def er(t, e, timeout):
            if e <= 0:
                return "0", 0
            state = grAbsorb(powBytes(t + ":"))
            start = time.time()
            s = 0
            while True:
                for _i in range(16):
                    if gr(state, powBytes(str(s))) >= e:
                        return str(s), s + 1
                    s += 1
                if time.time() - start > timeout:
                    return None, s

        def try_json(resp):
            try:
                return resp.json()
            except Exception:
                return None

        def post_headers(base_hdr):
            h = dict(base_hdr)
            h["Content-Type"] = "application/json"
            h["Sec-Fetch-Site"] = "same-origin"
            h["Sec-Fetch-Mode"] = "cors"
            h["Sec-Fetch-Dest"] = "empty"
            return h

        try:
            parent = parent_referer or self.session.headers.get("Referer", "")
            baseUrl = re.sub(
                r"/(?:d|download|dwn|v)/([0-9a-zA-Z]+)", r"/e/\1", str(baseUrl))
            for redirectDomain in ["boosteradx.online", "byse.sx", "streamlyplayer.online"]:
                baseUrl = baseUrl.replace(
                    redirectDomain, "streamlyplayero.online")

            parsed = urllib.parse.urlparse(baseUrl)
            ref = f"{parsed.scheme}://{parsed.netloc}/"
            midMatch = re.search(
                r"/(?:e|d|download|dwn|v)/([0-9a-zA-Z]+)", baseUrl)
            if not midMatch:
                write_log(
                    f"parserBYSE: could not extract video code from {baseUrl}")
                return None
            mid = midMatch.group(1)

            HTTP_HEADER = {
                "User-Agent": UA,
                "Accept": "*/*",
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": ref,
                "Origin": ref[:-1],
            }

            embed = ""
            detailsUrl = f"{ref}api/videos/{mid}/details"
            r = self.session.get(detailsUrl, headers=HTTP_HEADER, timeout=15)
            details = try_json(r) if r.status_code == 200 else None

            if not details or r.status_code == 404 or (isinstance(details, dict) and details.get("error") and not details.get("embed_frame_url")):
                embed = "embed/"
                detailsUrl = f"{ref}api/videos/{mid}/{embed}details"
                hdr = dict(HTTP_HEADER)
                if parent and parent.startswith("http"):
                    pp = urllib.parse.urlparse(parent)
                    parent_root = f"{pp.scheme}://{pp.netloc}/"
                    hdr["Referer"] = parent_root
                    hdr["Origin"] = parent_root[:-1]
                r = self.session.get(detailsUrl, headers=hdr, timeout=15)
                details = try_json(r)
                if not isinstance(details, dict):
                    write_log(
                        f"parserBYSE: embed/details failed (HTTP {r.status_code})")
                    return None
                if details.get("error") and not details.get("embed_frame_url"):
                    # Retry without parent Referer in case parent wasn't needed
                    r = self.session.get(
                        detailsUrl, headers=HTTP_HEADER, timeout=15)
                    details = try_json(r)
                    if not isinstance(details, dict) or (details.get("error") and not details.get("embed_frame_url")):
                        write_log(f"parserBYSE: details error: {details}")
                        return None

            embedUrl = details.get("embed_frame_url")
            if embedUrl:
                ep = urllib.parse.urlparse(embedUrl)
                ref = f"{ep.scheme}://{ep.netloc}/"
                HTTP_HEADER["X-Embed-Parent"] = baseUrl
                HTTP_HEADER["Referer"] = ref
                HTTP_HEADER["Origin"] = ref[:-1]
                if parent and parent.startswith("http"):
                    pp = urllib.parse.urlparse(parent)
                    HTTP_HEADER["X-Embed-Origin"] = pp.netloc.replace(
                        "www.", "", 1)
                    HTTP_HEADER["X-Embed-Referer"] = f"{pp.scheme}://{pp.netloc}/"

            settingsUrl = f"{ref}api/videos/{mid}/{embed}settings"
            r = self.session.get(settingsUrl, headers=HTTP_HEADER, timeout=15)
            settings = try_json(r) if r.status_code == 200 else None
            if not isinstance(settings, dict):
                settings = {}

            playbackUrl = f"{ref}api/videos/{mid}/{embed}playback"
            needCaptcha = settings.get("captcha_required", False)
            playback_data = None

            if not needCaptcha:
                r = self.session.post(
                    playbackUrl,
                    data=json.dumps(fp(16, 0.83, 0.94)),
                    headers=post_headers(HTTP_HEADER),
                    timeout=20,
                )
                rj = try_json(r) or {}
                if r.status_code == 428 or rj.get("error") == "captcha_required":
                    write_log("parserBYSE: playback requires captcha challenge")
                    needCaptcha = True
                elif r.status_code == 200 and rj:
                    playback_data = rj

            if needCaptcha:
                cached_access = self.BYSE_ACCESS.get(ref)
                if cached_access and cached_access[0] > time.time():
                    write_log("parserBYSE: reusing cached captcha token")
                    HTTP_HEADER["X-Captcha-Token"] = cached_access[2]
                    r = self.session.post(
                        playbackUrl,
                        data=json.dumps({"fingerprint": cached_access[1]}),
                        headers=post_headers(HTTP_HEADER),
                        timeout=20,
                    )
                    rj = try_json(r)
                    if r.status_code == 200 and rj and not rj.get("error"):
                        playback_data = rj
                    else:
                        self.BYSE_ACCESS.pop(ref, None)
                        HTTP_HEADER.pop("X-Captcha-Token", None)

                if playback_data is None:
                    challengeUrl = f"{ref}api/videos/access/challenge"
                    r = self.session.post(
                        challengeUrl, data="", headers=post_headers(HTTP_HEADER), timeout=20)
                    challenge = try_json(r) if r.status_code == 200 else None
                    if not isinstance(challenge, dict):
                        write_log(
                            f"parserBYSE: challenge failed (HTTP {r.status_code})")
                        return None

                    attestUrl = f"{ref}api/videos/access/attest"
                    attest_payload = wn(challenge)
                    r = self.session.post(
                        attestUrl,
                        data=json.dumps(attest_payload),
                        headers=post_headers(HTTP_HEADER),
                        timeout=20,
                    )
                    attest = try_json(r) if r.status_code == 200 else None
                    if not isinstance(attest, dict) or not attest.get("token"):
                        write_log(
                            f"parserBYSE: attest rejected: {r.text[:200]}")
                        return None

                    fingerprint = {
                        "token": attest.get("token"),
                        "viewer_id": attest.get("viewer_id"),
                        "device_id": attest.get("device_id"),
                        "confidence": attest.get("confidence"),
                    }

                    captchaUrl = f"{ref}api/videos/{mid}/{embed}captcha"
                    r = self.session.post(
                        captchaUrl,
                        data=json.dumps({"fingerprint": fingerprint}),
                        headers=post_headers(HTTP_HEADER),
                        timeout=20,
                    )
                    captcha = try_json(r) if r.status_code == 200 else None
                    if not isinstance(captcha, dict) or not captcha.get("pow_token"):
                        write_log(
                            f"parserBYSE: captcha request failed: {r.text[:200]}")
                        return None

                    pow_nonce = captcha.get("pow_nonce") or ""
                    difficulty = int(captcha.get("pow_difficulty") or 0)
                    timeLimit = min(180.0, max(20.0, float(
                        captcha.get("expires_in") or 300) - 60.0))

                    t0 = time.time()
                    solution, hashes = er(pow_nonce, difficulty, timeLimit)
                    write_log(
                        f"parserBYSE: solved PoW difficulty={difficulty} in {time.time()-t0:.2f}s (solution={solution}, hashes={hashes})")
                    if solution is None:
                        write_log("parserBYSE: PoW timed out")
                        return None

                    verifyUrl = f"{ref}api/videos/{mid}/{embed}captcha/verify"
                    verifyPost = {
                        "pow_token": captcha.get("pow_token"),
                        "solution": solution,
                        "fingerprint": fingerprint,
                    }
                    r = self.session.post(
                        verifyUrl,
                        data=json.dumps(verifyPost),
                        headers=post_headers(HTTP_HEADER),
                        timeout=20,
                    )
                    verify = try_json(r) if r.status_code == 200 else None
                    if not isinstance(verify, dict) or not verify.get("token"):
                        write_log(
                            f"parserBYSE: captcha verify failed: {r.text[:200]}")
                        return None

                    captcha_token = verify["token"]
                    HTTP_HEADER["X-Captcha-Token"] = captcha_token
                    lifetime = min(
                        float(verify.get("expires_in") or 0), 1800.0) - 60.0
                    if lifetime > 0:
                        self.BYSE_ACCESS[ref] = (
                            time.time() + lifetime, fingerprint, captcha_token)

                    r = self.session.post(
                        playbackUrl,
                        data=json.dumps({"fingerprint": fingerprint}),
                        headers=post_headers(HTTP_HEADER),
                        timeout=20,
                    )
                    playback_data = try_json(
                        r) if r.status_code == 200 else None

            if not isinstance(playback_data, dict):
                return None

            sources = playback_data.get("sources")
            if not sources and playback_data.get("playback"):
                pd = playback_data.get("playback")
                iv = ft(pd.get("iv"))
                key = xn(pd.get("key_parts"), pd.get("version"))
                pl = ft(pd.get("payload"))

                decrypted = None
                if python_aesgcm is not None:
                    try:
                        cipher = python_aesgcm.new(key)
                        decrypted = cipher.open(iv, pl)
                    except Exception as e:
                        write_log(f"parserBYSE python_aesgcm error: {e}")

                if decrypted is None and AES is not None and hasattr(AES, "MODE_GCM"):
                    try:
                        cipher = AES.new(key, AES.MODE_GCM, nonce=iv)
                        decrypted = cipher.decrypt_and_verify(
                            pl[:-16], pl[-16:])
                    except Exception as e:
                        write_log(
                            f"parserBYSE PyCryptodome AES_GCM error: {e}")

                if decrypted is None and AESGCM is not None:
                    try:
                        aesgcm = AESGCM(key)
                        decrypted = aesgcm.decrypt(iv, pl, None)
                    except Exception as e:
                        write_log(f"parserBYSE cryptography AESGCM error: {e}")

                if decrypted is None:
                    try:
                        decrypted = _PureAESGCM.decrypt(key, iv, pl)
                    except Exception as e:
                        write_log(f"parserBYSE _PureAESGCM error: {e}")

                if decrypted:
                    if isinstance(decrypted, (bytes, bytearray)):
                        decrypted = decrypted.decode("latin-1")
                    sources = json.loads(decrypted).get("sources")

            if sources:
                best = sources[0]
                stream_url = best.get("url", "")
                if stream_url:
                    if ".m3u8" in stream_url:
                        variants = self.get_direct_m3u8_playlist(
                            stream_url,
                            headers={"User-Agent": UA,
                                     "Referer": ref, "Origin": ref[:-1]},
                        )
                        if variants and variants[0].get("url"):
                            stream_url = variants[0]["url"]
                    return {
                        "type": "hls" if ".m3u8" in stream_url else "mp4",
                        "stream_url": stream_url,
                        "referer": ref,
                        "user_agent": UA,
                    }
        except Exception as e:
            write_log(f"parserBYSE critical error: {e}")
        return None

    parse_byse = parserBYSE

    def parse_pixeldrain(self, url):
        m = re.search(r"/u/([a-zA-Z0-9]+)", url)
        if m:
            file_id = m.group(1)
            return {
                "type": "mp4",
                "stream_url": f"https://pixeldrain.com/api/file/{file_id}",
                "referer": url,
            }
        return None

    def parse_mediafire(self, url):
        try:
            r = self.session.get(
                url, headers={"User-Agent": get_current_user_agent()}, timeout=10)
            if r.status_code == 200:
                m = re.search(
                    r'''href=["'](https?://download[^"'\s]+)["']''', r.text)
                if m:
                    return {
                        "type": "mp4",
                        "stream_url": m.group(1),
                        "referer": url,
                    }
        except Exception:
            pass
        return None

    def parse_albaplayer(self, url, referer=None):
        try:
            ua = get_current_user_agent()
            ref = referer or "https://aflamfree.one/"
            r = self.session.get(
                url, headers={"User-Agent": ua, "Referer": ref}, timeout=10)
            if r.status_code == 200:
                m = re.search(
                    r'''<iframe[^>]+src=["']([^"']+)["']''', r.text, re.I)
                if m:
                    ifr_src = m.group(1).strip()
                    if ifr_src.startswith("//"):
                        ifr_src = "https:" + ifr_src
                    return self.resolve(ifr_src, referer=url)
        except Exception as e:
            write_log(f"LiteUrlParser albaplayer error: {e}")
        return None

    def parse_vk(self, url, referer=None):
        try:
            ua = get_current_user_agent()
            r = self.session.get(
                url, headers={"User-Agent": ua, "Referer": referer or url}, timeout=10)
            if r.status_code == 200:
                text = r.text
                if "mp4" not in text and ".m3u8" not in text:
                    m_hash = re.search(r'"video"\s*:\s*"([a-f0-9]{32})"', text)
                    m_oid = re.search(r'oid=(-?\d+)', url)
                    m_id = re.search(r'id=(\d+)', url)
                    if m_hash and m_oid and m_id:
                        hash_url = f"https://vk.com/video_ext.php?oid={m_oid.group(1)}&id={m_id.group(1)}&hash={m_hash.group(1)}"
                        r2 = self.session.get(
                            hash_url, headers={"User-Agent": ua, "Referer": referer or url}, timeout=10)
                        if r2.status_code == 200:
                            text = r2.text

                m3u8_match = re.search(
                    r'''["'](https?:\\?/\\?/[^"'\s]+\.m3u8[^"'\s]*)["']''', text)
                if m3u8_match:
                    s_url = m3u8_match.group(1).replace("\\/", "/")
                    return {
                        "type": "hls",
                        "stream_url": s_url,
                        "user_agent": ua,
                        "referer": url,
                    }
                mp4_matches = re.findall(
                    r'''["'](?:mp4_([0-9]+)|url([0-9]+))["']\s*[:=]\s*["'](https?:[^"'\s]+)["']''', text)
                if mp4_matches:
                    best = None
                    best_q = -1
                    for q1, q2, u in mp4_matches:
                        q_str = q1 or q2
                        q = int(q_str) if q_str and q_str.isdigit() else 0
                        if q > best_q:
                            best_q = q
                            best = u.replace("\\/", "/")
                    if best:
                        return {
                            "type": "mp4",
                            "stream_url": best,
                            "user_agent": ua,
                            "referer": url,
                        }
                mp4_raw = re.findall(
                    r'''["'](https?:\\?/\\?/[^"'\s]+\.mp4[^"'\s]*)["']''', text)
                if mp4_raw:
                    s_url = mp4_raw[-1].replace("\\/", "/")
                    return {
                        "type": "mp4",
                        "stream_url": s_url,
                        "user_agent": ua,
                        "referer": url,
                    }
        except Exception as e:
            write_log(f"LiteUrlParser vk error: {e}")
        return None

    def parse_upzur(self, embed_url, referer=None):
        try:
            headers = {
                "User-Agent": get_current_user_agent(),
                "Referer": referer or "https://upzur.com/",
            }
            m_id = re.search(
                r"upzur\.com/(?:embed-|e/|d/)?([0-9a-zA-Z]{12})", embed_url)
            page_url = f"https://upzur.com/embed-{m_id.group(1)}.html" if m_id else embed_url
            resp = self.session.get(page_url, headers=headers, timeout=10)
            if resp.status_code != 200:
                return None
            data = resp.text

            def _unescape(text):
                return re.sub(
                    r"\\(?:x([0-9a-fA-F]{2})|u([0-9a-fA-F]{4}))",
                    lambda m: chr(int(m.group(1) or m.group(2), 16)) if int(
                        m.group(1) or m.group(2), 16) < 128 else m.group(0),
                    text,
                )

            html_text = data
            for item in re.finditer(r"""var\s+([\w$]+)\s*=\s*\[((?:\s*(?:"[^"]*"|'[^']*')\s*,?)+)\]""", data):
                chars = [
                    _unescape(c[1:-1]) for c in re.findall(r""""[^"]*"|'[^']*'""", item.group(2))]
                if re.search(r"%s\s*\.\s*reverse\s*\(\s*\)" % re.escape(item.group(1)), data):
                    chars.reverse()
                html_text += "\n" + "".join(chars)

            m = re.search(
                r"""<source[^>]+?src=['"](https?://[^'"]+?)['"]""", html_text)
            if not m:
                m = re.search(
                    r"""['"]?(?:file|src)['"]?\s*:\s*['"](https?://[^'"]+?\.(?:mp4|m3u8)[^'"]*?)['"]""", html_text)
            if m:
                stream_url = m.group(1).replace("&amp;", "&")
                return {
                    "type": "hls" if ".m3u8" in stream_url.lower() else "mp4",
                    "stream_url": stream_url,
                    "referer": "https://upzur.com/",
                    "user_agent": get_current_user_agent(),
                }
        except Exception as e:
            write_log(f"LiteUrlParser parse_upzur error: {e}")
        return None

    def parse_savefiles(self, url):
        try:
            m = re.search(r"/(?:e|f|d|v)/([a-zA-Z0-9]+)", url)
            if not m:
                return None
            file_code = m.group(1)
            ua = get_current_user_agent()
            r = self.session.post(
                "https://savefiles.com/dl",
                data={
                    "op": "embed",
                    "file_code": file_code,
                    "auto": "1",
                    "referer": "https://moviegate.one/",
                },
                headers={
                    "User-Agent": ua,
                    "Referer": url,
                },
                timeout=10,
            )
            if r.status_code == 200:
                html_text = r.text
                if "function(p,a,c,k,e" in html_text:
                    html_text = self.extract_packed(html_text)
                match = re.search(
                    r'''["']((?:https?:)?//[^"'\s]+\.(?:m3u8|mp4)[^"'\s]*)["']''', html_text)
                if match:
                    stream_url = match.group(1).replace("\\/", "/")
                    if stream_url.startswith("//"):
                        stream_url = "https:" + stream_url
                    if ".m3u8" in stream_url:
                        variants = self.get_direct_m3u8_playlist(
                            stream_url, headers={
                                "User-Agent": ua, "Referer": url}
                        )
                        if variants and variants[0].get("url"):
                            stream_url = variants[0]["url"]
                    return {
                        "type": "hls" if ".m3u8" in stream_url else "mp4",
                        "stream_url": stream_url,
                        "referer": url,
                        "user_agent": ua,
                    }
        except Exception as e:
            write_log(f"parse_savefiles error: {e}")
        return None

    def parse_firestream(self, url):
        try:
            m = re.search(r"/(?:e|v)/([a-zA-Z0-9_-]+)", url)
            if not m:
                return None
            slug = m.group(1)
            parsed = urllib.parse.urlparse(url)
            host = f"{parsed.scheme}://{parsed.netloc}/"
            embed_url = f"{host}e/{slug}"
            ua = get_current_user_agent()
            resp = self.session.get(
                embed_url,
                headers={"Referer": embed_url, "User-Agent": ua},
                timeout=10,
            )
            if resp.status_code != 200:
                return None
            bm = re.search(r'id=["\']token-blob["\'][^>]*>([^<]+)<', resp.text)
            if not bm:
                return None
            blob = bm.group(1).strip()
            api_url = f"{host}api/videos/{slug}/resolve"
            r2 = self.session.post(
                api_url,
                headers={
                    "Referer": embed_url,
                    "Origin": host[:-1],
                    "Content-Type": "application/json",
                    "User-Agent": ua,
                },
                json={"blob": blob},
                timeout=10,
            )
            if r2.status_code == 200:
                data = r2.json()
                signed = data.get("signedVideoUrl") or data.get(
                    "signedVideoSdUrl")
                if signed:
                    signed = urllib.parse.urljoin(host, signed)
                    return {
                        "type": "hls" if ".m3u8" in signed else "mp4",
                        "stream_url": signed,
                        "referer": host,
                        "user_agent": ua,
                    }
        except Exception as e:
            write_log(f"parse_firestream error: {e}")
        return None

    def parse_vidhls(self, url, referer=None):
        """Resolve vidhls.com FirePlayer embed (ported from E2iPlayer parserVIDHLS)."""
        try:
            ua = self.session.headers.get("User-Agent") or get_current_user_agent()
            hdrs = {"User-Agent": ua}
            ref = referer or self.session.headers.get("Referer")
            if ref:
                hdrs["Referer"] = ref
            resp = self.session.get(url, headers=hdrs, timeout=12)
            if resp.status_code != 200:
                return None
            m_fp = re.search(
                r"FirePlayer\(\s*vhash\s*,\s*(\{.*?\})\s*,\s*(?:false|true)\s*\)",
                resp.text,
                re.S,
            )
            if not m_fp:
                return None
            cfg = json.loads(m_fp.group(1))
            path = cfg.get("videoUrl") or ""
            hosts = (cfg.get("hostList") or {}).get(str(cfg.get("videoServer", ""))) or []
            cdn = hosts[0].split(" ")[0].strip() if hosts else ""
            if not path or not cdn:
                return None
            hls_url = f"https://{cdn}{path.replace('/cdn/hls/', '/cdn/down/')}"
            m3u8_hdrs = {
                "User-Agent": ua,
                "Referer": "https://vidhls.com/",
                "Origin": "https://vidhls.com",
            }
            variants = self.get_direct_m3u8_playlist(
                hls_url, headers=m3u8_hdrs, check_content=True
            )
            if variants and variants[0].get("url"):
                return {
                    "type": "hls",
                    "stream_url": variants[0]["url"],
                    "referer": "https://vidhls.com/",
                    "user_agent": ua,
                }
        except Exception as e:
            write_log(f"parse_vidhls error: {e}")
        return None

    def parse_hotcima(self, url, referer=None):
        """Resolve vids.hotcima.com embed pages (qfilm.tv)."""
        try:
            ua = self.session.headers.get("User-Agent") or get_current_user_agent()
            hdrs = {"User-Agent": ua}
            ref = referer or self.session.headers.get("Referer")
            if ref:
                hdrs["Referer"] = ref
            resp = self.session.get(url, headers=hdrs, timeout=12)
            if resp.status_code != 200:
                return None
            m = re.search(r'''(?:data-src|src)=["'](/v/[^"']+)["']''', resp.text)
            if not m:
                m = re.search(r'''(?:data-src|src)=["'](https?://[^"']+/v/[^"']+)["']''', resp.text)
            if m:
                parsed = urllib.parse.urlparse(url)
                origin = f"{parsed.scheme}://{parsed.netloc}"
                stream_url = urllib.parse.urljoin(origin, m.group(1))
                return {
                    "type": "mp4",
                    "stream_url": stream_url,
                    "referer": url,
                    "user_agent": ua,
                }
        except Exception as e:
            write_log(f"parse_hotcima error: {e}")
        return None

    def parse_71stream(self, url):
        try:
            url = url.replace("/download/", "/embed/")
            ua = self.session.headers.get("User-Agent") or get_current_user_agent()
            hdrs = {"Referer": self.session.headers.get("Referer") or url, "User-Agent": ua}
            r = self.session.get(url, headers=hdrs, timeout=10)
            if r.status_code == 403 and "Referer" in hdrs:
                hdrs.pop("Referer", None)
                r = self.session.get(url, headers=hdrs, timeout=10)
            if r.status_code == 200:
                stream_url = None
                m = re.search(r'data-page="([^"]+)"', r.text)
                if m:
                    data = json.loads(html.unescape(m.group(1)))
                    props = data.get("props", {})
                    stream_url = props.get("url")
                    if not stream_url:
                        qualities = props.get("qualities") or []
                        if qualities and isinstance(qualities, list):
                            stream_url = qualities[0].get("url")
                if not stream_url:
                    m2 = re.search(r'&quot;url&quot;:&quot;(https?:[^&]+?(?:&amp;[^&]+?)*)&quot;', r.text)
                    if m2:
                        stream_url = m2.group(1).replace("\\/", "/").replace("&amp;", "&")
                if not stream_url:
                    m3 = re.search(r'data-link=["\']([^"\']+)["\']', r.text)
                    if m3:
                        stream_url = html.unescape(m3.group(1))
                if stream_url:
                    return {
                        "type": "hls" if ".m3u8" in stream_url.lower() else "mp4",
                        "stream_url": stream_url,
                        "referer": url,
                        "user_agent": ua,
                    }
        except Exception as e:
            write_log(f"parse_71stream error: {e}")
        return None

    def parse_ult4vid(self, url):
        try:
            url = url.replace("/download/", "/embed/")
            ua = self.session.headers.get("User-Agent") or get_current_user_agent()
            hdrs = {"Referer": self.session.headers.get("Referer") or url, "User-Agent": ua}
            r = self.session.get(url, headers=hdrs, timeout=10)
            if r.status_code == 403 and "Referer" in hdrs:
                hdrs.pop("Referer", None)
                r = self.session.get(url, headers=hdrs, timeout=10)
            if r.status_code == 200:
                stream_url = None
                m = re.search(r'data-link="([^"]+)"', r.text)
                if not m:
                    m = re.search(r"data-link='([^']+)'", r.text)
                if m:
                    stream_url = html.unescape(m.group(1))
                if not stream_url:
                    m2 = re.search(r'&quot;url&quot;:&quot;(https?:[^&]+?(?:&amp;[^&]+?)*)&quot;', r.text)
                    if m2:
                        stream_url = m2.group(1).replace("\\/", "/").replace("&amp;", "&")
                if stream_url:
                    return {
                        "type": "hls" if ".m3u8" in stream_url.lower() else "mp4",
                        "stream_url": stream_url,
                        "referer": url,
                        "user_agent": ua,
                    }
        except Exception as e:
            write_log(f"parse_ult4vid error: {e}")
        return None

    def parse_mp4upload(self, url):
        try:
            embed_url = url
            if "embed-" not in embed_url:
                m_code = re.search(r"mp4upload\.com/([a-zA-Z0-9]+)", url)
                if m_code:
                    embed_url = f"https://www.mp4upload.com/embed-{m_code.group(1)}.html"
            ua = get_current_user_agent()
            r = self.session.get(
                embed_url,
                headers={"Referer": embed_url, "User-Agent": ua},
                timeout=10,
            )
            if r.status_code == 200:
                m = re.search(
                    r'src:\s*["\'](https?://[^"\']+\.mp4[^"\']*)["\']', r.text)
                if m:
                    return {
                        "type": "mp4",
                        "stream_url": m.group(1),
                        "referer": embed_url,
                        "user_agent": ua,
                    }
                m2 = re.search(r'<video[^>]+src=["\']([^"\']+)["\']', r.text)
                if m2:
                    return {
                        "type": "mp4",
                        "stream_url": m2.group(1),
                        "referer": embed_url,
                        "user_agent": ua,
                    }
        except Exception as e:
            write_log(f"LiteUrlParser mp4upload error: {e}")
        return None

    def parse_govid(self, url, referer=None):
        try:
            ua = get_current_user_agent()
            ref = referer or self.session.headers.get(
                "Referer") or "https://egydead.boutique/"
            headers = {"User-Agent": ua, "Referer": ref}

            if "/play/" in url:
                r = self.session.get(url, headers=headers, timeout=10)
                m = re.search(r'''<iframe[^>]+src=["']([^"']+)["']''', r.text)
                if m:
                    iframe_url = urllib.parse.urljoin(url, m.group(1))
                    iframe_domain = urllib.parse.urlparse(
                        iframe_url).netloc.lower()
                    if "govid." not in iframe_domain:
                        write_log(
                            f"LiteUrlParser govid delegates to hoster: {iframe_url}")
                        return self.resolve(iframe_url, referer=r.url)
                    url = iframe_url
                    headers["Referer"] = r.url

            if "/e/" in url:
                r = self.session.get(url, headers=headers, timeout=10)
                hex_matches = re.findall(
                    r'''(?:const|var|let)\s+\w+\s*=\s*["']([0-9a-fA-F]{30,})["']''', r.text)
                for hx in hex_matches:
                    try:
                        dec = bytes.fromhex(hx).decode(
                            "utf-8", errors="ignore")
                        if ".m3u8" in dec or "http" in dec:
                            write_log(
                                f"LiteUrlParser govid decoded stream URL: {dec}")
                            return {
                                "type": "hls" if ".m3u8" in dec else "mp4",
                                "stream_url": dec,
                                "referer": "https://govid.live/",
                                "user_agent": ua,
                            }
                    except Exception:
                        pass
                m3u8 = re.search(
                    r'''["'](https?://[^"']+\.m3u8[^"']*)["']''', r.text)
                if m3u8:
                    stream_url = m3u8.group(1)
                    write_log(
                        f"LiteUrlParser govid regex stream URL: {stream_url}")
                    return {
                        "type": "hls",
                        "stream_url": stream_url,
                        "referer": "https://govid.live/",
                        "user_agent": ua,
                    }
        except Exception as e:
            write_log(f"LiteUrlParser govid error: {e}")
        return None

    def parse_megamax(self, url, referer=None):
        try:
            url = str(url).replace("/download/",
                                   "/iframe/").replace("/d/", "/e/")
            if url.startswith("//"):
                url = "https:" + url
            ref = referer or self.session.headers.get(
                "Referer") or "https://tv10.egydead.live/"
            headers = {
                "User-Agent": get_current_user_agent(),
                "Referer": ref,
            }
            r = self.session.get(url, headers=headers, timeout=10)
            if r.status_code != 200:
                r = self.session.get(
                    url, headers={"User-Agent": get_current_user_agent()}, timeout=10)
                if r.status_code != 200:
                    return None
            page = r.text.replace("&quot;", '"').replace("\\/", "/")
            m_ver = re.search(r'"version"\s*:\s*"([^"]+)"', page)
            version = m_ver.group(1) if m_ver else None
            m_comp = re.search(r'"component"\s*:\s*"([^"]+)"', page)
            component = m_comp.group(1) if m_comp else "files/mirror/video"
            if not version:
                return None

            inertia_headers = {
                "User-Agent": get_current_user_agent(),
                "Referer": url,
                "X-Inertia": "true",
                "X-Inertia-Version": version,
                "X-Inertia-Partial-Component": component,
                "X-Inertia-Partial-Data": "streams",
                "X-Requested-With": "XMLHttpRequest",
                "Accept": "text/html, application/xhtml+xml",
            }
            r2 = self.session.get(url, headers=inertia_headers, timeout=10)
            if r2.status_code != 200:
                return None
            data = r2.json()
            streams = data.get("props", {}).get("streams", {}).get("data", [])
            if not isinstance(streams, list):
                return None
            for res_group in streams:
                for mirror in res_group.get("mirrors", []):
                    link = mirror.get("link", "")
                    if link.startswith("//"):
                        link = "https:" + link
                    if not link.startswith("http"):
                        continue
                    if any(h in link for h in ("megamax", "share4max", "megatuktuk", "q7v3k8m2p1")):
                        continue
                    try:
                        resolved = self.resolve(link, referer=url)
                        if resolved:
                            return resolved
                    except Exception:
                        continue
        except Exception as e:
            write_log(f"LiteUrlParser megamax error: {e}")
        return None

    def parse_voe(self, url):
        """Standalone VOE parser (voe.sx and rotating mirror domains)."""
        def voe_decode(ct, lut=None):
            txt = "".join(chr((ord(i) - 52) % 26 + 65) if 65 <= ord(i) <= 90 else chr(
                (ord(i) - 84) % 26 + 97) if 97 <= ord(i) <= 122 else i for i in ct)
            if not lut:
                lut = [r"#&", r"%\?", r"\*~", r"~@", r"\^\^", r"!!", r"@\$"]
            for pattern in lut:
                txt = re.sub(pattern, "_", txt)
            txt = "".join(txt.split("_"))

            def fix_b64_padding(s):
                return s + "=" * (-len(s) % 4)

            try:
                step1 = base64.b64decode(
                    fix_b64_padding(txt)).decode('utf-8', 'ignore')
                step2 = "".join(chr(ord(c) - 3) for c in step1)
                final = base64.b64decode(fix_b64_padding(
                    step2[::-1])).decode('utf-8', 'ignore')
                return json.loads(final)
            except Exception as e:
                write_log(f"LiteUrlParser VOE decode error: {e}")
                return None

        try:
            ua = get_current_user_agent()
            headers = {"User-Agent": ua, "Accept-Language": "en-US,en;q=0.5"}
            resp = self.session.get(url, headers=headers, timeout=12)
            if resp.status_code != 200:
                m_code = re.search(r"//[^/]+/(?:e/)?([0-9A-Za-z]+)", url)
                if m_code and "//voe.sx/" not in url:
                    url = f"https://voe.sx/e/{m_code.group(1)}"
                    resp = self.session.get(url, headers=headers, timeout=12)
                    if resp.status_code != 200:
                        return None
            data = resp.text
            page_url = resp.url

            # Handle JS redirects (up to 5 hops)
            for _ in range(5):
                m_redir = re.search(
                    r'''window\.location\.href\s*=\s*['"]([^'"]+)['"]''', data)
                if not m_redir:
                    break
                page_url = urllib.parse.urljoin(page_url, m_redir.group(1))
                resp = self.session.get(page_url, headers=headers, timeout=12)
                data = resp.text

            # Check direct HLS in page
            m_hls = re.search(
                r'''['"]?hls['"]?\s*:\s*['"]([^'"]+)['"]''', data)
            if m_hls:
                try:
                    hls_url = base64.b64decode(
                        m_hls.group(1)).decode('utf-8', 'ignore')
                    if hls_url.startswith("//"):
                        hls_url = "https:" + hls_url
                    variants = self.get_direct_m3u8_playlist(
                        hls_url, headers={
                            "User-Agent": ua, "Referer": page_url, "Origin": page_url.rsplit("/", 1)[0]}
                    )
                    stream_url = variants[0]["url"] if variants and variants[0].get(
                        "url") else hls_url
                    return {"type": "hls", "stream_url": stream_url, "referer": page_url, "user_agent": ua}
                except Exception as e:
                    write_log(f"VOE direct hls decode err: {e}")

            # Check custom LUT in player script
            lut = None
            m_script = re.search(
                r'''json">\["[^"]+"\]</script>\s*<script\s*src="([^"]+)''', data)
            if m_script:
                s_url = urllib.parse.urljoin(page_url, m_script.group(1))
                r_s = self.session.get(s_url, headers=headers, timeout=10)
                m_tab = re.search(r'''(\[(?:'\W{2}'[,\]]){1,9})''', r_s.text)
                if m_tab:
                    lut = [re.escape(x)
                           for x in m_tab.group(1)[2:-2].split("','")]

            # Look for encoded payload
            m_payload = re.search(r'application/json">\["([^"]+)"\]', data)
            if not m_payload:
                m_payload = re.search(r'\w+="([^"]+)";function', data)

            if m_payload:
                payload = m_payload.group(1)
                res = voe_decode(payload, lut)
                if not res and lut:
                    res = voe_decode(payload)
                if isinstance(res, dict):
                    source = res.get("source") or res.get(
                        "file") or res.get("direct_access_url")
                    if source:
                        if ".m3u8" in source:
                            variants = self.get_direct_m3u8_playlist(
                                source, headers={
                                    "User-Agent": ua, "Referer": page_url, "Origin": page_url.rsplit("/", 1)[0]}
                            )
                            stream_url = variants[0]["url"] if variants and variants[0].get(
                                "url") else source
                            return {"type": "hls", "stream_url": stream_url, "referer": page_url, "user_agent": ua}
                        return {"type": "mp4", "stream_url": source, "referer": page_url, "user_agent": ua}
        except Exception as e:
            write_log(f"LiteUrlParser parse_voe error: {e}")
        return None

    def parse_vidara(self, url):
        """Vidara / Streamup / Gaqghe / Dstyladsg parser via /api/stream endpoint."""
        try:
            ua = get_current_user_agent()
            parsed = urllib.parse.urlparse(url)
            host_root = f"{parsed.scheme}://{parsed.netloc}/"
            origin = f"{parsed.scheme}://{parsed.netloc}"

            m_code = re.search(r"/(?:e/|v/)?([A-Za-z0-9]+)", parsed.path)
            if not m_code:
                return None
            filecode = m_code.group(1)

            api_url = urllib.parse.urljoin(host_root, "api/stream")
            headers = {
                "User-Agent": ua,
                "Referer": url,
                "Origin": origin,
                "Content-Type": "application/json",
                "Accept": "application/json, text/plain, */*",
                "Connection": "close",
            }
            resp = None
            for attempt in range(2):
                try:
                    s = self.session if attempt == 0 else requests.Session()
                    resp = s.post(
                        api_url,
                        json={"filecode": filecode, "device": "web"},
                        headers=headers,
                        timeout=12
                    )
                    if resp is not None and resp.status_code == 200:
                        break
                except Exception as req_err:
                    write_log(
                        f"LiteUrlParser parse_vidara attempt {attempt + 1} error: {req_err}")
                    if attempt == 1:
                        resp = None

            if resp is not None and resp.status_code == 200:
                try:
                    data = resp.json()
                except Exception:
                    data = {}
                stream_url = data.get("streaming_url")
                if stream_url:
                    stream_url = stream_url.strip()
                    if ".m3u8" in stream_url:
                        variants = self.get_direct_m3u8_playlist(
                            stream_url, headers={
                                "User-Agent": ua, "Referer": host_root, "Origin": origin}
                        )
                        stream_url = variants[0]["url"] if variants and variants[0].get(
                            "url") else stream_url
                        return {"type": "hls", "stream_url": stream_url, "referer": host_root, "user_agent": ua}
                    return {"type": "mp4", "stream_url": stream_url, "referer": host_root, "user_agent": ua}

            # If /api/stream didn't give a stream directly, check if the page embeds another mirror or JWPlayer source
            r = None
            for attempt in range(2):
                try:
                    s = self.session if attempt == 0 else requests.Session()
                    r = s.get(url, headers={
                        "User-Agent": ua, "Referer": self.session.headers.get("Referer") or host_root,
                        "Connection": "close"}, timeout=10)
                    if r is not None and r.status_code == 200:
                        break
                except Exception:
                    pass

            if r is not None and r.status_code == 200:
                m_jw = re.search(
                    r'''sources\s*:\s*\[\s*\{\s*file\s*:\s*["']([^"']+)["']''', r.text)
                if m_jw:
                    stream_url = m_jw.group(1).strip()
                    if ".m3u8" in stream_url:
                        return {"type": "hls", "stream_url": stream_url, "referer": host_root, "user_agent": ua}
                    return {"type": "mp4", "stream_url": stream_url, "referer": host_root, "user_agent": ua}
                m_ifr = re.search(
                    r'''<iframe[^>]+src=["']([^"']+)["']''', r.text)
                if m_ifr:
                    sub_embed = urllib.parse.urljoin(url, m_ifr.group(1))
                    if sub_embed != url:
                        return self.resolve(sub_embed, referer=r.url)
        except Exception as e:
            write_log(f"LiteUrlParser parse_vidara error: {e}")
        return None

    def parse_vinovo(self, url):
        """Vinovo / Vinvo parser (/api/file/url/<filecode>)."""
        try:
            ua = get_current_user_agent()
            page_url = re.sub(r"/(?:d|v|f)/", "/e/",
                              url.split("?")[0], count=1)
            ref = urllib.parse.urljoin(page_url, "/")
            headers = {
                "User-Agent": ua,
                "Referer": ref,
            }
            r = self.session.get(page_url, headers=headers,
                                 timeout=10, allow_redirects=True)
            if r.status_code != 200:
                return None
            final_page_url = r.url
            data = r.text

            token_m = re.search(r'name="token"\s*content="([^"]+)', data)
            base_m = re.search(r'data-base="([^"]+)', data)
            code_m = re.search(r'name="file_code"\s*content="([^"]+)', data) or re.search(
                r'file_code"\s*(?:content)?="([^"]+)', data
            )

            if not (token_m and base_m and code_m):
                return None

            rurl = urllib.parse.urljoin(final_page_url, "/")
            api_url = f"{rurl}api/file/url/{code_m.group(1)}"
            api_headers = {
                "User-Agent": ua,
                "Origin": rurl.rstrip("/"),
                "Referer": final_page_url,
                "X-Requested-With": "XMLHttpRequest",
                "Accept": "application/json, text/javascript, */*; q=0.01",
            }
            api_resp = self.session.post(
                api_url,
                data={"token": token_m.group(1), "recaptcha": ""},
                headers=api_headers,
                timeout=10,
            )
            if api_resp.status_code == 200:
                j = api_resp.json()
                if j.get("status") == "ok" and j.get("token"):
                    stream_url = f"{base_m.group(1).rstrip('/')}/stream/{j['token']}"
                    return {
                        "type": "mp4",
                        "stream_url": stream_url,
                        "referer": final_page_url,
                        "user_agent": ua,
                    }
        except Exception as e:
            write_log(f"LiteUrlParser parse_vinovo error: {e}")
        return None

    def parse_sbs(self, url):
        """UPN / RPMPlay / STRP2P player parser (AES-128-CBC decrypted API)."""
        try:
            from binascii import unhexlify
            ua = get_current_user_agent()
            parsed = urllib.parse.urlparse(url)
            host_root = f"{parsed.scheme}://{parsed.netloc}/"
            origin = f"{parsed.scheme}://{parsed.netloc}"

            video_id = ""
            if "#" in url:
                video_id = url.split("#", 1)[1].split("&", 1)[0]
            elif "id=" in url:
                qs = urllib.parse.parse_qs(parsed.query)
                video_id = qs.get("id", [""])[0]
            if not video_id:
                m = re.search(r"/([A-Za-z0-9_\-]+)$", parsed.path)
                if m:
                    video_id = m.group(1)

            if not video_id:
                return None

            api_url = f"{host_root}api/v1/video?id={video_id}&w=1920&h=1080&r={parsed.netloc}"
            resp = self.session.get(
                api_url,
                headers={"User-Agent": ua, "Referer": url, "Origin": origin},
                timeout=12
            )
            if resp.status_code == 200:
                raw_hex = resp.text.strip()
                if re.match(r"^[0-9a-fA-F]+$", raw_hex):
                    key = b"kiemtienmua911ca"
                    iv = b"1234567890oiuytr"
                    decrypted_text = None
                    if AES is not None:
                        cipher = AES.new(key, AES.MODE_CBC, iv)
                        dec = cipher.decrypt(unhexlify(raw_hex))
                        pad = dec[-1] if isinstance(dec[-1],
                                                    int) else ord(dec[-1])
                        if 1 <= pad <= 16:
                            dec = dec[:-pad]
                        decrypted_text = dec.decode("utf-8", "ignore")

                    if decrypted_text:
                        data = json.loads(decrypted_text)
                        hls = data.get("source") or data.get("cfNative")
                        if hls:
                            variants = self.get_direct_m3u8_playlist(
                                hls, headers={
                                    "User-Agent": ua, "Referer": host_root, "Origin": origin}
                            )
                            stream_url = variants[0]["url"] if variants and variants[0].get(
                                "url") else hls
                            return {"type": "hls", "stream_url": stream_url, "referer": host_root, "user_agent": ua}
        except Exception as e:
            write_log(f"LiteUrlParser parse_sbs error: {e}")
        return None

    def parse_ukrcdn(self, url, referer=None):
        """Parse ukrcdn.club / ukrcdn.xyz embeds."""
        ua = self.session.headers.get("User-Agent") or get_current_user_agent()
        hdrs = {"User-Agent": ua, "Referer": referer or "https://aa.3ick.net/"}
        try:
            r = self.session.get(url, headers=hdrs, timeout=10)
            if r.status_code != 200:
                return None
            m = re.search(r'fetch\(["\']([^"\']+/playback\?[^"\']+)["\']', r.text)
            if not m:
                m = re.search(
                    r'["\'](https?://[^"\']+/api/videos/[^"\']+/playback\?[^"\']+)["\']', r.text)
            if m:
                api_url = m.group(1).replace(r"\/", "/")
                ra = self.session.get(api_url, headers={
                    "User-Agent": ua,
                    "Referer": url,
                    "Accept": "application/json"
                }, timeout=10)
                if ra.status_code == 200:
                    data = ra.json()
                    stream_url = data.get("url")
                    if stream_url:
                        return {
                            "type": "hls",
                            "stream_url": stream_url,
                            "referer": "https://ukrcdn.club/",
                            "user_agent": ua,
                        }
        except Exception as e:
            write_log(f"LiteUrlParser parse_ukrcdn error: {e}")
        return None

    def _try_iptv_urlparser(self, embed_url):
        """Delegate to IPTVPlayer urlparser if installed on the system."""
        if self.iptv_parser is None:
            return None
        try:
            write_log(
                f"LiteUrlParser attempting IPTVPlayer urlparser for: {embed_url}")
            target = embed_url
            if iptv_strwithmeta is not None:
                parent_ref = self.session.headers.get("Referer", "")
                if parent_ref:
                    target = iptv_strwithmeta(
                        embed_url, {"Referer": parent_ref})
            links = self.iptv_parser.getVideoLinkExt(target)
            if links and isinstance(links, (list, tuple)) and len(links) > 0:
                first_link = links[0]
                u = first_link.get("url")
                if u:
                    s_url = str(u)
                    meta = getattr(u, "meta", {}) if hasattr(u, "meta") else {}
                    ref = (
                        first_link.get("referer")
                        or meta.get("Referer")
                        or meta.get("referer")
                        or embed_url
                    )
                    ua = (
                        first_link.get("user_agent")
                        or meta.get("User-Agent")
                        or meta.get("user-agent")
                        or get_current_user_agent()
                    )
                    write_log(
                        f"LiteUrlParser: IPTVPlayer urlparser succeeded: {embed_url} -> {s_url}")
                    return {
                        "type": "hls" if ".m3u8" in s_url.lower() else "mp4",
                        "stream_url": s_url,
                        "referer": ref,
                        "user_agent": ua,
                    }
        except Exception as e:
            write_log(
                f"LiteUrlParser: IPTVPlayer urlparser attempt failed for {embed_url}: {e}")
        return None

    def resolve(self, embed_url, referer=None):
        if not embed_url:
            return None
        if referer:
            self.session.headers["Referer"] = referer

        write_log(f"LiteUrlParser attempting to resolve: {embed_url}")
        res = self._do_resolve(embed_url)
        if res:
            resolved_url = res.get(
                "stream_url", res) if isinstance(res, dict) else res
            write_log(
                f"LiteUrlParser successfully resolved: {embed_url} -> {resolved_url}")
        else:
            write_log(
                f"LiteUrlParser resolution FAILED (unsupported or broken): {embed_url}")
        return res

    def _do_resolve(self, embed_url):
        parsed = urllib.parse.urlparse(embed_url)
        domain = parsed.netloc.lower()
        host_only = re.sub(r"^www\.", "", domain)

        # Check for wrapped egybests URLs (watch or download)
        if "egybests" in domain and ("watch" in parsed.path or "download" in parsed.path):
            qs = urllib.parse.parse_qs(parsed.query)
            if "url" in qs:
                try:
                    decoded_url = base64.b64decode(
                        urllib.parse.unquote(qs["url"][0])).decode("utf-8")
                    return self.resolve(decoded_url)
                except Exception:
                    pass

        # Already a direct stream file
        if any(embed_url.lower().endswith(ext) or ext + "?" in embed_url.lower() for ext in (".m3u8", ".mp4", ".mkv")):
            return {
                "type": "hls" if ".m3u8" in embed_url.lower() else "mp4",
                "stream_url": embed_url,
                "referer": embed_url,
                "user_agent": get_current_user_agent(),
            }

        if "esheeq" in domain and "emb=true" in embed_url:
            try:
                response = self.session.get(
                    embed_url, headers={"Referer": "https://esheeq.study/"}, timeout=10)
                m = re.search(
                    r'''<iframe[^>]+src=["']([^"']+)["']''', response.text)
                if m:
                    return self.resolve(m.group(1))
            except Exception:
                pass

        if "forafile" in domain:
            return self.parse_forafile(embed_url)

        # 1. Native LiteUrlParser handlers first (with full Byse / StreamWish / FileLions support)
        res = None
        if any(k in domain for k in ("shadwo.pro", "anaplayer.online")) or "albaplayer" in parsed.path:
            res = self.parse_albaplayer(
                embed_url, referer=self.session.headers.get("Referer"))
        elif any(k in domain for k in ("vk.ru", "vk.com", "vkvideo.ru")):
            res = self.parse_vk(
                embed_url, referer=self.session.headers.get("Referer"))
        elif any(b in domain for b in BYSE_DOMAINS):
            res = self.parserBYSE(embed_url)
        elif "pixeldrain" in domain:
            res = self.parse_pixeldrain(embed_url)
        elif "mediafire" in domain:
            res = self.parse_mediafire(embed_url)
        elif "savefiles" in domain or "streamhls.to" in domain:
            res = self.parse_savefiles(embed_url)
        elif "firestream" in domain or "firefreestream" in domain:
            res = self.parse_firestream(embed_url)
        elif "vidhls" in domain:
            res = self.parse_vidhls(
                embed_url, referer=self.session.headers.get("Referer"))
        elif "hotcima" in domain:
            res = self.parse_hotcima(
                embed_url, referer=self.session.headers.get("Referer"))
        elif any(host in domain for host in ("dood", "playmogo", "ds2play", "do0od", "d0o0d", "d0000d", "doodstream", "dsvplay", "vide0", "vvide0", "d000", "my3cloud")):
            res = self.parse_doodstream(embed_url)
        elif any(host in domain for host in ("mixdrop", "mxdrop", "m1xdrop", "mixdrp", "mixdroop")):
            res = self.parse_mixdrop(embed_url)
        elif any(host in domain for host in ("streamtape", "streamta.pe", "streamadblock", "shavetape", "tapeblocker", "strtape")):
            res = self.parse_streamtape(embed_url)
        elif "vidmoly" in domain or "ashortl.ink" in domain:
            res = self.parse_vidmoly(embed_url)
        elif any(host in domain for host in ("71stream", "71stream.one")):
            res = self.parse_71stream(embed_url)
        elif any(host in domain for host in ("ult4vid", "ultra4vid", "playbob")):
            res = self.parse_ult4vid(embed_url)
        elif "mp4upload" in domain:
            res = self.parse_mp4upload(embed_url)
        elif "govid." in domain or "govid.live" in domain:
            res = self.parse_govid(
                embed_url, referer=self.session.headers.get("Referer"))
        elif any(h in domain for h in ("megamax", "share4max", "megatuktuk", "q7v3k8m2p1")) or "/iframe/" in parsed.path:
            res = self.parse_megamax(
                embed_url, referer=self.session.headers.get("Referer"))
        elif any(
            host in domain
            for host in (
                "voe.", "voe-", "derricknationtop", "stephaniegroundnut", "reputationsicklepetty",
                "launchingcarrollmoot", "tubeload", "robertandrews", "jordanclarkson",
                "donaldstephenson", "eunicegoodman", "alexandrarowley", "kennethwilliams",
                "richardfoster", "davidjones", "cynthiawheeler", "elizabethwright",
                "williamgarcia", "charlesclark", "jameswilson", "marydavis", "johnsmith",
                "patricialewis", "christopherjohnson", "jenniferbrown", "danielmiller",
                "lindawilliams", "matthewjones", "barbaradavis", "anthonyrodriguez",
                "susanjackson"
            )
        ) or "/voe" in parsed.path:
            res = self.parse_voe(embed_url)
        elif any(
            host in domain
            for host in (
                "vidara", "streamup", "strmup", "gaqghe", "gbadosadl", "iosbgaigo",
                "gbsagbo", "dstyladsg", "agbsb", "bufsao", "fiuosba", "isbfga",
                "ougbas", "sufbgao", "thebesthosterv", "vfaststream", "viderea",
                "vidvara", "vidwara", "viewdara", "ykfrtza"
            )
        ):
            res = self.parse_vidara(embed_url)
        elif any(host in domain for host in ("vinovo", "vinvo")):
            res = self.parse_vinovo(embed_url)
        elif any(host in domain for host in ("upns.", "upnshare", "rpmplay", "strp2p", "embedplay")):
            res = self.parse_sbs(embed_url)
        elif "ok.ru" in domain or "odnoklassniki.ru" in domain:
            res = self.parse_okru(embed_url)
        elif "abyss" in domain or "short.icu" in domain or "hydrax" in domain:
            res = self.parse_abyss(embed_url)
        elif "ukrcdn" in domain:
            res = self.parse_ukrcdn(
                embed_url, referer=self.session.headers.get("Referer"))
        elif "upzur" in domain:
            res = self.parse_upzur(
                embed_url, referer=self.session.headers.get("Referer"))
        elif (
            host_only in STREAMWISH_DOMAINS
            or host_only in FILELIONS_DEAD_DOMAINS
            or any(
                host in domain
                for host in (
                    "1vid", "liiivideo", "mp4plus", "vidspeed", "anafast", "vidoba", "uqload",
                    "vdesk", "cdnplus", "luluvdo", "lulustream", "lulust", "luplaylu", "lplaygo", "lulu", "minochinos",
                    "earnvids", "vidhide", "fastvid", "filelions", "streamwish", "callistanise",
                    "hgplaycdn", "hglamioz", "hanerix", "audinifer", "vibuxer",
                    "stmruby", "streamruby", "rubyvidhub", "rubystm", "lolololu", "lololu",
                    "okhd", "film77", "morencius", "vidtube", "updown", "okstream",
                )
            )
        ):
            res = self.parse_jwplayer(embed_url)

        if not res:
            res = self.parse_jwplayer(embed_url)

        if res:
            return res

        # 2. Fallback to IPTVPlayer urlparser engine for any other hosters (voe.sx, upn.one, veev, etc.)
        return self._try_iptv_urlparser(embed_url)
