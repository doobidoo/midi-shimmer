# MIDI Shimmer iOS Deployment Guide

This directory contains the source code for a custom, native iOS app designed to replicate the core synthesis and shimmer reverb effect of `midi-shimmer`. It runs with low-latency `AVAudioEngine` and native `CoreMIDI` support.

## Project Structure

Copy these files into your new Xcode project:
- [Presets.swift](file:///home/hkr/repositories/midi-shimmer/ios-app/MidiShimmer/Presets.swift) — Defines the preset configurations (program, reverb depth, shimmer feed).
- [AudioEngineManager.swift](file:///home/hkr/repositories/midi-shimmer/ios-app/MidiShimmer/AudioEngineManager.swift) — The native audio pipeline and MIDI receiver.
- [ContentView.swift](file:///home/hkr/repositories/midi-shimmer/ios-app/MidiShimmer/ContentView.swift) — The SwiftUI dark-mode interface with live monitors, preset selector, and DSP sliders.
- [MidiShimmerApp.swift](file:///home/hkr/repositories/midi-shimmer/ios-app/MidiShimmer/MidiShimmerApp.swift) — The Swift App Entry point.

---

## Step-by-Step Xcode Setup

### 1. Create the Xcode Project
1. Open Xcode on your Mac.
2. Select **File > New > Project...**
3. Choose **iOS > App** and click **Next**.
4. Set the project details:
   - **Product Name**: `MidiShimmer`
   - **Organization Identifier**: e.g., `com.yourname`
   - **Interface**: `SwiftUI`
   - **Language**: `Swift`
5. Click **Next** and save the project in a directory of your choice.

### 2. Copy the Code Files
1. Drag and drop the four Swift files from this directory (`MidiShimmer/`) into the Xcode Project Navigator on the left.
2. In the sheet that appears:
   - Check **"Copy items if needed"**.
   - Select **"Create groups"**.
   - Ensure the `MidiShimmer` target is checked under **"Add to targets"**.
3. Replace the default `ContentView.swift` and `MidiShimmerApp.swift` created by Xcode with the copied ones.

### 3. Add your SoundFont (.sf2) file
For the synthesizer to generate sound, you need to bundle a General MIDI SoundFont:
1. Locate your SoundFont file (e.g. `FluidR3_GM.sf2` or `MuseScore_General.sf2`).
2. Rename the file to one of the following recognized names, or modify the lookup array in `AudioEngineManager.locateSoundFont()`:
   - `FluidR3_GM.sf2`
   - `MuseScore_General_Full.sf2`
   - `MuseScore_General.sf2`
3. Drag the SoundFont file into the Xcode Project Navigator.
4. **Important**: Check **"Copy items if needed"** and ensure **"MidiShimmer"** target membership is selected.

### 4. Enable Background Audio (Critical for Live Playing)
To prevent the sound from muting when the screen locks or when switching to sheet music/chords apps:
1. In Xcode, click on the **MidiShimmer** project node at the top of the Project Navigator.
2. Select the **Signing & Capabilities** tab.
3. Click the **+ Capability** button in the top left.
4. Search for **Background Modes** and double-click to add it.
5. In the checklist that appears, check **Audio, AirPlay, and Picture in Picture**.

### 5. Deploy to Your iOS Device
1. Connect your iPad/iPhone to your Mac via USB-C.
2. In Xcode, select your connected device in the target device selector (next to the Play/Run button in the top toolbar).
3. Under **Signing & Capabilities**, make sure your **Apple Developer Account / Development Team** is selected.
4. Click the **Run** button (or press `Cmd + R`).
5. (If deploying for the first time) On your iOS device, go to **Settings > General > VPN & Device Management** and trust your Developer App profile.

---

## Hardware Hookup (iOS Live Rig)

Once the app is running on your iOS device:
1. Connect a **USB-C Hub** (ideally with Power Delivery to keep the device charged) to your iPad/iPhone.
2. Connect your **USB-MIDI keyboard** to one of the hub's ports.
3. Connect your **USB Audio Interface** (e.g., Focusrite Scarlett, or a class-compliant USB-C DAC/dongle) to another hub port.
4. Open the `MidiShimmer` app on iOS.
5. You should see your USB-MIDI device listed under **Connected Devices**.
6. Play notes! The audio will automatically route out of your USB-C Audio Interface at ultra-low latency (5ms buffer size).
