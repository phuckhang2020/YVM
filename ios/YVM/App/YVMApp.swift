import AVFoundation
import SwiftUI

@main
struct YVMApp: App {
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

    var body: some View {
        ZStack {
            Theme.background.ignoresSafeArea()
            switch session.stage {
            case .needsServer: ServerSetupView()
            case .pickProfile: ProfilePickerView()
            case .ready: MainTabView()
            }
        }
        .alert(
            "Thông báo",
            isPresented: Binding(get: { session.lastError != nil }, set: { if !$0 { session.lastError = nil } })
        ) {
            Button("OK", role: .cancel) {}
        } message: {
            Text(session.lastError ?? "")
        }
    }
}
