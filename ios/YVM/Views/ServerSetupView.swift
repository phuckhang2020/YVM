import SwiftUI

struct ServerSetupView: View {
    @EnvironmentObject private var session: Session
    @State private var home = ""
    @State private var remote = ""
    @State private var preferred: ServerKind = .home
    @State private var busy = false
    @State private var error: String?
    @State private var results: [ServerKind: Bool] = [:]

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                HStack(spacing: 12) {
                    LogoMark(size: 44)
                    Text("YVM").font(.largeTitle.bold())
                    Spacer()
                    if session.hasServers {
                        Button(L("common.cancel")) { session.editingServers = false }
                    }
                }
                .padding(.top, 40)

                Text(L("server.intro")).foregroundColor(Theme.muted)

                serverField(.home, title: L("server.home"), hint: L("server.homeHint"),
                            placeholder: "http://192.168.1.23:8080", icon: "wifi", text: $home)
                serverField(.remote, title: L("server.remote"), hint: L("server.remoteHint"),
                            placeholder: "https://...ts.net", icon: "lock.shield", text: $remote)

                VStack(alignment: .leading, spacing: 8) {
                    Text(L("server.preferred")).font(.subheadline.weight(.semibold))
                    Picker(L("server.preferred"), selection: $preferred) {
                        ForEach(ServerKind.allCases) { kind in Text(kind.label).tag(kind) }
                    }
                    .pickerStyle(.segmented)
                    Text(L("server.preferredHint")).font(.footnote).foregroundColor(Theme.muted)
                }

                if let error {
                    Text(error).font(.footnote.weight(.semibold)).foregroundColor(Theme.accent)
                }

                Button {
                    Task { await save() }
                } label: {
                    HStack {
                        Spacer()
                        if busy { ProgressView().tint(.white) } else { Text(L("server.save")).bold() }
                        Spacer()
                    }
                    .padding(.vertical, 14)
                    .background(Theme.accent)
                    .foregroundColor(.white)
                    .cornerRadius(12)
                }
                .disabled(busy || (trimmed(home).isEmpty && trimmed(remote).isEmpty))
                .accessibilityIdentifier("server.save")

                Text(L("app.version", ["v": AppInfo.display]))
                    .font(.caption2)
                    .foregroundColor(Theme.muted.opacity(0.7))
                    .frame(maxWidth: .infinity)
            }
            .padding(24)
        }
        .onAppear {
            home = session.homeURL?.absoluteString ?? ""
            remote = session.remoteURL?.absoluteString ?? ""
            preferred = session.preferred
        }
    }

    @ViewBuilder
    private func serverField(_ kind: ServerKind, title: String, hint: String, placeholder: String,
                             icon: String, text: Binding<String>) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack {
                Label(title, systemImage: icon).font(.subheadline.weight(.semibold))
                Spacer()
                if let ok = results[kind], !trimmed(text.wrappedValue).isEmpty {
                    Label(ok ? L("server.ok") : L("server.fail"),
                          systemImage: ok ? "checkmark.circle.fill" : "xmark.circle.fill")
                        .font(.caption.weight(.semibold))
                        .foregroundColor(ok ? Color(hex: "#30a46c") : Theme.accent)
                }
            }
            TextField(placeholder, text: text)
                .accessibilityIdentifier("server.\(kind.rawValue)")
                .keyboardType(.URL)
                .textInputAutocapitalization(.never)
                .disableAutocorrection(true)
                .padding(14)
                .background(Theme.surface)
                .cornerRadius(12)
                .overlay(RoundedRectangle(cornerRadius: 12).stroke(Color(white: 0.25)))
            Text(hint).font(.footnote).foregroundColor(Theme.muted)
        }
    }

    private func trimmed(_ s: String) -> String { s.trimmingCharacters(in: .whitespacesAndNewlines) }

    private func save() async {
        error = nil
        results = [:]
        let homeText = trimmed(home)
        let remoteText = trimmed(remote)
        if homeText.isEmpty && remoteText.isEmpty { error = L("server.needOne"); return }
        let homeURL = homeText.isEmpty ? nil : APIClient.normalize(homeText)
        let remoteURL = remoteText.isEmpty ? nil : APIClient.normalize(remoteText)
        if (!homeText.isEmpty && homeURL == nil) || (!remoteText.isEmpty && remoteURL == nil) {
            error = L("err.badServerURL")
            return
        }
        busy = true
        do {
            results = try await session.saveServers(home: homeURL, remote: remoteURL, preferred: preferred)
        } catch {
            results = [.home: false, .remote: false]
            self.error = (error as? LocalizedError)?.errorDescription ?? error.localizedDescription
        }
        busy = false
    }
}

/// Shown when neither server answers.
struct UnreachableView: View {
    @EnvironmentObject private var session: Session
    @ObservedObject private var store = OfflineStore.shared
    @State private var busy = false

    var body: some View {
        VStack(spacing: 18) {
            Spacer()
            Image(systemName: "wifi.exclamationmark").font(.system(size: 52)).foregroundColor(Theme.muted)
            Text(L("err.unreachable")).font(.title2.bold()).multilineTextAlignment(.center)
            Text(session.networkAvailable ? L("unreachable.message", ["servers": tried]) : L("err.offline")).font(.footnote).foregroundColor(Theme.muted)
                .multilineTextAlignment(.center)
            Button {
                Task {
                    busy = true
                    await session.resolveServer()
                    busy = false
                }
            } label: {
                HStack {
                    if busy { ProgressView().tint(.black) }
                    Text(L("common.retry")).bold()
                }
                .frame(minWidth: 160)
            }
            .buttonStyle(PillButtonStyle(filled: true))
            .disabled(busy)
            if store.profile != nil && !store.hasItemsForSavedProfile {
                // Say why there is no offline mode, instead of leaving the user guessing.
                Text(L("off.noneSaved")).font(.footnote).foregroundColor(Theme.muted).multilineTextAlignment(.center)
            }
            if store.hasItemsForSavedProfile {
                Button {
                    session.enterOffline()
                } label: {
                    Label(L("off.watchSaved"), systemImage: "arrow.down.circle")
                }
                .buttonStyle(PillButtonStyle(filled: false))
            }
            Button(L("server.settings")) { session.editServers() }
                .font(.subheadline)
                .foregroundColor(Theme.muted)
            Spacer()
        }
        .padding(32)
    }

    private var tried: String {
        ServerKind.allCases.filter { session.url(for: $0) != nil }.map(\.label).joined(separator: ", ")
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
