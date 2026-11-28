#!/usr/bin/env bash
# Install Tablo's desktop entry + icon so it shows up in the app grid / dash.
set -euo pipefail

PROJ="$(cd "$(dirname "$0")" && pwd)"
PY="$PROJ/.venv/bin/python"
APPS="$HOME/.local/share/applications"
ICONS="$HOME/.local/share/icons/hicolor/scalable/apps"

if [[ ! -x "$PY" ]]; then
  echo "venv not found at $PY — run 'uv sync' in $PROJ first." >&2
  exit 1
fi

mkdir -p "$APPS" "$ICONS"

# icon
cp -f "$PROJ/assets/tablo.svg" "$ICONS/tablo.svg"

# desktop entry
cat > "$APPS/tablo.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Tablo
GenericName=Table Viewer
Comment=View and edit CSV and spreadsheet files
Exec=$PY $PROJ/tablo.py %F
Icon=tablo
Terminal=false
Categories=Office;Utility;Spreadsheet;
MimeType=text/csv;text/tab-separated-values;application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;application/vnd.ms-excel;application/vnd.oasis.opendocument.spreadsheet;
StartupWMClass=Tablo
StartupNotify=true
EOF

chmod +x "$APPS/tablo.desktop"

# refresh caches (ignore failures on minimal systems)
update-desktop-database "$APPS" 2>/dev/null || true
gtk-update-icon-cache "$HOME/.local/share/icons/hicolor" 2>/dev/null || true

echo "Installed. 'Tablo' should now appear in your app grid."
echo "Launch with:  $PY $PROJ/tablo.py"
