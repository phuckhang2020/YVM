import SwiftUI

/// Big-key number pad. Submits automatically at 6 digits, or with OK for 4-5 digits.
struct PinPadSheet: View {
    let profile: ProfilePublic
    let busy: Bool
    let error: String?
    let onSubmit: (String) -> Void

    @Environment(\.dismiss) private var dismiss
    @State private var pin = ""
    private let maxLength = 6
    private let minLength = 4

    var body: some View {
        VStack(spacing: 20) {
            HStack {
                Text(L("pin.title", ["name": profile.name])).font(.headline)
                Spacer()
                Button { dismiss() } label: {
                    Image(systemName: "xmark").font(.headline).foregroundColor(Theme.muted)
                }
                .accessibilityLabel(L("common.close"))
            }

            HStack(spacing: 12) {
                ForEach(0..<maxLength, id: \.self) { i in
                    Circle()
                        .strokeBorder(i < minLength || i < pin.count ? Color(white: 0.67) : Color(white: 0.3), lineWidth: 2)
                        .background(Circle().fill(i < pin.count ? Color.white : Color.clear))
                        .frame(width: 14, height: 14)
                }
            }
            .accessibilityLabel(L("pin.entered", ["n": pin.count]))

            Text(error ?? " ").font(.footnote).foregroundColor(Theme.accent).frame(height: 18)

            LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 12), count: 3), spacing: 12) {
                ForEach(["1", "2", "3", "4", "5", "6", "7", "8", "9"], id: \.self) { d in key(d) { press(d) } }
                key(nil, systemImage: "delete.left") { if !pin.isEmpty { pin.removeLast() } }
                key("0") { press("0") }
                key("OK", accent: true) { onSubmit(pin) }
                    .disabled(pin.count < minLength || busy)
                    .opacity(pin.count < minLength || busy ? 0.4 : 1)
            }
        }
        .padding(24)
        .background(Theme.surface.ignoresSafeArea())
        .onChange(of: error) { newValue in
            if newValue != nil { pin = "" }
        }
    }

    private func press(_ d: String) {
        guard !busy, pin.count < maxLength else { return }
        pin.append(d)
        if pin.count == maxLength { onSubmit(pin) }
    }

    private func key(_ text: String?, systemImage: String? = nil, accent: Bool = false, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Group {
                if let systemImage { Image(systemName: systemImage) } else { Text(text ?? "") }
            }
            .font(.title.weight(.semibold))
            .frame(maxWidth: .infinity, minHeight: 64)
            .background(accent ? Theme.accent : Theme.surface2)
            .foregroundColor(.white)
            .cornerRadius(16)
        }
        .buttonStyle(.plain)
    }
}
