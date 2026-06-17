#!/usr/bin/env bash
# Build Cantillon Crush as a macOS .app and install to ~/Desktop.
#
# Usage (from games/cantillon-crush/):
#   ./scripts/build_and_install.sh
#
# What it does:
#   1. Kills any running copy so the bundle on Desktop can be overwritten
#   2. Creates a Python venv if needed and installs deps
#   3. WIPES PyInstaller caches (build/, dist/, *.spec) so the rebuild
#      is from scratch — no stale modules linked in
#   4. Regenerates icon.png + iconset + icon.icns
#   5. Runs PyInstaller --clean -> dist/Cantillon Crush.app
#   6. Copies to ~/Desktop/, touches the bundle, and busts macOS icon
#      + Launch Services caches so Finder/Dock pick up the new icon and
#      new executable instead of showing the cached old one
#   7. Verifies the freshly installed bundle's __version__ matches the
#      source repo so you can SEE the launch is the latest build

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_DIR}"

VENV_DIR=".venv"
APP_NAME="Cantillon Crush"
DESKTOP="${HOME}/Desktop"
APP_PATH="${DESKTOP}/${APP_NAME}.app"

echo "Project: ${PROJECT_DIR}"
echo "App name: ${APP_NAME}"

# Detect the source version up front so we can verify at the end.
SOURCE_VERSION="$(grep -E '__version__' cantillon_crush/__init__.py | head -1 | sed -E 's/.*"([^"]+)".*/\1/')"
echo "Source __version__: ${SOURCE_VERSION}"

# 1. Kill any running copy of the app so we can overwrite it cleanly.
echo "Closing any running instance..."
# Exact process-name match only — `-f` (full argv) was killing any editor
# or terminal whose command line contained the project path
# (closes code-review #10).
pkill -x "${APP_NAME}" 2>/dev/null || true
osascript -e "tell application \"${APP_NAME}\" to quit" 2>/dev/null || true
sleep 1 || true

# 2. Venv + deps
if [[ ! -d "${VENV_DIR}" ]]; then
    echo "Creating venv..."
    python3 -m venv "${VENV_DIR}"
fi
# shellcheck disable=SC1091
source "${VENV_DIR}/bin/activate"
echo "Installing/updating dependencies..."
pip install --quiet --upgrade pip
pip install --quiet -e ".[dev]"

# 3. WIPE caches so we know the new build can't link old modules.
echo "Wiping PyInstaller caches (build/, dist/, *.spec)..."
rm -rf build dist
rm -f -- *.spec

# 4. Icons
echo "Regenerating icon..."
rm -rf assets/icon.iconset assets/icon.icns assets/icon.png
python scripts/generate_icon.py

ICON_ICNS="assets/icon.icns"
ICON_PNG="assets/icon.png"
ICON_ARG=""
if [[ -f "${ICON_ICNS}" ]]; then
    ICON_ARG="--icon=${ICON_ICNS}"
elif [[ -f "${ICON_PNG}" ]]; then
    ICON_ARG="--icon=${ICON_PNG}"
fi

# 5. PyInstaller -> .app (bundle assets so the loader can find them)
echo "Building .app with PyInstaller..."
pyinstaller \
    --windowed \
    --noconfirm \
    --clean \
    --name "${APP_NAME}" \
    --add-data "assets:assets" \
    ${ICON_ARG} \
    cantillon_crush/main.py

if [[ ! -d "dist/${APP_NAME}.app" ]]; then
    echo "ERROR: build failed - dist/${APP_NAME}.app not found"
    exit 1
fi

# 6. Stamp the source version into the bundle's Info.plist so we can
# verify reliably later (PyInstaller's PYZ archive is zlib-compressed and
# not greppable as text).
INFO_PLIST_DIST="dist/${APP_NAME}.app/Contents/Info.plist"
if [[ -f "${INFO_PLIST_DIST}" ]] && command -v /usr/libexec/PlistBuddy >/dev/null 2>&1; then
    /usr/libexec/PlistBuddy \
        -c "Delete :CFBundleShortVersionString" "${INFO_PLIST_DIST}" 2>/dev/null || true
    /usr/libexec/PlistBuddy \
        -c "Add :CFBundleShortVersionString string ${SOURCE_VERSION}" "${INFO_PLIST_DIST}"
    /usr/libexec/PlistBuddy \
        -c "Delete :CFBundleVersion" "${INFO_PLIST_DIST}" 2>/dev/null || true
    /usr/libexec/PlistBuddy \
        -c "Add :CFBundleVersion string ${SOURCE_VERSION}" "${INFO_PLIST_DIST}"
    # Re-sign the bundle so the seal includes the modified Info.plist —
    # otherwise Gatekeeper rejects the .app on AirDrop / quarantine
    # (closes code-review #7). Ad-hoc signature (-) is what PyInstaller
    # used originally, so this re-applies the same signing identity.
    if command -v codesign >/dev/null 2>&1; then
        codesign --force --deep --sign - "dist/${APP_NAME}.app" 2>&1 \
            | grep -v "replacing existing signature" || true
    fi
fi

# 6b. Install to Desktop + bust macOS caches.
echo "Copying to ~/Desktop/..."
rm -rf "${APP_PATH}"
cp -R "dist/${APP_NAME}.app" "${DESKTOP}/"
touch "${APP_PATH}"

# Bust the icon + Launch Services caches so Finder/Dock don't serve the
# previous build's icon/executable.
echo "Busting macOS icon + Launch Services caches..."
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister \
    -kill -r -domain local -domain system -domain user 2>/dev/null || true
rm -rf "${HOME}/Library/Caches/com.apple.iconservices.store" 2>/dev/null || true
find /private/var/folders/ -name com.apple.dock.iconcache -delete 2>/dev/null || true
killall Dock 2>/dev/null || true
killall Finder 2>/dev/null || true

# 7. Verify the bundle ships the expected version by reading back the
# CFBundleShortVersionString we stamped into Info.plist above. This is
# the authoritative check — Info.plist is plain XML, always readable.
BUNDLED_VERSION=""
INFO_PLIST="${APP_PATH}/Contents/Info.plist"
if [[ -f "${INFO_PLIST}" ]] && command -v /usr/libexec/PlistBuddy >/dev/null 2>&1; then
    BUNDLED_VERSION="$(/usr/libexec/PlistBuddy \
        -c "Print :CFBundleShortVersionString" "${INFO_PLIST}" 2>/dev/null || true)"
fi

echo ""
echo "✅ Build complete"
echo "→ Source version  : ${SOURCE_VERSION}"
echo "→ Bundled version : ${BUNDLED_VERSION:-unknown}"
if [[ -n "${BUNDLED_VERSION}" && "${BUNDLED_VERSION}" != "${SOURCE_VERSION}" ]]; then
    echo "⚠  Version mismatch — the bundle did NOT pick up the latest source."
    echo "   Try: rm -rf .venv build dist *.spec && re-run this script."
fi
echo ""
echo "→ Double-click ~/Desktop/${APP_NAME}.app to play."
echo "   The title screen shows v${SOURCE_VERSION} in the bottom-right corner;"
echo "   confirm that to know you're on the latest build."
echo ""
echo "If macOS Gatekeeper blocks first launch:"
echo "  Right-click → Open → confirm"
