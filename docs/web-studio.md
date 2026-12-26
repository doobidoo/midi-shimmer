# MIDI Shimmer Web

The web instrument runs independently of the terminal setup.
Launch **MIDI Shimmer Web** or run `~/.local/bin/midi-shimmer-web`. Once started,
open [the live view](http://127.0.0.1:5000/) on the same computer. The service
only listens on loopback. Browser tabs share one instrument. Closing a tab
keeps the instrument playing. Avoid running the legacy player simultaneously.

## Playing

- **Geräte** selects one keyboard port and one stereo output. For a Yamaha S90 ES
  connected via USB use MIDI 1 and set the keyboard to USB MIDI. For a five-pin
  connection through the Scarlett select its MIDI input instead. Use **Testton**
  at a safe monitoring level. You can turn the sound off and keep Live open.
- **Klang** selects a preset and remembers each pair of levels. Volume affects
  only this synthesizer. At 50% the external Dragonfly reflections use their
  reference levels of 10 and 20. At 0% the internal preset effects still apply.
- **Live** shows the last 100 chords, keys, pedal and out-of-range notes.
  Use **Alle Töne aus** to stop stuck voices and reset pitch bend to center.
  If a cable was reconnected
  and a device is silent, select the empty input and then reselect the port.
- Use `systemctl --user stop midi-shimmer-web.service` to release all devices.
  Launch again from the menu. The original terminal installation remains separate.

## Fresh installation

Use a graphical user session with PipeWire, WirePlumber, PipeWire's JACK
compatibility layer, JACK client utilities, Python 3, Flask, python-rtmidi,
FluidSynth 2.x (libfluidsynth.so.3), Dragonfly Hall LV2 3.2.10, Jalv 1.10,
curl and xdg-open. The local Kalam fonts are distributed with their OFL license.

On Arch the additional packages are `python-flask python-rtmidi fluidsynth
dragonfly-reverb-lv2 jalv jack-example-tools`. On Omarchy the launcher can also
load the matching packages from a user-only runtime under
`~/.local/share/midi-shimmer/runtime/usr`. Refresh this runtime when the system
Python minor version changes. On Ubuntu, the launcher prefers the user copy
of Jalv 1.10 under `~/.local/share/midi-shimmer/hall/bin` if present. Its 1.8
system host failed the reverb control test. Keep the system JACK compatibility
layer in both cases.

Place MuseScore_General_Full.sf2 under `~/.local/share/midi-shimmer/soundfonts/`
or use the existing file under `/usr/share/sounds/sf2/`. This file is external
to the repository. Existing matching presets in `~/.config/midi-studio/presets`
take priority over the six bundled presets. The browser writes its own settings
to `~/.config/midi-shimmer/settings.json`.

Run `linux/install-web` once from a permanent checkout. It creates a new
application menu entry, launcher and user service, then starts the service.
It refuses to overwrite an existing installation. For diagnostics run
`systemctl --user status midi-shimmer-web.service` and
`journalctl --user -u midi-shimmer-web.service -n 30`.

## Verification

Run `python3 -B -m unittest discover -s tests` with Flask available, then
`node --test tests/studio_ui.test.cjs` with jsdom on the Node module path.
In a live session check `curl -fsS http://127.0.0.1:5000/api/state` and
`pw-jack jack_lsp -c`. The two synth channels feed only Dragonfly.
Listen for the selected output, sustain release, smooth level changes and
the effect tail. A software test cannot verify the physical speaker chain.
