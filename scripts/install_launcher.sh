#!/usr/bin/env bash
# Install a Desktop launcher that ALWAYS runs the latest pulled source.
#
# Use this during active development: after `git pull`, just double-click the
# Desktop icon — it runs the current code with no rebuild. (For a fully
# standalone packaged .app with the custom icon, use build_and_install.sh.)
#
# Usage (from games/cantillon-crush/):
#   ./scripts/install_launcher.sh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
DESKTOP="${HOME}/Desktop"
LAUNCHER="${DESKTOP}/Cantillon Crush.command"

# Ensure venv + deps exist
cd "${PROJECT_DIR}"
if [[ ! -d ".venv" ]]; then
    echo "Creating venv + installing deps..."
    python3 -m venv .venv
    # shellcheck disable=SC1091
    source .venv/bin/activate
    pip install --quiet --upgrade pip
    pip install --quiet -e .
else
    # shellcheck disable=SC1091
    source .venv/bin/activate
    pip install --quiet -e . >/dev/null 2>&1 || true
fi

# Write the launcher
cat > "${LAUNCHER}" <<LAUNCH
#!/usr/bin/env bash
# Cantillon Crush — runs the latest source from the repo.
cd "${PROJECT_DIR}" || exit 1
git pull --quiet origin main 2>/dev/null || true
source .venv/bin/activate
exec python -m cantillon_crush
LAUNCH

chmod +x "${LAUNCHER}"

echo ""
echo "✅ Installed launcher: ${LAUNCHER}"
echo "→ Double-click 'Cantillon Crush.command' on your Desktop to play."
echo "   It auto-pulls the latest code each launch, so you always get the newest version."
echo ""
echo "Note: a .command file shows a generic terminal icon. For the custom cowrie"
echo "shell icon in a standalone app, run ./scripts/build_and_install.sh instead."
