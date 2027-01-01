#!/bin/sh

# =========================================================================
# One-liner execution command:
# wget -qO - https://raw.githubusercontent.com/popking159/MyStreamer/main/myinstaller.sh | /bin/sh
# =========================================================================

PLUGIN_NAME="MyStreamer"
PKG_BASE="enigma2-plugin-extensions-mystreamer"
ARCH="all"
USERNAME="popking159"
REPO="MyStreamer"

PLUGIN_PATH="/usr/lib/enigma2/python/Plugins/Extensions/MyStreamer"

# GitHub Release endpoints
LATEST_API_URL="https://api.github.com/repos/${USERNAME}/${REPO}/releases/latest"
FALLBACK_IPK_NAME="${PKG_BASE}_${ARCH}.ipk"
FALLBACK_URL="https://github.com/${USERNAME}/${REPO}/releases/latest/download/${FALLBACK_IPK_NAME}"

# Terminal Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Workspace paths
TMP_DIR="/var/volatile/tmp"
[ -d "$TMP_DIR" ] || TMP_DIR="/tmp"

PKG_MANAGER=""

log() {
    case "$1" in
        *\[INFO\]*) echo -e "${CYAN}$1${NC}" ;;
        *\[OK\]*) echo -e "${GREEN}$1${NC}" ;;
        *\[WARN\]*) echo -e "${YELLOW}$1${NC}" ;;
        *\[ERROR\]*) echo -e "${RED}$1${NC}" ;;
        *) echo -e "$1" ;;
    esac
}

has_cmd() {
    command -v "$1" >/dev/null 2>&1
}

fetch_text() {
    url="$1"
    if has_cmd wget; then
        wget -q --no-check-certificate -O - "$url" 2>/dev/null
    elif has_cmd curl; then
        curl -s -k -L "$url" 2>/dev/null
    fi
}

download_file() {
    url="$1"
    out="$2"
    rm -f "$out"
    if has_cmd wget; then
        wget -q --no-check-certificate "$url" -O "$out"
    elif has_cmd curl; then
        curl -s -k -L "$url" -o "$out"
    fi
}

echo -e "${GREEN}====================================================${NC}"
echo -e "${GREEN}         $PLUGIN_NAME IPK INSTALLER                 ${NC}"
echo -e "${GREEN}                  by MNASR                          ${NC}"
echo -e "${GREEN}====================================================${NC}"

# 1. Detect Package Manager
if has_cmd opkg; then
    PKG_MANAGER="opkg"
elif has_cmd apt-get; then
    PKG_MANAGER="apt"
else
    log "[ERROR] No supported package manager (opkg/apt) found!"
    exit 1
fi
log "[INFO] Package manager detected: ${PKG_MANAGER}"

# 2. Check Python 3 (Supports Python 3.12, 3.13, 3.14, 3.15+)
if ! has_cmd python3; then
    log "[ERROR] Python 3 is required to run $PLUGIN_NAME!"
    exit 1
fi
PY_VER=$(python3 -c 'import sys; print("%d.%d" % (sys.version_info.major, sys.version_info.minor))' 2>/dev/null)
log "[INFO] Detected Python Version: Python ${PY_VER:-3} (Universal pure-Python package)"

# 3. Resolve Latest GitHub Release URL
log "[INFO] Checking latest release on GitHub (${USERNAME}/${REPO})..."
LATEST_TAG=""
PLUGIN_URL=""
IPK_NAME=""

API_JSON=$(fetch_text "$LATEST_API_URL")
if [ -n "$API_JSON" ]; then
    LATEST_TAG=$(echo "$API_JSON" | tr ',' '\n' | grep '"tag_name"' | head -n 1 | sed 's/.*"tag_name"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/')
    # Prefer the versioned *_all.ipk asset, then fallback to *_all.ipk
    ASSET_URL=$(echo "$API_JSON" | tr ',' '\n' | grep '"browser_download_url"' | grep "${PKG_BASE}_.*_${ARCH}\.ipk\"" | head -n 1 | sed 's/.*"browser_download_url"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/')
    if [ -z "$ASSET_URL" ]; then
        ASSET_URL=$(echo "$API_JSON" | tr ',' '\n' | grep '"browser_download_url"' | grep "${FALLBACK_IPK_NAME}\"" | head -n 1 | sed 's/.*"browser_download_url"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/')
    fi
    if [ -n "$ASSET_URL" ]; then
        PLUGIN_URL="$ASSET_URL"
        IPK_NAME=$(basename "$ASSET_URL")
    fi
fi

if [ -z "$PLUGIN_URL" ]; then
    log "[WARN]    -> GitHub API unavailable or rate-limited; using latest release redirect."
    PLUGIN_URL="$FALLBACK_URL"
    IPK_NAME="$FALLBACK_IPK_NAME"
fi

[ -n "$LATEST_TAG" ] && log "[INFO] Latest release detected: $LATEST_TAG"
log "[INFO] Target Package: $IPK_NAME"
log "[INFO] Download URL: $PLUGIN_URL"

# 4. Check and Remove Previous Version
log "[INFO] Checking for previous installations..."
OLD_INSTALLED=0

if [ "$PKG_MANAGER" = "opkg" ]; then
    if opkg status "$PKG_BASE" 2>/dev/null | grep -q "^Status:.*installed"; then
        log "[WARN]    -> Old package version detected. Uninstalling via opkg..."
        opkg remove "$PKG_BASE" --force-depends >/dev/null 2>&1
        OLD_INSTALLED=1
    fi
elif [ "$PKG_MANAGER" = "apt" ]; then
    if dpkg-query -W -f='${Status}' "$PKG_BASE" 2>/dev/null | grep -q "install ok installed"; then
        log "[WARN]    -> Old package version detected. Uninstalling via apt..."
        apt-get remove -y "$PKG_BASE" >/dev/null 2>&1
        OLD_INSTALLED=1
    fi
fi

if [ -d "$PLUGIN_PATH" ]; then
    log "[WARN]    -> Old plugin directory detected. Removing..."
    rm -rf "$PLUGIN_PATH"
    OLD_INSTALLED=1
fi

if [ $OLD_INSTALLED -eq 1 ]; then
    log "[OK]    -> Uninstallation of previous version complete."
else
    log "[INFO]    -> No previous version found."
fi

# 5. Download IPK Archive from Latest Release safely (Catch 404 HTML pages)
TMP_FILE="$TMP_DIR/$IPK_NAME"
log "[INFO] Downloading IPK package from latest release..."
download_file "$PLUGIN_URL" "$TMP_FILE"

if [ ! -s "$TMP_FILE" ] || grep -q -i "<html" "$TMP_FILE" || grep -q "404 Not Found" "$TMP_FILE"; then
    if [ "$PLUGIN_URL" != "$FALLBACK_URL" ]; then
        log "[WARN]    -> Retrying with stable latest-release URL..."
        PLUGIN_URL="$FALLBACK_URL"
        IPK_NAME="$FALLBACK_IPK_NAME"
        TMP_FILE="$TMP_DIR/$IPK_NAME"
        download_file "$PLUGIN_URL" "$TMP_FILE"
    fi
fi

if [ ! -s "$TMP_FILE" ] || grep -q -i "<html" "$TMP_FILE" || grep -q "404 Not Found" "$TMP_FILE"; then
    log "[ERROR] Download failed! Package not found in latest GitHub Release."
    log "[ERROR] URL Checked: $PLUGIN_URL"
    rm -f "$TMP_FILE"
    exit 1
fi

# 6. Install the IPK
log "[INFO] Installing package..."
if [ "$PKG_MANAGER" = "opkg" ]; then
    opkg install --force-reinstall --force-overwrite "$TMP_FILE"
elif [ "$PKG_MANAGER" = "apt" ]; then
    dpkg -i "$TMP_FILE"
    apt-get install -f -y
fi

if [ $? -ne 0 ]; then
    log "[ERROR] Installation failed!"
    rm -f "$TMP_FILE"
    exit 1
fi

# 7. Cleanup and Finalize
rm -f "$TMP_FILE"
sync

echo -e "${GREEN}====================================================${NC}"
echo -e "${GREEN}          $PLUGIN_NAME INSTALLATION COMPLETE        ${NC}"
echo -e "${GREEN}====================================================${NC}"
if [ -n "$LATEST_TAG" ]; then
    log "[OK] Installed $LATEST_TAG successfully ($IPK_NAME) on Python ${PY_VER:-3}."
else
    log "[OK] Installed latest release successfully ($IPK_NAME) on Python ${PY_VER:-3}."
fi

exit 0
