#!/usr/bin/env bash
set -euo pipefail

echo "Installing midi-shimmer..."

# Dependencies
echo "Checking dependencies..."
for cmd in fluidsynth pw-jack DragonflyHallReverb aconnect aplaymidi python3; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
        echo "Missing: $cmd"
        echo "Install with: sudo apt install fluidsynth pipewire-jack dragonfly-reverb-standalone alsa-utils"
        exit 1
    fi
done

# Soundfont
if [[ ! -f /usr/share/sounds/sf2/FluidR3_GM.sf2 ]]; then
    echo "Missing: FluidR3_GM.sf2"
    echo "Install with: sudo apt install fluid-soundfont-gm"
    exit 1
fi

# Scripts
mkdir -p ~/bin
cp midi-shimmer midi-preset-switcher midi-shimmer-tui midi-bt-connect ~/bin/
chmod +x ~/bin/midi-shimmer ~/bin/midi-preset-switcher ~/bin/midi-shimmer-tui ~/bin/midi-bt-connect

# Web UI (Live View) - the TUI serves it from its own directory
mkdir -p ~/bin/web/static
cp web/index.html ~/bin/web/
cp -r web/static/. ~/bin/web/static/ 2>/dev/null || true

# Bluetooth: check group membership
if ! groups | grep -q bluetooth; then
    echo "Hinweis: Für BLE-MIDI 'sudo usermod -aG bluetooth $USER' ausführen und neu einloggen."
fi

# Presets
mkdir -p ~/.config/midi-studio/presets
cp presets/*.conf ~/.config/midi-studio/presets/

echo "Done! Run: midi-shimmer"
