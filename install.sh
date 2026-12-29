#!/usr/bin/env bash
set -e

SRC="$(cd "$(dirname "$0")" && pwd)"
APP_DIR="$HOME/.local/share/equinox"
BIN="$HOME/.local/bin/equinox"
DESKTOP="$HOME/.local/share/applications/equinox.desktop"
ICON="$HOME/.local/share/icons/hicolor/256x256/apps/equinox.png"
OLD_IDS=(tuxmeeter)

if [ "$1" = "--uninstall" ]; then
    pkill -f "python3 -m equinox" 2>/dev/null || true
    rm -rf "$APP_DIR" "$BIN" "$DESKTOP" "$ICON" "$HOME/.config/autostart/equinox.desktop"
    for OLD in "${OLD_IDS[@]}"; do
        [ -L "$HOME/.local/bin/$OLD" ] && rm -f "$HOME/.local/bin/$OLD"
    done
    echo "Equinox removed. Your settings are kept in ~/.config/equinox"
    exit 0
fi

pkgs=()
command -v pactl   >/dev/null || pkgs+=(pulseaudio-utils)
command -v pw-link >/dev/null && command -v pw-dump >/dev/null || pkgs+=(pipewire-utils)
command -v pw-jack >/dev/null || pkgs+=(pipewire-jack-audio-connection-kit)
python3 -c "import PySide6" 2>/dev/null || pkgs+=(python3-pyside6)
python3 -c "import numpy" 2>/dev/null || pkgs+=(python3-numpy)
python3 -c "import scipy" 2>/dev/null || pkgs+=(python3-scipy)

if [ ${#pkgs[@]} -gt 0 ]; then
    echo "Missing packages: ${pkgs[*]}"
    if command -v dnf >/dev/null; then
        sudo dnf install -y "${pkgs[@]}"
    else
        echo "Please install these packages with your package manager and run this script again."
        exit 1
    fi
    if ! python3 -c "import PySide6" 2>/dev/null; then
        python3 -m pip install --user PySide6-Essentials
    fi
fi
python3 -c "import jack" 2>/dev/null || pw-jack python3 -c "import jack" 2>/dev/null || python3 -m pip install --user JACK-Client
python3 -c "import importlib.util, sys; sys.exit(importlib.util.find_spec('pyrnnoise') is None)" 2>/dev/null \
    || python3 -m pip install --user --no-deps pyrnnoise || echo "RNNoise not installed – the voice denoiser stays unavailable."

rm -rf "$APP_DIR"
mkdir -p "$APP_DIR" "$(dirname "$BIN")" "$(dirname "$DESKTOP")"
cp -r "$SRC/src/equinox" "$APP_DIR/"
find "$APP_DIR" -name "__pycache__" -type d -prune -exec rm -rf {} +

cat > "$BIN" <<EOS
#!/bin/sh
PYTHONPATH="$APP_DIR\${PYTHONPATH:+:\$PYTHONPATH}" exec python3 -m equinox "\$@"
EOS
chmod 755 "$BIN"

install -Dm644 "$SRC/data/equinox.png" "$ICON"
sed "s|^Exec=.*|Exec=$BIN|" "$SRC/data/equinox.desktop" > "$DESKTOP"

# Equinox was called TuxMeeter before. The old command stays as a link, so hotkeys that use it keep working.
for OLD in "${OLD_IDS[@]}"; do
    if [ -d "$HOME/.local/share/$OLD" ] || [ -L "$HOME/.local/bin/$OLD" ]; then
        rm -rf "$HOME/.local/share/$OLD" "$HOME/.local/share/applications/$OLD.desktop" \
            "$HOME/.local/share/icons/hicolor/256x256/apps/$OLD.png" "$HOME/.local/bin/$OLD"
        ln -s "$BIN" "$HOME/.local/bin/$OLD"
        echo "Replaced $OLD. Equinox takes over its settings on the first start."
    fi
done
update-desktop-database "$(dirname "$DESKTOP")" 2>/dev/null || true

echo
echo "Done! Start Equinox from your application menu or with: equinox"
case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) echo "Note: ~/.local/bin is not in your PATH – use the full path $BIN." ;;
esac
