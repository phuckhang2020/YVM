import SafariServices
import SwiftUI

struct ProfilePickerView: View {
    @EnvironmentObject private var session: Session
    @State private var profiles: [ProfilePublic] = []
    @State private var loading = true
    @State private var loadError: String?
    @State private var pinFor: ProfilePublic?
    @State private var busy = false
    @State private var pinError: String?
    @State private var showAdmin = false

    private let columns = [GridItem(.adaptive(minimum: 120, maximum: 160), spacing: 24)]

    var body: some View {
        VStack(spacing: 0) {
            HStack {
                LogoMark(size: 28)
                Text("YVM").font(.title3.bold())
                Spacer()
                AdminButton(showAdmin: $showAdmin)
                Menu {
                    Button(L("server.settings"), action: session.editServers)
                } label: {
                    Image(systemName: "ellipsis.circle").font(.title3).padding(.leading, 8)
                }
            }
            .padding(.horizontal, 20)
            .padding(.top, 8)

            ScrollView {
                VStack(spacing: 32) {
                    Text(L("picker.title")).font(.largeTitle.bold()).padding(.top, 48)
                    if loading {
                        ProgressView().padding(.top, 40)
                    } else if let loadError {
                        VStack(spacing: 12) {
                            Text(loadError).multilineTextAlignment(.center).foregroundColor(Theme.muted)
                            Button(L("common.retry")) { Task { await load() } }
                        }
                        .padding(.horizontal, 32)
                    } else if profiles.isEmpty {
                        Text(L("picker.empty"))
                            .multilineTextAlignment(.center)
                            .foregroundColor(Theme.muted)
                            .padding(.horizontal, 32)
                    } else {
                        LazyVGrid(columns: columns, spacing: 28) {
                            ForEach(profiles) { profile in
                                Button {
                                    choose(profile)
                                } label: {
                                    VStack(spacing: 10) {
                                        AvatarView(id: profile.id, name: profile.name, avatar: profile.avatar, size: 104)
                                        HStack(spacing: 4) {
                                            Text(profile.name).foregroundColor(Theme.muted).lineLimit(1)
                                            if profile.hasPin {
                                                Image(systemName: "lock.fill").font(.caption2).foregroundColor(Theme.muted)
                                            }
                                        }
                                    }
                                }
                                .buttonStyle(.plain)
                                .disabled(busy)
                            }
                        }
                        .padding(.horizontal, 24)
                    }
                }
                .frame(maxWidth: .infinity)
            }
            .refreshable { await load() }
        }
        .task(id: session.serverGeneration) { await load() }
        .sheet(item: $pinFor) { profile in
            PinPadSheet(profile: profile, busy: busy, error: pinError) { pin in
                Task { await signIn(profile, pin: pin) }
            }
        }
        .sheet(isPresented: $showAdmin) { AdminSheet() }
    }

    private func load() async {
        guard let api = session.publicAPI else { return }
        loading = profiles.isEmpty
        do {
            profiles = try await api.get("/profiles")
            loadError = nil
        } catch {
            loadError = (error as? LocalizedError)?.errorDescription
        }
        loading = false
    }

    private func choose(_ profile: ProfilePublic) {
        pinError = nil
        if profile.hasPin {
            pinFor = profile
        } else {
            Task { await signIn(profile, pin: nil) }
        }
    }

    private func signIn(_ profile: ProfilePublic, pin: String?) async {
        busy = true
        pinError = nil
        do {
            try await session.signIn(profile: profile, pin: pin)
            pinFor = nil
        } catch {
            let message = (error as? LocalizedError)?.errorDescription ?? error.localizedDescription
            if pinFor != nil { pinError = message } else { session.lastError = message }
        }
        busy = false
    }
}

// MARK: - Admin shortcut

/// "Quản trị": opens the web admin (password protected) inside the app.
struct AdminButton: View {
    @Binding var showAdmin: Bool

    var body: some View {
        Button {
            showAdmin = true
        } label: {
            Label(L("common.admin"), systemImage: "checkmark.shield")
                .font(.subheadline.weight(.medium))
                .padding(.horizontal, 12)
                .padding(.vertical, 6)
                .overlay(Capsule().stroke(Color(white: 0.3)))
        }
        .buttonStyle(.plain)
    }
}

struct AdminSheet: View {
    @EnvironmentObject private var session: Session

    var body: some View {
        if let url = session.serverURL.flatMap({ URL(string: $0.absoluteString + "/admin") }) {
            SafariView(url: url).ignoresSafeArea()
        } else {
            Text(L("admin.noServer"))
        }
    }
}

struct SafariView: UIViewControllerRepresentable {
    let url: URL

    func makeUIViewController(context: Context) -> SFSafariViewController {
        let config = SFSafariViewController.Configuration()
        config.entersReaderIfAvailable = false
        let vc = SFSafariViewController(url: url, configuration: config)
        vc.preferredBarTintColor = UIColor(Theme.background)
        vc.preferredControlTintColor = UIColor(Theme.accent)
        vc.dismissButtonStyle = .close
        return vc
    }

    func updateUIViewController(_ vc: SFSafariViewController, context: Context) {}
}
