# -*- coding: utf-8 -*-
import os
import re

try:
    from enigma import getDesktop  # type: ignore
except ImportError:
    def getDesktop(n):
        return None

_DETECTED_DISTRO = None
SCALE_FACTOR = 4.0 / 3.0


def get_desktop_resolution():
    try:
        desk = getDesktop(0)
        if desk:
            sz = desk.size()
            return (sz.width(), sz.height())
    except Exception:
        pass
    return (1920, 1080)


def is_wqhd():
    try:
        try:
            from .config import config
        except (ImportError, ValueError):
            from config import config
        mode = getattr(config.plugins.mystreamer, "resolution_mode", None)
        if not mode:
            mode = getattr(config.plugins.mystreamer,
                           "player_resolution", None)
        if mode:
            if mode.value == "wqhd":
                return True
            elif mode.value == "fhd":
                return False
    except Exception:
        pass
    w, _ = get_desktop_resolution()
    return w >= 2560


def get_scale_factor():
    return SCALE_FACTOR if is_wqhd() else 1.0


def scale_coord(val):
    return int(round(val * get_scale_factor()))


def get_image_distro():
    global _DETECTED_DISTRO
    if _DETECTED_DISTRO is not None:
        return _DETECTED_DISTRO

    distro = ""
    # 1. BoxInfo
    try:
        from Components.SystemInfo import BoxInfo
        for key in ("displaydistro", "distro", "image", "imagedistro"):
            val = BoxInfo.getItem(key)
            if val:
                distro = str(val).strip().lower()
                break
    except Exception:
        pass

    # 2. Components.About
    if not distro:
        try:
            from Components.About import about
            for fn in ("getImageDistro", "getImageTypeString"):
                if hasattr(about, fn):
                    val = getattr(about, fn)()
                    if val:
                        distro = str(val).strip().lower()
                        break
        except Exception:
            pass

    # 3. /etc/issue
    if not distro and os.path.exists("/etc/issue"):
        try:
            with open("/etc/issue", "r") as f:
                content = f.read().lower()
                for d in ("openbh", "openvix", "blackhole", "openatv", "egami", "openpli", "pure2", "openhdf", "teamblue", "openspa"):
                    if d in content:
                        distro = d
                        break
        except Exception:
            pass

    # 4. /etc/image-version
    if not distro and os.path.exists("/etc/image-version"):
        try:
            with open("/etc/image-version", "r") as f:
                for line in f:
                    line_lower = line.lower()
                    if line_lower.startswith("distro=") or line_lower.startswith("image="):
                        distro = line.split("=", 1)[1].strip().lower()
                        break
        except Exception:
            pass

    # 5. /etc/os-release
    if not distro and os.path.exists("/etc/os-release"):
        try:
            with open("/etc/os-release", "r") as f:
                for line in f:
                    line_lower = line.lower()
                    if line_lower.startswith("id=") or line_lower.startswith("name="):
                        distro = line.split(
                            "=", 1)[1].strip().strip('"').lower()
                        break
        except Exception:
            pass

    if not distro:
        distro = "openatv"

    _DETECTED_DISTRO = distro
    return _DETECTED_DISTRO


def get_scrollbar_attributes(is_wqhd_mode=None, color=None):
    if is_wqhd_mode is None:
        is_wqhd_mode = is_wqhd()
    if color is None:
        try:
            from .ui import get_glow_hex
            color = get_glow_hex()
        except Exception:
            color = "#E50914"
    width = 14 if is_wqhd_mode else 10
    radius = 7 if is_wqhd_mode else 5
    border_color = color
    bg_color = "#1A222C"
    border_width = 1

    distro = get_image_distro()
    is_vix_or_bh = any(x in distro for x in (
        "openvix", "vix", "openbh", "blackhole"))

    has_radius = False
    has_fg_color = False
    has_slider_fg = False
    has_bg_color = False
    has_border_color = False
    has_slider_border = False
    has_border_w = False
    has_slider_border_w = False
    ap = None

    try:
        import skin
        ap = getattr(skin, "AttributeParser", None)
        if ap:
            has_radius = hasattr(ap, "scrollbarRadius")
            has_fg_color = hasattr(ap, "scrollbarForegroundColor")
            has_slider_fg = hasattr(ap, "scrollbarSliderForegroundColor")
            has_bg_color = hasattr(ap, "scrollbarBackgroundColor")
            has_border_color = hasattr(ap, "scrollbarBorderColor")
            has_slider_border = hasattr(ap, "scrollbarSliderBorderColor")
            has_border_w = hasattr(ap, "scrollbarBorderWidth")
            has_slider_border_w = hasattr(ap, "scrollbarSliderBorderWidth")
    except Exception:
        pass

    if is_vix_or_bh or (ap and not has_radius and has_slider_fg):
        return (
            'scrollbarMode="showOnDemand" '
            f'scrollbarWidth="{width}" '
            f'scrollbarSliderForegroundColor="{color}" '
            f'scrollbarSliderBorderColor="{border_color}" '
            f'scrollbarSliderBorderWidth="{border_width}"'
        )

    attrs = [
        'scrollbarMode="showOnDemand"',
        f'scrollbarWidth="{width}"',
    ]
    if has_radius or ap is None:
        attrs.append(f'scrollbarRadius="{radius}"')
    if has_fg_color or ap is None:
        attrs.append(f'scrollbarForegroundColor="{color}"')
    elif has_slider_fg:
        attrs.append(f'scrollbarSliderForegroundColor="{color}"')
    if has_bg_color or ap is None:
        attrs.append(f'scrollbarBackgroundColor="{bg_color}"')
    if has_border_color or ap is None:
        attrs.append(f'scrollbarBorderColor="{border_color}"')
    elif has_slider_border:
        attrs.append(f'scrollbarSliderBorderColor="{border_color}"')
    if has_border_w or ap is None:
        attrs.append(f'scrollbarBorderWidth="{border_width}"')
    elif has_slider_border_w:
        attrs.append(f'scrollbarSliderBorderWidth="{border_width}"')

    return " ".join(attrs)


def scale_val(val_str, factor=SCALE_FACTOR):
    try:
        val = float(val_str)
        return str(int(round(val * factor)))
    except ValueError:
        return val_str


def scale_comma_values(val_str, factor=SCALE_FACTOR):
    parts = val_str.split(",")
    res = []
    for p in parts:
        p_strip = p.strip()
        if p_strip.lstrip("-").isdigit():
            res.append(str(int(round(int(p_strip) * factor))))
        else:
            res.append(p_strip)
    return ",".join(res)


def scale_font_spec(font_str, factor=SCALE_FACTOR):
    parts = font_str.split(";")
    if len(parts) >= 2:
        new_parts = [parts[0]]
        for part in parts[1:]:
            p_strip = part.strip()
            if p_strip.isdigit():
                val = int(p_strip)
                scaled_val = int(round(val * factor))
                new_parts.append((" " if part.startswith(" ")
                                 else "") + str(scaled_val))
            else:
                new_parts.append(part)
        return ";".join(new_parts)
    return font_str


def convert_xml_to_wqhd(xml_content, factor=SCALE_FACTOR):
    if not xml_content:
        return ""

    # 1. Comma-separated coordinates and dimensions (position, size, offset, etc.)
    comma_attrs = [
        "position",
        "size",
        "offset",
        "padding",
        "textPadding",
        "textOffset",
        "itemSpacing",
    ]
    for attr in comma_attrs:
        pattern = re.compile(r"\b(" + attr + r')=(["\'])([^"\']+)\2')

        def repl_comma(m):
            attr_name = m.group(1)
            quote = m.group(2)
            val = m.group(3)
            return f"{attr_name}={quote}{scale_comma_values(val, factor)}{quote}"

        xml_content = pattern.sub(repl_comma, xml_content)

    # 2. Resolution declarations in headers
    xml_content = re.sub(r'\bxres=["\']1920["\']', 'xres="2560"', xml_content)
    xml_content = re.sub(r'\byres=["\']1080["\']', 'yres="1440"', xml_content)
    xml_content = re.sub(
        r'\bresolution=["\']1920,\s*1080["\']', 'resolution="2560,1440"', xml_content
    )

    # 3. Font attributes
    font_pattern = re.compile(
        r'\b([a-zA-Z0-9_]*[Ff]ont\d*|fonts)=(["\'])([^"\']+)\2')

    def repl_font(m):
        attr_name = m.group(1)
        quote = m.group(2)
        val = m.group(3)
        if "," in val and ";" in val:
            scaled = ",".join(scale_font_spec(f, factor)
                              for f in val.split(","))
        else:
            scaled = scale_font_spec(val, factor)
        return f"{attr_name}={quote}{scaled}{quote}"

    xml_content = font_pattern.sub(repl_font, xml_content)

    # 4. Single numeric dimensions
    single_num_attrs = [
        "cornerRadius",
        "itemCornerRadius",
        "itemCornerRadiusSelected",
        "scrollbarRadius",
        "height",
        "itemHeight",
        "scrollbarWidth",
        "scrollbarBorderWidth",
    ]
    for attr in single_num_attrs:
        pattern = re.compile(r"\b(" + attr + r')=(["\'])(\d+)\2')

        def repl_single(m):
            attr_name = m.group(1)
            quote = m.group(2)
            val = m.group(3)
            return f"{attr_name}={quote}{scale_val(val, factor)}{quote}"

        xml_content = pattern.sub(repl_single, xml_content)

    # 5. Automatically substitute pixmap with _wqhd variant if it exists on disk
    def repl_pixmap(m):
        attr_name = m.group(1)
        quote = m.group(2)
        val = m.group(3)
        root, ext = os.path.splitext(val)
        wqhd_path = f"{root}_wqhd{ext}"
        if os.path.exists(wqhd_path):
            return f"{attr_name}={quote}{wqhd_path}{quote}"
        return m.group(0)

    xml_content = re.sub(
        r'\b(selectionPixmap|pixmap)=(["\'])([^"\']+)\2',
        repl_pixmap,
        xml_content
    )

    return xml_content


def get_adapted_skin(xml_content, color=None):
    if not xml_content:
        return xml_content
    wqhd = is_wqhd()
    if wqhd:
        xml_content = convert_xml_to_wqhd(xml_content)
    sb_attr = get_scrollbar_attributes(is_wqhd_mode=wqhd, color=color)
    xml_content = re.sub(
        r'scrollbarMode="showOnDemand"(?:\s+scrollbar[A-Za-z]+="[^"]*")*',
        sb_attr,
        xml_content
    )
    return xml_content
