# midi-shimmer

MIDI synthesizer setup with shimmer reverb effect for live playing.

Routes a MIDI keyboard through FluidSynth (GM Soundfont) and Dragonfly Hall Reverb via PipeWire-JACK.

## Signal Chain

```
MIDI Keyboard → FluidSynth (PipeWire-JACK) → Dragonfly Hall Reverb → Audio Interface
                      ↑
               nanoKONTROL2 (CC Volume, Mod, Preset Switching)
```

## Requirements

- Linux with PipeWire
- `fluidsynth`, `pipewire-jack`, `dragonfly-reverb-standalone`
- FluidR3 GM Soundfont (`/usr/share/sounds/sf2/FluidR3_GM.sf2`)
- A USB-MIDI keyboard
- Optional: KORG nanoKONTROL2 for preset switching

### Install dependencies (Debian/Ubuntu)

```bash
sudo apt install fluidsynth pipewire-jack dragonfly-reverb-standalone fluid-soundfont-gm
```

## Installation

```bash
# Scripts
cp midi-shimmer midi-preset-switcher midi-shimmer-tui ~/bin/
chmod +x ~/bin/midi-shimmer ~/bin/midi-preset-switcher ~/bin/midi-shimmer-tui

# Presets
mkdir -p ~/.config/midi-studio/presets
cp presets/*.conf ~/.config/midi-studio/presets/
```

## Usage

```bash
midi-shimmer                # Start with default preset (warm-shimmer)
midi-shimmer bowed-glass    # Start with specific preset
midi-shimmer --list         # List available presets
midi-shimmer --stop         # Stop everything
midi-shimmer-tui            # Start the Terminal UI
```

## Terminal UI

`midi-shimmer-tui` provides a curses-based interface with:

- **Status indicators** — FluidSynth, Dragonfly Reverb, nanoKONTROL2 connection state
- **Preset browser** — Navigate and load presets with keyboard or nanoKONTROL2
- **MIDI activity monitor** — Live note display with velocity meter
- **Chord analyzer** — Real-time chord detection with jazz naming conventions
  - Extensions (9, 11, 13), altered chords, slash chords
  - Alternative interpretations (e.g. Am7 = C6)
  - Enharmonic spelling following jazz conventions (Db not C#, Bb not A#)
- **Scale suggestions** — Recommended scales for the detected chord (e.g. Dorian for m7, Mixolydian for 7)
- **Chord history** — Last played chord progression

### TUI Keys

| Key | Function |
|-----|----------|
| `↑`/`↓` or `j`/`k` | Select preset |
| `Enter`/`Space` | Load preset |
| `d` | Toggle Dragonfly Reverb window |
| `r` | Restart FluidSynth |
| `q`/`Esc` | Quit (leaves audio running) |
| `Q` | Quit and stop all |

## Presets

| Preset | GM Sound | Character |
|--------|----------|-----------|
| `warm-shimmer` | #90 Warm Pad | Warm, wide, lush |
| `bowed-glass` | #93 Bowed Glass | Ethereal, glassy |
| `halo-pad` | #95 Halo Pad | Airy, celestial |
| `atmosphere` | #100 Atmosphere | Spacey, evolving |
| `rhodes` | #4 Electric Piano 1 | Classic Rhodes EP |

### Custom presets

Create a `.conf` file in `~/.config/midi-studio/presets/`:

```bash
# My Preset
PRESET_NAME="My Preset"
GM_PROGRAM=89       # 0-indexed GM program number
GAIN=0.6
REVERB_ROOM=0.9     # 0.0-1.0
REVERB_DAMP=0.1     # 0.0-1.0
REVERB_WIDTH=1.0    # 0.0-1.0
REVERB_LEVEL=0.7    # 0.0-1.0
CHORUS_DEPTH=6.0
CHORUS_NR=5         # Number of chorus voices
CHORUS_LEVEL=0.6
CHORUS_SPEED=0.4    # Hz
```

## nanoKONTROL2 Controls

| Control | Function |
|---------|----------|
| Fader 2 (CC 1) | Modulation |
| Fader 8 (CC 7) | Volume |
| ◄◄ (CC 43) | Previous preset |
| ►► (CC 44) | Next preset |

## Features

- **PipeWire-JACK routing** — FluidSynth and Dragonfly run as JACK clients
- **Auto-Recovery** — Watchdog detects USB disconnects, waits for reconnect, restarts automatically
- **Preset system** — Switch sounds via config files or nanoKONTROL2 transport buttons
- **Terminal UI** — Curses TUI with chord analysis, scale suggestions, and MIDI monitor
- **Chord analyzer** — Jazz-correct naming with 60+ chord patterns, alternative interpretations, and scale recommendations
- **Fallback** — Uses built-in audio if USB interface is unavailable

## Configuration

Edit `midi-shimmer` to change:

- `SOUNDFONT` - Path to SF2 soundfont
- `SCARLETT_FL`/`SCARLETT_FR` - JACK output port names (adapt to your audio interface)
- `WATCHDOG_INTERVAL` - Health check interval in seconds

## License

MIT
