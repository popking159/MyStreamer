#!/bin/bash
set -euo pipefail

# ==========================================
# 1. GLOBAL CONFIGURATION
# ==========================================
PACKAGE_NAME="enigma2-plugin-extensions-mystreamer"
ARCH="all"
MAINTAINER="MNASR"
HOMEPAGE="https://github.com/popking159/MyStreamer"
DEPENDS="enigma2, python3-core, python3-json, python3-beautifulsoup4, python3-requests, python3-html, ffmpeg, enigma2-plugin-systemplugins-serviceapp, exteplayer3"
RECOMMENDS="python3-crypt, python3-pillow"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST_PLUGIN_PATH="usr/lib/enigma2/python/Plugins/Extensions/MyStreamer"
SRC_PLUGIN_DIR="${SRC_PLUGIN_DIR:-$SCRIPT_DIR/$DEST_PLUGIN_PATH}"
WORKSPACE_DIR="${WORKSPACE_DIR:-$SCRIPT_DIR/.ipk_workspace}"
OUTPUT_DIR="${OUTPUT_DIR:-$SCRIPT_DIR/dist}"

# Read version from CLI arg or version.py
if [ $# -ge 1 ] && [ -n "$1" ]; then
    VERSION="${1#v}"
    VERSION="${VERSION#V}"
else
    VERSION="$(python3 - "$SRC_PLUGIN_DIR/version.py" <<'PYEOF'
import sys
ns = {}
with open(sys.argv[1], encoding="utf-8") as f:
    exec(f.read(), ns)
print(ns.get("PLUGIN_VERSION", "").strip())
PYEOF
)"
fi

if [ -z "$VERSION" ]; then
    echo "Error: Could not determine plugin version."
    exit 1
fi

if ! command -v ar >/dev/null 2>&1; then
    echo "Error: 'ar' is not installed. Run: sudo apt install binutils"
    exit 1
fi

if [ ! -d "$SRC_PLUGIN_DIR" ]; then
    echo "Error: Source plugin dir not found at $SRC_PLUGIN_DIR"
    exit 1
fi

mkdir -p "$OUTPUT_DIR"

echo "========================================================"
echo ">>> BUILDING UNIVERSAL PURE-PYTHON IPK (v$VERSION)"
echo ">>> Supported Python: 3.12 / 3.13 / 3.14 / 3.15+"
echo "========================================================"

PKG_DIR="$WORKSPACE_DIR/pkg"
rm -rf "$WORKSPACE_DIR"
mkdir -p "$PKG_DIR/CONTROL"
mkdir -p "$PKG_DIR/DATA/$DEST_PLUGIN_PATH"

echo "[1/3] Copying pure-Python plugin source..."
cp -r "$SRC_PLUGIN_DIR/"* "$PKG_DIR/DATA/$DEST_PLUGIN_PATH/"

# Ensure version.py matches release version
sed -i "s/^PLUGIN_VERSION = .*/PLUGIN_VERSION = \"$VERSION\"/" "$PKG_DIR/DATA/$DEST_PLUGIN_PATH/version.py"

# Strip caches, compiled artifacts, and local secret files
find "$PKG_DIR/DATA/$DEST_PLUGIN_PATH" -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
find "$PKG_DIR/DATA/$DEST_PLUGIN_PATH" -type f \( -name "*.pyc" -o -name "*.pyo" -o -name "*.so" -o -name "*.c" -o -name "mystreamer_subdl_api.txt" \) -delete 2>/dev/null || true

echo "[2/3] Generating CONTROL metadata..."
cat > "$PKG_DIR/CONTROL/control" <<EOF
Package: $PACKAGE_NAME
Version: $VERSION
Section: extra
Priority: optional
Maintainer: $MAINTAINER
Architecture: $ARCH
Description: MyStreamer Plugin by MNASR (Pure Python - Python 3.12/3.13/3.14/3.15+)
Homepage: $HOMEPAGE
License: GPL-2.0
Depends: $DEPENDS
Recommends: $RECOMMENDS
EOF

# Pre-install script: require Python 3 (compatible with Python 3.12, 3.13, 3.14, 3.15+)
cat > "$PKG_DIR/CONTROL/preinst" <<'EOF'
#!/bin/sh
if ! command -v python3 >/dev/null 2>&1; then
    echo "ERROR: Python 3 is required to install MyStreamer."
    exit 1
fi
exit 0
EOF

# Post-install script: remove stale bytecode, __pycache__, and old .so files from v1.0.x builds
cat > "$PKG_DIR/CONTROL/postinst" <<EOF
#!/bin/sh
find "/$DEST_PLUGIN_PATH" -type d -name "__pycache__" -exec rm -rf {} + >/dev/null 2>&1 || true
find "/$DEST_PLUGIN_PATH" -type f \( -name "*.pyc" -o -name "*.pyo" -o -name "*.so" \) -delete >/dev/null 2>&1 || true
exit 0
EOF

# Post-remove script: clean up the plugin folder entirely
cat > "$PKG_DIR/CONTROL/postrm" <<EOF
#!/bin/sh
rm -rf "/$DEST_PLUGIN_PATH" >/dev/null 2>&1 || true
exit 0
EOF

chmod 755 "$PKG_DIR/CONTROL/"*

echo "[3/3] Packing universal IPK..."
cd "$PKG_DIR"

echo "2.0" > debian-binary
tar --owner=0 --group=0 -czf control.tar.gz -C CONTROL .
tar --owner=0 --group=0 -czf data.tar.gz -C DATA .

IPK_VERSIONED="${PACKAGE_NAME}_${VERSION}_${ARCH}.ipk"
IPK_LATEST="${PACKAGE_NAME}_${ARCH}.ipk"
rm -f "$OUTPUT_DIR/$IPK_VERSIONED" "$OUTPUT_DIR/$IPK_LATEST"
ar -cr "$OUTPUT_DIR/$IPK_VERSIONED" debian-binary control.tar.gz data.tar.gz
cp -f "$OUTPUT_DIR/$IPK_VERSIONED" "$OUTPUT_DIR/$IPK_LATEST"

# Generate SHA256SUMS.txt
(cd "$OUTPUT_DIR" && sha256sum "$IPK_VERSIONED" "$IPK_LATEST" > SHA256SUMS.txt)

# Clean up workspace
rm -rf "$WORKSPACE_DIR"

echo "========================================================"
echo ">>> SUCCESS: $OUTPUT_DIR/$IPK_VERSIONED"
echo ">>> SUCCESS: $OUTPUT_DIR/$IPK_LATEST"
echo "========================================================"
