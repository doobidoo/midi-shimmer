# MIDI Shimmer Web Implementation Plan

> **For agentic workers:** Use superpowers:subagent-driven-development. Track each task with checkboxes.

**Goal** Run the approved browser instrument on both iMacs without changing the previous launch path.

**Architecture** One loopback Flask server with a single Studio model, ALSA MIDI reader and JACK audio backend. A new standalone frontend owns display and controls.

**Tech Stack** Python 3, Flask, python-rtmidi, FluidSynth, PipeWire-JACK, Jalv, Dragonfly Hall LV2, HTML/CSS/JS.

**Spec** docs/superpowers/specs/2026-12-26-midi-shimmer-web-design.md

## Global constraints
Keep six presets, C1 to B6 with off-range reporting, last 100 chords, 48 kHz, local port 5000, offline UI and original Linux tools. No writes to legacy settings.

## Review focus
Handle duplicate tabs, disappearing ports, malformed inputs, panic with pedal down and no MIDI keyboard. Test each condition in its owning component.

## Interfaces
GET /api/state returns JSON {chord,history,held,sustained,presets:[string],preset,volume,hall,inputs:[string],outputs:[string],input,output,audio:boolean,ready:boolean,error:string}. Names are strings, empty string means none. Numbers are integers 0..100. POST /api/control accepts JSON {action,value} for preset, volume, hall, input, output, audio (boolean) or {action} for panic, reset, refresh, test. Reply is the complete state or {error} with non-200 response. GET /api/chord retains the previous four fields.

### 1. UI
- [ ] Create browser checks for all three views, no MIDI and duplicate tabs. Run against missing page.
- [ ] Build studio_web/index.html from the accepted prototype with local assets. Poll state at 100 ms. Test with mocked HTTP then on both hosts.

### 2. MIDI and chord analysis
- [ ] Write tests/test_performance.py for pedal, retrigger, high notes, disconnect, filtered program and panic. Verify failure.
- [ ] Implement shimmer/performance.py. Performance(send) has feed(message), clear() and snapshot() for chord/history/held/sustained. MidiInput(feed) has ports(), select(name) and close(). Run unit tests.

### 3. Audio engine
- [ ] Write tests/test_engine.py for missing ports, changes, broken chains and MIDI panic. Verify failure.
- [ ] Implement shimmer/engine.py. Engine(soundfont) has outputs(), start(output), apply(preset,volume,hall), send(message), panic(), healthy() and stop(). Use exact output names, dict preset with uppercase keys and numeric values. Verify real Linux audio graph and process teardown.

### 4. Studio and deployment
- [ ] Test JSON control, invalid requests, persistent controls, device loss, single instance. Implement shimmer/app.py and launch scripts.
- [ ] Install verified user dependencies, soundfont, separate desktop launcher and systemd user service. Run unittest discovery, HTTP and browser checks, JACK inspection and finite test signal verification without touching legacy projects. Record results and remaining instrument checks.
