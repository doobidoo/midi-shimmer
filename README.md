# midi-shimmer

## MIDI Shimmer Web

Play through FluidSynth and Dragonfly Hall from a local browser. **Live** shows
chords, the keyboard and sustain. **Klang** controls six presets, volume and
reverb. **Geräte** selects the MIDI input and stereo output.

See the [browser setup guide](docs/web-studio.md) for installation and testing.
The original terminal workflow is documented below.

## Terminal setup

MIDI synthesizer setup with shimmer reverb effect for live playing on Linux.

Routes a USB-MIDI keyboard through FluidSynth (General MIDI Soundfont) and Dragonfly Hall Reverb via PipeWire-JACK, with a terminal UI for real-time chord analysis and preset management.

## Signal Chain

```
MIDI Keyboard → FluidSynth (PipeWire-JACK) → Dragonfly Hall Reverb → Audio Interface
                      ↑
               nanoKONTROL2 (CC Volume, Mod, Preset Switching)
```

## Components

| File | Description |
|------|-------------|
| `midi-shimmer` | Main startup script — launches FluidSynth + Dragonfly, routes JACK, runs watchdog |
| `midi-shimmer-tui` | Curses terminal UI — preset browser, chord analyzer, piano keyboard, MIDI monitor |
| `midi-preset-switcher` | nanoKONTROL2 daemon — listens for transport buttons to switch presets |
| `record-demo` | Demo recorder — captures terminal (asciinema) + audio (Scarlett mix + S90 ES) → MP4 |
| `presets/*.conf` | Preset configurations for FluidSynth (GM program, reverb, chorus) |
| `install.sh` | Installs scripts to `~/bin/` and presets to `~/.config/midi-studio/presets/` |

## Requirements

- Linux with PipeWire
- `fluidsynth` — GM synthesizer
- `pipewire-jack` (`pw-jack`) — JACK compatibility layer
- `dragonfly-reverb-standalone` — Shimmer reverb effect
- `fluid-soundfont-gm` — FluidR3 GM Soundfont at `/usr/share/sounds/sf2/FluidR3_GM.sf2`
- `alsa-utils` — `aconnect`, `aseqdump`, `aplaymidi` for MIDI routing
- `python3`, `pyfiglet` — TUI and preset switcher
- A USB-MIDI keyboard (tested with Yamaha S90ES)
- Optional: KORG nanoKONTROL2 for hardware preset switching
- Optional: Focusrite Scarlett (or other USB audio interface)
- Optional: `asciinema`, `agg`, `ffmpeg` — for `record-demo` script
- Optional: `midi-bt-connect` — for Bluetooth MIDI support

### Install dependencies (Debian/Ubuntu)

```bash
sudo apt install fluidsynth pipewire-jack dragonfly-reverb-standalone \
                 fluid-soundfont-gm alsa-utils python3
```

## Installation

```bash
git clone https://github.com/doobidoo/midi-shimmer.git
cd midi-shimmer
./install.sh
```

Or manually:

```bash
cp midi-shimmer midi-preset-switcher midi-shimmer-tui ~/bin/
chmod +x ~/bin/midi-shimmer ~/bin/midi-preset-switcher ~/bin/midi-shimmer-tui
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

Typical workflow:

1. Connect your MIDI keyboard and (optional) audio interface via USB
2. Run `midi-shimmer` to start the audio engine
3. Run `midi-shimmer-tui` in a separate terminal for the UI

---

## Terminal UI (`midi-shimmer-tui`)

A curses-based terminal interface providing live monitoring, preset management, and music theory analysis.

### Layout

```
──────────── MIDI SHIMMER v0.5.1 ────────────
● FluidSynth  ● Dragonfly  ○ nanoKONTROL2  ♩ Drone: Church Organ
Preset: Warm Shimmer
MIDI ▅▅▅▅  B4 vel:92  #347
┌──────────────────────────────────────────────────┐
│                                                  │
│   ██████                       ████████          │
│   ██   ██  ██████████  ██████      ██  ████████  │
│   ██████  ██  ██  ██   █          ██       ██    │
│   ██   ██ ██  ██  ██  ██████     ██    ████████  │
│                                                  │
│                    Bbmaj7                        │
│         Bb D F A    4v Σ24st open                │
└── Dm7 → G7 → Cmaj7 → Fm7 → Bbmaj7 ─────────────┘
│ ░░  ░░   ░░  ░░  ░░ │ ░░  ░░   ░░  ░░  ░░ │
│ ░░  ░░   ░░  ░░  ░░ │ ░░  ░░   ░░  ░░  ░░ │
│C2│D │E │F │G │A │B │C3│D │E │F │G │A │B │
also: Gm9 │ Dm11/Bb
♫ Lydian: Bb C D E F G A
S90ES → FluidSynth → Dragonfly → Scarlett
 q:Quit Q:Stop r:Restart d:Dragonfly D:Drone-Off </>:Drone-Voice c:Clear b:Bluetooth
```

### TUI Keybindings

| Key | Function |
|-----|----------|
| `↑`/`↓` or `j`/`k` | Navigate preset list |
| `Enter` or `Space` | Load selected preset |
| `<` or `,` | Previous drone voice |
| `>` or `.` | Next drone voice |
| `D` | Drone off |
| `f` | Toggle chord freeze (sustain chord for scale practice) |
| `l` | Toggle dual layer (second voice) |
| `L` | Cycle layer voice |
| `s` | Toggle keyboard split |
| `S` | Cycle split voice |
| `a` | Toggle arpeggiator |
| `A` | Cycle arp pattern (Up/Down/Up-Down/Random) |
| `+` / `-` | Adjust arp BPM (+/- 10) |
| `c` | Clear chord history breadcrumb |
| `b` | Open Bluetooth MIDI menu |
| `d` | Open Dragonfly Reverb GUI |
| `r` | Restart FluidSynth with current preset |
| `q` or `Esc` | Quit TUI (audio keeps running) |
| `Q` | Quit TUI and stop all audio processes |
| Top octave (C7-C8) | Trigger drone on that note |

### Status Indicators

- **● green** — Component is running
- **○ red** — Component not detected
- Monitors: FluidSynth, Dragonfly Hall Reverb, nanoKONTROL2, Bluetooth

### Preset Browser

- Shows all presets from `~/.config/midi-studio/presets/`
- `▸` marks the selected preset, `♪` marks the currently active (playing) preset
- Displays GM program number, reverb room size, and chorus voice count
- Loading a preset sends a MIDI Program Change to FluidSynth

### MIDI Activity Monitor

- Real-time bar meter showing note density (notes per second)
- Displays the last played note with octave and velocity (e.g. `B4 vel:92`)
- Shows total note count for the session

---

## Chord Analyzer

Real-time chord detection with jazz naming conventions. Analyzes held MIDI notes and displays chord name, alternatives, scale suggestions, and progression history.

### Chord Detection

- **60+ chord patterns** — Triads, 7th chords, 6th chords, sus chords, power chords
- **Extensions** — 9, 11, 13, b9, #9, #11, b13 for 7th chord families
- **Slash chords** — Detects inversions and chromatic bass notes (e.g. `Cmaj7/E`, `Dm/Bb`)
- **Scoring system** — Ranks interpretations by: unmatched notes penalty, chord size, pattern priority, root=bass bonus

### Jazz Naming Conventions

| Convention | Example | Explanation |
|------------|---------|-------------|
| 6 not 13 for major/minor | `C6` not `C13` | 13 is reserved for dominant chords |
| #11 not b5 for major | `Cmaj7(#11)` | b5 implies half-diminished context |
| add9 for triads | `C(add9)` | No 7th present, so "add" not "9" |
| 9/11/13 imply 7th | `Cm9` | Implies m7 is present |
| Altered notation | `G7(b9,b13)` | Non-standard extensions in parentheses |

### Enharmonic Spelling

Uses jazz-standard note names: `C Db D Eb E F F# G Ab A Bb B`

Sharps for: C#→Db is flat, F# stays sharp. Flats for: Db, Eb, Ab, Bb (the "flat keys").

### Alternative Interpretations

Shows multiple valid readings for ambiguous voicings:

| Primary | Alternative | Relationship |
|---------|------------|--------------|
| `Am7` | `C6` | Relative major 6th |
| `Dm7b5` | `Fm6` | Minor 6th reinterpretation |
| `Bdim7` | `Ddim7 / Fdim7 / Abdim7` | Symmetric — 4 equivalent roots |

Alternatives are shown when their analysis score is within range of the primary interpretation.

### Two-Note Detection

When only 2 notes are held, shows the interval rather than guessing a chord:
- `C+E (M3)` — Major third
- `C+G (5)` — Perfect fifth (shown as power chord: `C5`)

### Scale Suggestions

Recommends scales for improvisation based on the detected chord:

| Chord Type | Scales |
|------------|--------|
| Major / maj7 | Ionian, Lydian, Major Pentatonic, Bebop Major |
| Dominant 7 | Mixolydian, Lydian Dominant, Bebop Dominant, Blues, Mixo b6 |
| Minor 7 | Dorian, Aeolian, Bebop Dorian, Minor Pentatonic, Phrygian |
| m7b5 | Locrian, Locrian #2, Blues |
| dim7 | Whole-Half Diminished |
| 7(b9) | Half-Whole Diminished, Altered, Phrygian Dominant |
| 7(#9) | Altered, Half-Whole Diminished, Blues |
| 7(b9,b13) | Altered, Phrygian Dominant |
| 7(#11) | Lydian Dominant, Whole Tone |
| mMaj7 | Melodic Minor, Harmonic Minor |
| aug / aug7 | Whole Tone, Lydian Augmented / Altered |
| m6 | Dorian, Melodic Minor |
| sus4 | Mixolydian, Phrygian, Major Pentatonic |
| 6, 6/9 | Ionian, Lydian, Major Pentatonic |

Scales are transposed to the chord root and displayed with full note spellings. The display dynamically shows as many scales as fit the terminal height.

### Chord History (Breadcrumb)

- Integrated into the chord box bottom border: `└── Dm7 → G7 → Cmaj7 ──┘`
- A chord is committed after **400ms of stability** — filters out intermediate build-up states (C5→Cm→Cm7→Cm9 → only Cm9 appears)
- Also commits on note release for the final voicing
- **Sustain pedal changes** (press or release) act as chord boundaries — the current chord is committed immediately
- Up to 24 chords stored, display shows the most recent that fit the box width
- Uses the voicing with the most simultaneous notes (≥ 3)
- Consecutive duplicate chords are suppressed
- Press `c` to clear the history

### Piano Keyboard Visualization

- Realistic piano display below the chord box
- **White keys** — white background, highlighted green when held, yellow when sustained by pedal
- **Black keys** — dim `░░` pattern, highlighted green/yellow when active
- Thin separators at E-F and B-C boundaries (like a real keyboard)
- Range: C2-B5 (adaptive based on terminal width, 2-5 octaves)
- Adaptive height: 2 key rows + borders on tall terminals, 1 row on compact

### Dual Layer

Press `l` to layer a second voice on top of the active preset:
- Both voices play simultaneously on every key press
- Layer voice is slightly softer (velocity -20) so it doesn't overpower
- `L` cycles through 20 layer voices: Strings, Pads, Choir, Piano, Vibraphone, Winds, Brass
- Status bar shows `Layer:String Ensemble 1` when active

### Keyboard Split

Press `s` to split the keyboard:
- Notes **below the split point** (default: C4) play a bass/organ voice on a separate channel
- Notes **above the split point** play the active preset as normal
- `S` cycles through 12 split voices: Acoustic Bass, Electric Bass, Fretless, Synth Bass, Cello, Organ, Tuba, Trombone
- Status bar shows `Split:Acoustic Bass@C4` when active

### Arpeggiator

Press `a` to arpeggiate held notes:
- Plays the held chord notes in sequence at the current BPM
- `A` cycles patterns: **Up**, **Down**, **Up-Down**, **Random**
- `+`/`-` adjusts tempo in 10 BPM steps (range: 40-300 BPM)
- Multi-octave expansion (configurable)
- Status bar shows `Arp:Up 120bpm` when active

### Chord Freeze (Scale Practice Mode)

Press `f` to freeze the current chord for practicing scales:

1. Play a chord (≥ 3 notes, e.g. Dm7)
2. Press `f` — the chord sustains on a separate MIDI channel
3. Chord name, scale suggestions, and voicing info stay locked in the display
4. Play scales over the frozen chord — the analysis won't change
5. Press `f` again to release

The freeze uses the active preset's sound at reduced velocity (softer backing) with periodic re-trigger to keep the chord alive. A **❄ FREEZE** indicator appears in the status bar.

### Drone

- Play notes in the **top octave (C7-C8)** on your MIDI keyboard to trigger a drone
- Drone plays on a separate MIDI channel using a dedicated sustaining voice
- **26 drone voices**: organs, strings, pads, brass, choir — all sustain naturally
- Select voice with `<`/`>` keys or nanoKONTROL2 knob 7
- Toggle on/off with nanoKONTROL2 Play button, kill with `D` or Stop button
- Periodic re-trigger keeps the drone alive (every 6 seconds)
- Clean cutoff: All Sound Off + reverb/chorus/volume reset eliminates tail

### Bluetooth MIDI

- Press `b` to open the Bluetooth MIDI overlay
- Scan for BLE MIDI devices, pair, connect, disconnect, forget
- Saved device auto-reconnects with backoff (checks every 10s)
- Status indicator in the header bar (● green = connected)

---

## Presets

| Preset | GM Program | Sound | Character |
|--------|-----------|-------|-----------|
| `warm-shimmer` | #90 Warm Pad | Synth pad | Warm, wide, lush — deep reverb + chorus |
| `bowed-glass` | #93 Bowed Glass | Synth pad | Ethereal, glassy — max reverb |
| `halo-pad` | #95 Halo Pad | Synth pad | Airy, celestial |
| `atmosphere` | #100 Atmosphere | Synth pad | Spacey, evolving |
| `rhodes` | #5 Electric Piano 1 | Rhodes EP | Classic, warm — subtle reverb, gentle chorus |

### Preset Parameters

Each `.conf` file in `~/.config/midi-studio/presets/` controls:

```bash
PRESET_NAME="My Preset"     # Display name
GM_PROGRAM=89                # GM program number (0-indexed)
GAIN=0.6                     # Master volume (0.0-1.0)

# FluidSynth built-in reverb
REVERB_ROOM=0.9              # Room size (0.0-1.0)
REVERB_DAMP=0.1              # High-frequency damping (0.0-1.0)
REVERB_WIDTH=1.0             # Stereo width (0.0-1.0)
REVERB_LEVEL=0.7             # Reverb send level (0.0-1.0)

# FluidSynth built-in chorus
CHORUS_DEPTH=6.0             # Modulation depth (ms)
CHORUS_NR=5                  # Number of chorus voices (1-99)
CHORUS_LEVEL=0.6             # Chorus send level (0.0-1.0)
CHORUS_SPEED=0.4             # LFO rate in Hz
```

Note: FluidSynth's built-in reverb/chorus shapes the "dry" sound before it passes through Dragonfly Hall Reverb for the shimmer effect.

### Creating Custom Presets

1. Copy an existing preset: `cp ~/.config/midi-studio/presets/warm-shimmer.conf ~/.config/midi-studio/presets/my-sound.conf`
2. Edit the values — see [GM Program List](https://en.wikipedia.org/wiki/General_MIDI#Program_change_events) for sound numbers
3. The TUI picks up new presets on next start

---

## nanoKONTROL2 Controls

The KORG nanoKONTROL2 is automatically detected and used for hardware control.

| Control | CC | Function |
|---------|-----|----------|
| Fader 2 | CC 1 | Modulation wheel |
| Fader 8 | CC 7 | Master volume |
| Fader 1 | CC 0 | Scarlett Output volume (main mix) |
| Fader 3 | CC 2 | Scarlett Input volume (S90 ES / mic) |
| Fader 4 | CC 3 | Built-in Mic volume |
| Knob 7 | CC 22 | Drone voice select (0-127 → 26 voices) |
| Slider 7 | CC 6 | Drone voice select (alternative) |
| ◄◄ (Rewind) | CC 43 | Previous preset |
| ►► (Forward) | CC 44 | Next preset |
| ▶ (Play) | CC 41 | Toggle drone on/off |
| ■ (Stop) | CC 42 | Drone off |

The transport buttons (◄◄/►►) cycle through presets in both the standalone `midi-preset-switcher` and the TUI.

---

## Demo Recording

The `record-demo` script captures a complete demo session:

```bash
./record-demo              # Outputs to current directory
./record-demo ~/Videos     # Outputs to specified directory
```

Captures simultaneously:
- **Terminal** — asciinema recording (`.cast`)
- **Scarlett output** — FluidSynth + Dragonfly mix
- **Scarlett input** — Yamaha S90 ES direct sound

After recording, automatically mixes audio and combines with terminal into MP4 (requires `agg` and `ffmpeg`).

Press `q` in the TUI to stop recording.

---

## Auto-Recovery Watchdog

The `midi-shimmer` script includes a watchdog that monitors the audio chain:

- **Checks every 3 seconds** (configurable via `WATCHDOG_INTERVAL`)
- **Detects** when FluidSynth or Dragonfly processes crash or USB devices disconnect
- **Waits** up to 20 seconds for USB devices to reappear (keyboard + audio interface)
- **Restarts** the full audio chain automatically (FluidSynth → Dragonfly → JACK routing → preset)
- **Gives up** after 10 consecutive failed recovery attempts
- **Handles**: USB cable disconnects, USB hub resets, device power cycles

---

## Audio Routing Details

### PipeWire-JACK

All audio runs through PipeWire's JACK compatibility layer (`pw-jack`):

```
FluidSynth (JACK client: "fluidsynth")
  └─ left/right → Dragonfly Hall Reverb (JACK client)
                     └─ out_1/out_2 → Scarlett 2i4 (playback_FL/FR)
```

### Fallback

If no Focusrite Scarlett is detected, `midi-shimmer` automatically routes to the built-in audio output.

### MIDI Routing

```
Yamaha S90ES (USB-MIDI) → ALSA Sequencer → FluidSynth (alsa_seq driver)
nanoKONTROL2 (USB-MIDI) → ALSA Sequencer → midi-preset-switcher / TUI
```

FluidSynth connects to the ALSA sequencer with id `shimmer-fluid` and auto-connects to available MIDI inputs.

---

## Configuration

Edit `midi-shimmer` to change:

| Variable | Default | Description |
|----------|---------|-------------|
| `SOUNDFONT` | `/usr/share/sounds/sf2/FluidR3_GM.sf2` | Path to GM Soundfont |
| `SCARLETT_FL` | `Scarlett 2i4 Analog Surround 4.0:playback_FL` | Left JACK output port |
| `SCARLETT_FR` | `Scarlett 2i4 Analog Surround 4.0:playback_FR` | Right JACK output port |
| `WATCHDOG_INTERVAL` | `3` | Health check interval in seconds |

Adapt `SCARLETT_FL`/`SCARLETT_FR` to your audio interface's JACK port names. Find them with:

```bash
pw-jack jack_lsp
```

---

## Troubleshooting

### No sound after starting

1. Check that FluidSynth is running: `ps aux | grep shimmer-fluid`
2. Verify JACK routing: `pw-jack jack_lsp -c`
3. Ensure your keyboard is set to USB MIDI output (Yamaha S90ES: UTILITY → MIDI → IN/OUT = USB)

### S90ES not sending MIDI after USB reconnect

The S90ES reverts to MIDI-DIN output after USB disconnect. Manually set: **UTILITY → MIDI → IN/OUT = USB**

### USB bandwidth issues (iMac 2011)

The iMac 2011 USB controller has limited bandwidth. Connect the keyboard and audio interface to **different USB ports** (left vs. right side).

### Dragonfly won't start

Dragonfly requires a JACK server. Ensure PipeWire-JACK is active:

```bash
pw-jack jack_lsp  # Should list ports
```

## License

MIT
