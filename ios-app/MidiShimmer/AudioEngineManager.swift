import Foundation
import AVFoundation
import CoreMIDI
import Combine

class AudioEngineManager: ObservableObject {
    @Published var activePreset: Preset
    @Published var isRunning: Bool = false
    @Published var connectedDevices: [String] = []
    @Published var lastReceivedNote: String = "---"
    @Published var lastReceivedVelocity: UInt8 = 0
    @Published var midiActivity: Bool = false
    
    let engine = AVAudioEngine()
    let sampler = AVAudioUnitSampler()
    
    // FX Nodes
    let samplerMixer = AVAudioMixerNode()
    let reverbNormal = AVAudioUnitReverb()
    let pitchShifter = AVAudioUnitTimePitch()
    let delay = AVAudioUnitDelay()
    let reverbShimmer = AVAudioUnitReverb()
    let finalMixer = AVAudioMixerNode()
    
    private var midiClient = MIDIClientRef()
    private var inputPort = MIDIPortRef()
    private var soundfontURL: URL?
    
    init() {
        self.activePreset = PresetList.presets.first!
        setupAudioEngine()
        setupMIDI()
        
        // Search for a soundfont in the bundle
        self.soundfontURL = locateSoundFont()
        
        // Start engine
        start()
        
        // Load initial preset instrument
        applyPreset(self.activePreset)
    }
    
    private func locateSoundFont() -> URL? {
        for ext in ["sf2", "SF2"] {
            if let url = Bundle.main.url(forResource: "FluidR3_GM", withExtension: ext) { return url }
            if let url = Bundle.main.url(forResource: "MuseScore_General_Full", withExtension: ext) { return url }
            if let url = Bundle.main.url(forResource: "MuseScore_General", withExtension: ext) { return url }
            if let urls = Bundle.main.urls(forResourcesWithExtension: ext, subdirectory: nil), !urls.isEmpty {
                return urls[0]
            }
        }
        return nil
    }
    
    private func setupAudioEngine() {
        engine.attach(sampler)
        engine.attach(samplerMixer)
        engine.attach(reverbNormal)
        engine.attach(pitchShifter)
        engine.attach(delay)
        engine.attach(reverbShimmer)
        engine.attach(finalMixer)
        
        // Configure Pitch Shifter (+1 Octave)
        pitchShifter.pitch = 1200.0 // cents
        
        // Configure normal reverb space
        reverbNormal.loadFactoryPreset(.largeHall)
        
        // Configure shimmer reverb space
        reverbShimmer.loadFactoryPreset(.cathedral)
        
        let format = engine.outputNode.outputFormat(forBus: 0)
        
        // Sampler -> SamplerMixer (splits dry/normal reverb path and shimmer path)
        engine.connect(sampler, to: samplerMixer, format: format)
        
        // SamplerMixer -> ReverbNormal -> FinalMixer
        engine.connect(samplerMixer, to: reverbNormal, format: format)
        engine.connect(reverbNormal, to: finalMixer, format: format)
        
        // SamplerMixer -> PitchShifter -> Delay -> ReverbShimmer -> FinalMixer
        engine.connect(samplerMixer, to: pitchShifter, format: format)
        engine.connect(pitchShifter, to: delay, format: format)
        engine.connect(delay, to: reverbShimmer, format: format)
        engine.connect(reverbShimmer, to: finalMixer, format: format)
        
        // FinalMixer -> Output
        engine.connect(finalMixer, to: engine.outputNode, format: format)
        
        // Set basic mixer output volumes
        samplerMixer.outputVolume = 0.8
        finalMixer.outputVolume = 1.0
    }
    
    func start() {
        do {
            // Configure iOS Audio Session for low-latency playback
            let session = AVAudioSession.sharedInstance()
            try session.setCategory(.playAndRecord, options: [.defaultToSpeaker, .allowBluetooth, .mixWithOthers])
            try session.setPreferredIOBufferDuration(0.005) // 5ms buffer for low latency
            try session.setActive(true)
            
            try engine.start()
            isRunning = true
            print("AVAudioEngine successfully started.")
        } catch {
            print("Failed to start AVAudioEngine: \(error)")
            isRunning = false
        }
    }
    
    func applyPreset(_ preset: Preset) {
        self.activePreset = preset
        
        // 1. Load soundbank instrument
        if let sfURL = soundfontURL {
            do {
                // Bank 121 (0x79) is the General MIDI Melodic bank, program is 0-127
                try sampler.loadSoundBankInstrument(at: sfURL, program: preset.program, bankMSB: 121, bankLSB: 0)
                print("Loaded SoundFont program \(preset.program): \(preset.name)")
            } catch {
                print("Failed to load SoundFont program \(preset.program): \(error)")
            }
        } else {
            print("Warning: No SoundFont (.sf2) found in bundle. Please drag & drop one into your Xcode project.")
        }
        
        // 2. Set wet/dry mixes for normal and shimmer FX paths
        reverbNormal.wetDryMix = preset.normalReverbWet
        
        // 3. Set delay/shimmer feedback loop
        delay.delayTime = preset.delayTime
        delay.feedback = preset.delayFeedback
        delay.wetDryMix = 100.0 // Always 100% wet for delay in the shimmer branch
        
        reverbShimmer.wetDryMix = preset.shimmerReverbWet
    }
    
    // --- MIDI Setup ---
    
    private func setupMIDI() {
        var client = MIDIClientRef()
        let clientStatus = MIDIClientCreateWithBlock("MidiShimmerClient" as CFString, &client) { [weak self] notification in
            DispatchQueue.main.async {
                self?.connectAllMIDISources()
            }
        }
        if clientStatus != noErr {
            print("Error creating MIDI Client: \(clientStatus)")
            return
        }
        self.midiClient = client
        
        var port = MIDIPortRef()
        let portStatus = MIDIInputPortCreateWithBlock(midiClient, "MidiShimmerInputPort" as CFString, &port) { [weak self] packetList, connectionSrcConRef in
            guard let self = self else { return }
            let packets = packetList.pointee
            var packet = packets.packet
            
            for _ in 0..<packets.numPackets {
                self.handleMIDIPacket(packet)
                packet = MIDIPacketNext(&packet).pointee
            }
        }
        if portStatus != noErr {
            print("Error creating MIDI Port: \(portStatus)")
            return
        }
        self.inputPort = port
        
        connectAllMIDISources()
    }
    
    private func connectAllMIDISources() {
        let sourceCount = MIDIGetNumberOfSources()
        var devices: [String] = []
        
        for i in 0..<sourceCount {
            let source = MIDIGetSource(i)
            
            var nameRef: CFString?
            MIDIObjectGetStringProperty(source, kMIDIPropertyDisplayName, &nameRef)
            let deviceName = (nameRef as String?) ?? "Unknown Device"
            devices.append(deviceName)
            
            MIDIPortConnectSource(inputPort, source, nil)
        }
        
        self.connectedDevices = devices
        print("Connected MIDI Devices: \(devices)")
    }
    
    private func handleMIDIPacket(_ packet: MIDIPacket) {
        let length = Int(packet.length)
        if length == 0 { return }
        
        var data = packet.data
        let bytes = withUnsafePointer(to: &data) { ptr -> [UInt8] in
            let rawPtr = UnsafeRawPointer(ptr)
            let typedPtr = rawPtr.bindMemory(to: UInt8.self, capacity: length)
            return Array(UnsafeBufferPointer(start: typedPtr, count: length))
        }
        
        var i = 0
        while i < bytes.count {
            let status = bytes[i]
            
            // Skip real-time MIDI messages (e.g. clock 0xF8, active sensing 0xFE, reset 0xFF)
            if status >= 0xF8 {
                i += 1
                continue
            }
            
            let messageType = status & 0xF0
            
            if messageType == 0x90 || messageType == 0x80 { // Note On / Note Off
                guard i + 2 < bytes.count else { break }
                let note = bytes[i+1]
                let velocity = bytes[i+2]
                
                sampler.sendMIDIEvent(status, data1: note, data2: velocity)
                
                if messageType == 0x90 && velocity > 0 {
                    let noteName = midiNoteToName(note)
                    DispatchQueue.main.async {
                        self.lastReceivedNote = noteName
                        self.lastReceivedVelocity = velocity
                        self.triggerMIDIActivity()
                    }
                }
                i += 3
            } else if messageType == 0xA0 || messageType == 0xB0 || messageType == 0xE0 { // Polyphonic Key Pressure, CC, Pitch Bend
                guard i + 2 < bytes.count else { break }
                let data1 = bytes[i+1]
                let data2 = bytes[i+2]
                sampler.sendMIDIEvent(status, data1: data1, data2: data2)
                i += 3
            } else if messageType == 0xC0 || messageType == 0xD0 { // Program Change, Channel Pressure
                guard i + 1 < bytes.count else { break }
                let data1 = bytes[i+1]
                sampler.sendMIDIEvent(status, data1: data1)
                i += 2
            } else {
                i += 1
            }
        }
    }
    
    private func triggerMIDIActivity() {
        self.midiActivity = true
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.08) {
            self.midiActivity = false
        }
    }
    
    private func midiNoteToName(_ note: UInt8) -> String {
        let notes = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
        let octave = Int(note) / 12 - 1
        let noteName = notes[Int(note) % 12]
        return "\(noteName)\(octave)"
    }
}
