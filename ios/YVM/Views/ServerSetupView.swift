import SwiftUI

struct ServerSetupView: View {
    @EnvironmentObject private var session: Session
    @State private var address = ""
    @State private var busy = false
    @State private var error: String?

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                HStack(spacing: 12) {
                    LogoMark(size: 44)
                    Text("YVM").font(.largeTitle.bold())
                }
                .padding(.top, 40)

                Text("Nhập địa chỉ máy chủ YVM ở nhà.")
                    .foregroundColor(Theme.muted)

                TextField("http://192.168.1.23:8080", text: $address)
                    .keyboardType(.URL)
                    .textInputAutocapitalization(.never)
                    .disableAutocorrection(true)
                    .submitLabel(.go)
                    .onSubmit { Task { await connect() } }
                    .padding(14)
                    .background(Theme.surface)
                    .cornerRadius(12)
                    .overlay(RoundedRectangle(cornerRadius: 12).stroke(Color(white: 0.25)))

                if let error {
                    Text(error).font(.footnote).foregroundColor(Theme.accent)
                }

                Button {
                    Task { await connect() }
                } label: {
                    HStack {
                        Spacer()
                        if busy { ProgressView().tint(.white) } else { Text("Kết nối").bold() }
                        Spacer()
                    }
                    .padding(.vertical, 14)
                    .background(Theme.accent)
                    .foregroundColor(.white)
                    .cornerRadius(12)
                }
                .disabled(busy || address.trimmingCharacters(in: .whitespaces).isEmpty)

                VStack(alignment: .leading, spacing: 8) {
                    Label("Ở nhà: http://<IP của PC>:8080", systemImage: "wifi")
                    Label("Ngoài nhà: https://<tên máy>.<mạng>.ts.net (bật Tailscale)", systemImage: "lock.shield")
                }
                .font(.footnote)
                .foregroundColor(Theme.muted)
            }
            .padding(24)
        }
        .onAppear {
            if address.isEmpty, let current = session.serverURL { address = current.absoluteString }
        }
    }

    private func connect() async {
        busy = true
        error = nil
        do {
            try await session.connect(to: address)
        } catch {
            self.error = (error as? LocalizedError)?.errorDescription ?? error.localizedDescription
        }
        busy = false
    }
}

/// The TV logo drawn in SwiftUI (same as the web and the app icon).
struct LogoMark: View {
    var size: CGFloat = 28

    var body: some View {
        ZStack {
            RoundedRectangle(cornerRadius: size * 0.22).fill(Theme.accent)
            Path { p in
                p.move(to: CGPoint(x: size * 0.39, y: size * 0.22))
                p.addLine(to: CGPoint(x: size * 0.5, y: size * 0.33))
                p.addLine(to: CGPoint(x: size * 0.61, y: size * 0.22))
            }
            .stroke(Color.white, style: StrokeStyle(lineWidth: size * 0.055, lineCap: .round, lineJoin: .round))
            RoundedRectangle(cornerRadius: size * 0.11)
                .fill(Color.white)
                .frame(width: size * 0.625, height: size * 0.47)
                .offset(y: size * 0.09)
            Image(systemName: "play.fill")
                .font(.system(size: size * 0.2, weight: .bold))
                .foregroundColor(Theme.accent)
                .offset(x: size * 0.01, y: size * 0.09)
        }
        .frame(width: size, height: size)
    }
}
