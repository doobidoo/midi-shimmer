import Foundation

struct Preset: Identifiable, Hashable {
    let id = UUID()
    let name: String
    let program: UInt8 // GM Program number (0-127)
    let normalReverbWet: Float // 0 to 100
    let shimmerReverbWet: Float // 0 to 100
    let delayFeedback: Float // 0 to 100
    let delayTime: TimeInterval // in seconds
    
    func hash(into hasher: inout Hasher) {
        hasher.combine(id)
    }
    
    static func == (lhs: Preset, rhs: Preset) -> Bool {
        return lhs.id == rhs.id
    }
}

struct PresetList {
    static let presets: [Preset] = [
        Preset(
            name: "Warm Shimmer",
            program: 89, // Warm Pad
            normalReverbWet: 30.0,
            shimmerReverbWet: 80.0,
            delayFeedback: 60.0,
            delayTime: 0.35
        ),
        Preset(
            name: "Atmosphere",
            program: 99, // Atmosphere
            normalReverbWet: 40.0,
            shimmerReverbWet: 90.0,
            delayFeedback: 70.0,
            delayTime: 0.45
        ),
        Preset(
            name: "Bowed Glass",
            program: 92, // Bowed Glass
            normalReverbWet: 25.0,
            shimmerReverbWet: 75.0,
            delayFeedback: 50.0,
            delayTime: 0.28
        ),
        Preset(
            name: "Halo Pad",
            program: 94, // Halo Pad
            normalReverbWet: 30.0,
            shimmerReverbWet: 85.0,
            delayFeedback: 65.0,
            delayTime: 0.40
        ),
        Preset(
            name: "Rhodes Shimmer",
            program: 4, // Rhodes/E-Piano 1
            normalReverbWet: 20.0,
            shimmerReverbWet: 70.0,
            delayFeedback: 55.0,
            delayTime: 0.32
        ),
        Preset(
            name: "French Horn Pad",
            program: 60, // French Horn (often used in pads)
            normalReverbWet: 35.0,
            shimmerReverbWet: 70.0,
            delayFeedback: 45.0,
            delayTime: 0.30
        )
    ]
}
