import SwiftUI

enum Theme {
    static let background = Color(red: 0.059, green: 0.059, blue: 0.059)
    static let surface = Color(red: 0.11, green: 0.11, blue: 0.11)
    static let surface2 = Color(red: 0.153, green: 0.153, blue: 0.153)
    static let muted = Color(white: 0.67)
    static let accent = Color(red: 0.898, green: 0.282, blue: 0.302)

    static let avatarColors: [Color] = [
        Color(hex: "#e5484d"), Color(hex: "#f76b15"), Color(hex: "#ffc53d"), Color(hex: "#30a46c"),
        Color(hex: "#12a594"), Color(hex: "#0090ff"), Color(hex: "#6e56cf"), Color(hex: "#d6409f"),
    ]
}

extension Color {
    init(hex: String) {
        var s = hex.trimmingCharacters(in: .whitespaces)
        if s.hasPrefix("#") { s.removeFirst() }
        var value: UInt64 = 0
        Scanner(string: s).scanHexInt64(&value)
        let r = Double((value >> 16) & 0xff) / 255
        let g = Double((value >> 8) & 0xff) / 255
        let b = Double(value & 0xff) / 255
        self.init(red: r, green: g, blue: b)
    }
}

enum Format {
    static func duration(_ seconds: Int?) -> String {
        guard let seconds, seconds > 0 else { return "" }
        let h = seconds / 3600, m = (seconds % 3600) / 60, s = seconds % 60
        return h > 0 ? String(format: "%d:%02d:%02d", h, m, s) : String(format: "%d:%02d", m, s)
    }

    static func watchedFraction(_ card: VideoCard) -> Double {
        if card.completed { return 1 }
        guard let p = card.positionSec, let d = card.durationSec, d > 0 else { return 0 }
        return min(Double(p) / Double(d), 1)
    }
}

struct AvatarView: View {
    let id: Int
    let name: String
    let avatar: String?
    var size: CGFloat = 40

    var body: some View {
        let isEmoji = (avatar?.count ?? 0) > 0 && (avatar?.count ?? 0) <= 2
        ZStack {
            Circle().fill(Theme.avatarColors[abs(id) % Theme.avatarColors.count])
            Text(isEmoji ? (avatar ?? "") : String(name.prefix(1)).uppercased())
                .font(.system(size: size * (isEmoji ? 0.55 : 0.42), weight: .semibold))
                .foregroundColor(.white)
        }
        .frame(width: size, height: size)
        .accessibilityHidden(true)
    }
}
