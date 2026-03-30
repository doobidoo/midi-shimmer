# Changelog

## v0.5.1 (2026-03-30)

### Improvements
- **Sustain pedal triggers chord breadcrumb** — Pressing or releasing the sustain pedal now commits the current chord to the breadcrumb history, treating pedal changes as chord boundaries. Consecutive duplicate suppression still applies

## v0.5.0 (2026-03-21)

### New Features
- **Piano keyboard visualization** — Realistic piano display below chord box showing held (green) and sustained (yellow) notes, with white/black key distinction using background colors
- **Drone voice selector** — 26 sustaining GM voices (organs, strings, pads, brass, choir) selectable via `<`/`>` keys or nanoKONTROL2 knob/slider 7
- **nanoKONTROL2 drone control** — Play button toggles drone on/off, Stop kills drone, knob 7 selects drone voice (MainStage-style workflow)
- **Chord history breadcrumb** — Integrated into chord box bottom border, shows full progression history
- **Version display** — Version number shown in TUI title bar
- **Demo recorder** — `record-demo` script captures terminal (asciinema) + audio (Scarlett output mix + S90 ES input) and combines into MP4
- **Clear history** — `c` key resets chord breadcrumb

- **Chord Freeze** — `f` key freezes the current chord: sustains it on a separate channel while locking chord name, scales, and voicing display. Practice scales over a held chord, press `f` again to release
- **Dual Layer** — `l` toggles a second voice playing simultaneously (Strings, Pads, Piano, etc.). `L` cycles through 20 layer voices. Separate MIDI channel with slightly reduced velocity
- **Keyboard Split** — `s` toggles split mode: notes below split point (default C4) play a bass/organ voice. `S` cycles through 12 split voices. 12 bass/low-register voices
- **Arpeggiator** — `a` toggles arpeggiator: plays held notes in sequence. `A` cycles patterns (Up/Down/Up-Down/Random). `+`/`-` adjusts BPM (40-300). Multi-octave expansion
- **Extended scale suggestions** — Aebersold-style: Blues, Pentatonic (major/minor), Bebop (Dominant/Dorian/Major), Phrygian, Phrygian Dominant, Mixolydian b6, Lydian Augmented. Dynamic display shows all scales that fit the terminal
- **Bluetooth MIDI** — `b` key opens BLE MIDI overlay: scan, pair, connect, disconnect, forget. Auto-reconnect with backoff. Status indicator in header bar
- **Audio Mixer** — Visual mixer bar at bottom of TUI showing PipeWire volumes (Scarlett Out, Scarlett In, Built-in Mic, FluidSynth). nanoKONTROL2 faders 1/3/4 control volumes via wpctl. Auto-discovers PipeWire node IDs at startup. Polls every 2s
- **`.gitignore`** — Excludes recordings and pycache from repo

### Improvements
- **Smarter chord history** — Chords must be stable for 400ms before being added to breadcrumb; filters out intermediate build-up states (C5→Cm→Cm7→Cm9 now just shows Cm9)
- **Longer history buffer** — Up to 24 chords stored, display fills available box width
- **Clean drone cutoff** — All Sound Off + Reverb/Chorus/Volume reset on drone stop, eliminates lingering shimmer tail
- **Adaptive keyboard height** — 2 upper rows with borders on tall terminals, 1 row without borders on compact (24-line) terminals

## v0.4.0

### Features
- Dual-font ASCII chord display (dos_rebel root + ansi_shadow quality)
- Voices/preset list with selection markers
- Sustain pedal support (CC 64)
- Drone zone (top octave C7-C8)
- MuseScore soundfont support
- Big ASCII art chord rendering with pyfiglet

## v0.3.0

### Features
- Voicing analysis (fatness, density, doublings)
- Upper-structure slash chord detection
- Scale suggestions (Dorian, Mixolydian, Altered, etc.)
- MIDI activity meter
- Chord alternatives display

## v0.2.0

### Features
- Real-time chord analysis (60+ chord types)
- Static chord box with stable layout
- nanoKONTROL2 preset switching
- FluidSynth/Dragonfly status monitoring
- JACK auto-reconnect

## v0.1.0

### Initial Release
- FluidSynth + Dragonfly Hall Reverb setup
- PipeWire-JACK routing
- Terminal UI with curses
- Preset management (6 presets)
