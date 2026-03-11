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
cp midi-shimmer midi-preset-switcher ~/bin/
chmod +x ~/bin/midi-shimmer ~/bin/midi-preset-switcher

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
```

## Presets

| Preset | GM Sound | Character |
|--------|----------|-----------|
| `warm-shimmer` | #90 Warm Pad | Warm, wide, lush |
| `bowed-glass` | #93 Bowed Glass | Ethereal, glassy |
| `halo-pad` | #95 Halo Pad | Airy, celestial |
| `atmosphere` | #100 Atmosphere | Spacey, evolving |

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

- **PipeWire-JACK routing** - FluidSynth and Dragonfly run as JACK clients
- **Auto-Recovery** - Watchdog detects USB disconnects, waits for reconnect, restarts automatically
- **Preset system** - Switch sounds via config files or nanoKONTROL2 transport buttons
- **Fallback** - Uses built-in audio if USB interface is unavailable

## Configuration

Edit `midi-shimmer` to change:

- `SOUNDFONT` - Path to SF2 soundfont
- `SCARLETT_FL`/`SCARLETT_FR` - JACK output port names (adapt to your audio interface)
- `WATCHDOG_INTERVAL` - Health check interval in seconds

## License

MIT
