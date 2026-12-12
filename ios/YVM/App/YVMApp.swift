import AVFoundation
import SwiftUI

@main
struct YVMApp: App {
    @UIApplicationDelegateAdaptor(AppDelegate.self) private var appDelegate
    @StateObject private var session = Session()

    init() {
        // Play sound even with the silent switch on, and allow Picture in Picture.
        try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .moviePlayback)
    }

    var body: some Scene {
        WindowGroup {
            RootView()
                .environmentObject(session)
                .preferredColorScheme(.dark)
                .tint(Theme.accent)
        }
    }
}

struct RootView: View {
    @EnvironmentObject private var session: Session
    @Environment(\.scenePhase) private var scenePhase
    @ObservedObject private var store = OfflineStore.shared

    var body: some View {
        ZStack {
            Theme.background.ignoresSafeArea()
            if session.stage == .needsServer || session.editingServers {
                ServerSetupView()
            } else if session.offlineBrowsing {
                // Saved videos can still be watched without a connection.
                OfflineModeView()
            } else if session.reachability == .unreachable {
                if store.hasItemsForSavedProfile { OfflineModeView() } else { UnreachableView() }
            } else if session.serverURL == nil {
                VStack(spacing: 14) {
                    ProgressView()
                    Text(L("server.connecting")).font(.footnote).foregroundColor(Theme.muted)
                    if store.hasItemsForSavedProfile {
                        // Don't make the user wait for the probes (up to a few seconds each).
                        Button {
                            session.enterOffline()
                        } label: {
                            Label(L("off.watchSaved"), systemImage: "arrow.down.circle")
                        }
                        .buttonStyle(PillButtonStyle(filled: false))
                        .padding(.top, 10)
                    }
                }
            } else {
                switch session.stage {
                case .needsServer: EmptyView()
                case .pickProfile: ProfilePickerView()
                case .ready: MainTabView()
                }
            }
        }
        // Rebuild every screen when the language changes in Admin > Settings.
        .id(session.language)
        .task {
            _ = OfflineDownloader.shared.session  // reconnect to downloads that went on in the background
            await store.reconcile()
            await session.resolveServer()
        }
        .onChange(of: scenePhase) { phase in
            // Back in the app: maybe we left home (or came back), so pick the server again.
            if phase == .active && session.hasServers { Task { await session.resolveServer() } }
        }
        .alert(
            L("alert.title"),
            isPresented: Binding(get: { session.lastError != nil }, set: { if !$0 { session.lastError = nil } })
        ) {
            Button(L("common.ok"), role: .cancel) {}
        } message: {
            Text(session.lastError ?? "")
        }
    }
}
