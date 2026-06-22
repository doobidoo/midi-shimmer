import SwiftUI

struct ContentView: View {
    @StateObject private var audioManager = AudioEngineManager()
    
    // For local customization of the loaded preset
    @State private var normalReverbMix: Float = 30.0
    @State private var shimmerReverbMix: Float = 80.0
    @State private var delayFeedback: Float = 60.0
    
    var body: some View {
        ZStack {
            // Ambient Dark Gradient Background
            LinearGradient(
                gradient: Gradient(colors: [
                    Color(red: 0.05, green: 0.05, blue: 0.08),
                    Color(red: 0.1, green: 0.08, blue: 0.15),
                    Color(red: 0.07, green: 0.05, blue: 0.12)
                ]),
                startPoint: .topLeading,
                endPoint: .bottomTrailing
            )
            .ignoresSafeArea()
            
            // Decorative background glowing orbs (ambient glassmorphism look)
            VStack {
                HStack {
                    Circle()
                        .fill(Color.blue.opacity(0.12))
                        .frame(width: 250, height: 250)
                        .blur(radius: 80)
                        .offset(x: -50, y: -50)
                    Spacer()
                    Circle()
                        .fill(Color.purple.opacity(0.12))
                        .frame(width: 200, height: 200)
                        .blur(radius: 60)
                        .offset(x: 50, y: 50)
                }
                Spacer()
            }
            
            ScrollView(.vertical, showsIndicators: false) {
                VStack(spacing: 24) {
                    
                    // --- HEADER ---
                    HStack {
                        VStack(alignment: .leading, spacing: 4) {
                            Text("MIDI SHIMMER")
                                .font(.system(size: 26, weight: .black, design: .rounded))
                                .foregroundColor(.white)
                            Text("iOS Synthesizer Setup")
                                .font(.subheadline)
                                .foregroundColor(.gray)
                        }
                        Spacer()
                        
                        // Engine Toggle / Status Indicator
                        Button(action: {
                            if audioManager.isRunning {
                                audioManager.engine.stop()
                                audioManager.isRunning = false
                            } else {
                                audioManager.start()
                            }
                        }) {
                            HStack(spacing: 8) {
                                Circle()
                                    .fill(audioManager.isRunning ? Color.green : Color.red)
                                    .frame(width: 10, height: 10)
                                    .shadow(color: audioManager.isRunning ? .green : .red, radius: 4)
                                    .scaleEffect(audioManager.isRunning ? 1.2 : 1.0)
                                    .animation(audioManager.isRunning ? .easeInOut(duration: 0.8).repeatForever(autoreverses: true) : .default, value: audioManager.isRunning)
                                
                                Text(audioManager.isRunning ? "ACTIVE" : "OFFLINE")
                                    .font(.system(.caption, design: .monospaced))
                                    .fontWeight(.bold)
                                    .foregroundColor(.white)
                            }
                            .padding(.vertical, 8)
                            .padding(.horizontal, 14)
                            .background(Color.white.opacity(0.08))
                            .cornerRadius(20)
                            .overlay(
                                RoundedRectangle(cornerRadius: 20)
                                    .stroke(audioManager.isRunning ? Color.green.opacity(0.4) : Color.red.opacity(0.4), lineWidth: 1)
                            )
                        }
                    }
                    .padding(.top, 16)
                    
                    // --- MIDI MONITOR PANEL ---
                    VStack(alignment: .leading, spacing: 14) {
                        HStack {
                            Image(systemName: "keyboard")
                                .foregroundColor(.blue)
                            Text("MIDI STATUS")
                                .font(.system(.caption, design: .monospaced))
                                .fontWeight(.bold)
                                .foregroundColor(.gray)
                            
                            Spacer()
                            
                            // Glowing Virtual MIDI LED
                            HStack(spacing: 6) {
                                Text("MIDI IN")
                                    .font(.system(size: 10, design: .monospaced))
                                    .foregroundColor(.gray)
                                Circle()
                                    .fill(audioManager.midiActivity ? Color.cyan : Color.gray.opacity(0.3))
                                    .frame(width: 8, height: 8)
                                    .shadow(color: audioManager.midiActivity ? .cyan : .clear, radius: 6)
                                    .animation(.easeOut(duration: 0.05), value: audioManager.midiActivity)
                            }
                        }
                        
                        Divider().background(Color.white.opacity(0.1))
                        
                        // Last Note Display
                        HStack {
                            VStack(alignment: .leading, spacing: 4) {
                                Text("LAST NOTE")
                                    .font(.system(size: 10))
                                    .foregroundColor(.gray)
                                Text(audioManager.lastReceivedNote)
                                    .font(.system(size: 32, weight: .bold, design: .monospaced))
                                    .foregroundColor(audioManager.midiActivity ? .cyan : .white)
                                    .scaleEffect(audioManager.midiActivity ? 1.05 : 1.0)
                                    .animation(.spring(response: 0.15, dampingFraction: 0.5), value: audioManager.midiActivity)
                            }
                            
                            Spacer()
                            
                            VStack(alignment: .trailing, spacing: 4) {
                                Text("VELOCITY")
                                    .font(.system(size: 10))
                                    .foregroundColor(.gray)
                                Text(audioManager.lastReceivedVelocity > 0 ? "\(audioManager.lastReceivedVelocity)" : "---")
                                    .font(.system(size: 32, weight: .bold, design: .monospaced))
                                    .foregroundColor(audioManager.midiActivity ? .cyan : .white)
                            }
                        }
                        
                        // Connected Devices List
                        VStack(alignment: .leading, spacing: 6) {
                            Text("INPUT DEVICES:")
                                .font(.system(size: 9))
                                .foregroundColor(.gray)
                            
                            if audioManager.connectedDevices.isEmpty {
                                Text("No USB-C Keyboard detected. Connect controller.")
                                    .font(.caption)
                                    .italic()
                                    .foregroundColor(.orange)
                            } else {
                                ForEach(audioManager.connectedDevices, id: \.self) { device in
                                    HStack {
                                        Image(systemName: "checkmark.circle.fill")
                                            .foregroundColor(.green)
                                            .font(.caption)
                                        Text(device)
                                            .font(.caption)
                                            .foregroundColor(.white.opacity(0.85))
                                    }
                                }
                            }
                        }
                    }
                    .padding(20)
                    .background(Color.white.opacity(0.04))
                    .cornerRadius(18)
                    .overlay(
                        RoundedRectangle(cornerRadius: 18)
                            .stroke(Color.white.opacity(0.08), lineWidth: 1)
                    )
                    
                    // --- PRESETS SYSTEM ---
                    VStack(alignment: .leading, spacing: 14) {
                        HStack {
                            Image(systemName: "slider.horizontal.3")
                                .foregroundColor(.purple)
                            Text("SOUND PRESETS")
                                .font(.system(.caption, design: .monospaced))
                                .fontWeight(.bold)
                                .foregroundColor(.gray)
                        }
                        
                        LazyVGrid(columns: [GridItem(.flexible()), GridItem(.flexible())], spacing: 14) {
                            ForEach(PresetList.presets) { preset in
                                Button(action: {
                                    audioManager.applyPreset(preset)
                                    // Sync sliders to selected preset
                                    normalReverbMix = preset.normalReverbWet
                                    shimmerReverbMix = preset.shimmerReverbWet
                                    delayFeedback = preset.delayFeedback
                                }) {
                                    VStack(alignment: .leading, spacing: 8) {
                                        Text(preset.name)
                                            .font(.system(.body, design: .rounded))
                                            .fontWeight(.bold)
                                            .foregroundColor(.white)
                                            .multilineTextAlignment(.leading)
                                        
                                        Text("GM Program #\(preset.program + 1)")
                                            .font(.system(size: 11, design: .monospaced))
                                            .foregroundColor(.gray)
                                    }
                                    .padding(16)
                                    .frame(maxWidth: .infinity, minHeight: 90, alignment: .leading)
                                    .background(
                                        audioManager.activePreset.id == preset.id ?
                                        Color.purple.opacity(0.2) : Color.white.opacity(0.03)
                                    )
                                    .cornerRadius(14)
                                    .overlay(
                                        RoundedRectangle(cornerRadius: 14)
                                            .stroke(
                                                audioManager.activePreset.id == preset.id ?
                                                Color.purple.opacity(0.7) : Color.white.opacity(0.08),
                                                lineWidth: 1.5
                                            )
                                    )
                                    .shadow(color: audioManager.activePreset.id == preset.id ? Color.purple.opacity(0.2) : Color.clear, radius: 8)
                                    .scaleEffect(audioManager.activePreset.id == preset.id ? 1.02 : 1.0)
                                    .animation(.spring(response: 0.2, dampingFraction: 0.6), value: audioManager.activePreset)
                                }
                                .buttonStyle(PlainButtonStyle())
                            }
                        }
                    }
                    
                    // --- LIVE EFFECTS MIXER ---
                    VStack(alignment: .leading, spacing: 20) {
                        HStack {
                            Image(systemName: "waveform.path")
                                .foregroundColor(.cyan)
                            Text("LIVE DSP TWEAKS")
                                .font(.system(.caption, design: .monospaced))
                                .fontWeight(.bold)
                                .foregroundColor(.gray)
                        }
                        
                        Divider().background(Color.white.opacity(0.1))
                        
                        // Slider 1: Normal Hall Mix
                        VStack(alignment: .leading, spacing: 6) {
                            HStack {
                                Text("Normal Reverb Mix")
                                    .font(.caption)
                                    .foregroundColor(.white.opacity(0.8))
                                Spacer()
                                Text("\(Int(normalReverbMix))%")
                                    .font(.system(.caption, design: .monospaced))
                                    .foregroundColor(.cyan)
                            }
                            Slider(value: $normalReverbMix, in: 0...100, onEditingChanged: { _ in
                                audioManager.reverbNormal.wetDryMix = normalReverbMix
                            })
                            .accentColor(.cyan)
                        }
                        
                        // Slider 2: Shimmer Reverb Mix
                        VStack(alignment: .leading, spacing: 6) {
                            HStack {
                                Text("Shimmer Hall Mix")
                                    .font(.caption)
                                    .foregroundColor(.white.opacity(0.8))
                                Spacer()
                                Text("\(Int(shimmerReverbMix))%")
                                    .font(.system(.caption, design: .monospaced))
                                    .foregroundColor(.purple)
                            }
                            Slider(value: $shimmerReverbMix, in: 0...100, onEditingChanged: { _ in
                                audioManager.reverbShimmer.wetDryMix = shimmerReverbMix
                            })
                            .accentColor(.purple)
                        }
                        
                        // Slider 3: Feedback Loops
                        VStack(alignment: .leading, spacing: 6) {
                            HStack {
                                Text("Shimmer Delay Feedback")
                                    .font(.caption)
                                    .foregroundColor(.white.opacity(0.8))
                                Spacer()
                                Text("\(Int(delayFeedback))%")
                                    .font(.system(.caption, design: .monospaced))
                                    .foregroundColor(.pink)
                            }
                            Slider(value: $delayFeedback, in: 0...100, onEditingChanged: { _ in
                                audioManager.delay.feedback = delayFeedback
                            })
                            .accentColor(.pink)
                        }
                    }
                    .padding(20)
                    .background(Color.white.opacity(0.04))
                    .cornerRadius(18)
                    .overlay(
                        RoundedRectangle(cornerRadius: 18)
                            .stroke(Color.white.opacity(0.08), lineWidth: 1)
                    )
                    .padding(.bottom, 32)
                }
                .padding(.horizontal, 20)
            }
        }
    }
}

struct ContentView_Previews: PreviewProvider {
    static var previews: some View {
        ContentView()
    }
}
