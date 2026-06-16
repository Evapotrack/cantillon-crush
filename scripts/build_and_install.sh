#!/usr/bin/env bash
# Build Cantillon Crush as a macOS .app and install to ~/Desktop.
#
# Usage (from games/cantillon-crush/):
#   ./scripts/build_and_install.sh
#
# What it does:
#   1. Creates a Python venv if needed
#   2. Installs deps (pygame, passlib, pyinstaller)
#   3. Generates icon.png + icon.icns
#   4. Runs PyInstaller -> dist/Cantillon Crush.app
#   5. Copies the .app to ~/Desktop/

set -euo pipefail

# Resolve script location -> project root
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_DIR}"

VENV_DIR=".venv"
APP_NAME="Cantillon Crush"
DESKTOP="${HOME}/Desktop"

echo "Project: ${PROJECT_DIR}"
echo "App name: ${APP_NAME}"

# 1. Venv
if [[ ! -d "${VENV_DIR}" ]]; then
    echo "Creating venv..."
    python3 -m venv "${VENV_DIR}"
fi
# shellcheck disable=SC1091
source "${VENV_DIR}/bin/activate"

# 2. Deps
echo "Installing/updating dependencies..."
pip install --quiet --upgrade pip
pip install --quiet -e ".[dev]"

# 3. Icon
echo "Generating icon..."
python scripts/generate_icon.py

ICON_ICNS="assets/icon.icns"
ICON_PNG="assets/icon.png"
ICON_ARG=""
if [[ -f "${ICON_ICNS}" ]]; then
    ICON_ARG="--icon=${ICON_ICNS}"
elif [[ -f "${ICON_PNG}" ]]; then
    ICON_ARG="--icon=${ICON_PNG}"
fi

# 4. PyInstaller -> .app
echo "Building .app with PyInstaller..."
rm -rf build dist "*.spec" 2>/dev/null || true

pyinstaller \
    --windowed \
    --noconfirm \
    --name "${APP_NAME}" \
    ${ICON_ARG} \
    cantillon_crush/main.py

if [[ ! -d "dist/${APP_NAME}.app" ]]; then
    echo "ERROR: build failed - dist/${APP_NAME}.app not found"
    exit 1
fi

# 5. Copy to Desktop
echo "Copying to ~/Desktop/..."
# Remove old Desktop copy if exists
rm -rf "${DESKTOP}/${APP_NAME}.app" 2>/dev/null || true
cp -R "dist/${APP_NAME}.app" "${DESKTOP}/"

echo ""
echo "✅ Done!"
echo "→ Double-click ~/Desktop/${APP_NAME}.app to play."
echo ""
echo "If macOS Gatekeeper blocks first launch:"
echo "  Right-click → Open → confirm"
echo ""
echo "To rebuild after code changes, re-run this script."
