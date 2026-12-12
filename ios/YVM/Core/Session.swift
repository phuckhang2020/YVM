import Foundation
import Network
import SwiftUI

enum ServerKind: String, CaseIterable, Identifiable {
    case home, remote
    var id: String { rawValue }
    var label: String { self == .home ? L("server.preferHome") : L("server.preferRemote") }
}

/// App-wide state: which servers, which one is reachable now, which family member, and what they may see.
@MainActor
final class Session: ObservableObject {
    enum Stage: Equatable { case needsServer, pickProfile, ready }
    enum Reachability: Equatable { case checking, ok, unreachable }

    @Published private(set) var stage: Stage = .needsServer
    /// The server currently in use (one of homeURL / remoteURL), nil until a probe succeeds.
    @Published private(set) var serverURL: URL?
    @Published private(set) var activeKind: ServerKind?
    @Published private(set) var homeURL: URL?
    @Published private(set) var remoteURL: URL?
    @Published private(set) var preferred: ServerKind = .home
    @Published private(set) var reachability: Reachability = .checking
    /// Bumped whenever the active server changes, so screens reload their data from it.
    @Published private(set) var serverGeneration = 0
    @Published private(set) var language: String = L10n.lang
    @Published private(set) var me: Me?
    @Published private(set) var categories: [Category] = []
    @Published var editingServers = false
    /// Admin token for the in-app admin pages: memory only, so closing the app signs the parent out.
    @Published var adminToken: String?
    /// Characters in the admin password (from /config), for the dots under the password field.
    @Published private(set) var adminPasswordLength: Int?
    /// Last known watch time for this profile (also used to enforce the limit while offline).
    @Published private(set) var screenTime: ScreenTime?
    @Published var lastError: String?
    /// False while the phone has no network at all (Wi-Fi and mobile data off, airplane mode).
    @Published private(set) var networkAvailable = true
    /// Showing the saved videos instead of the online app (no server answers, or chosen while connecting).
    @Published private(set) var offlineBrowsing = false

    private let homeKey = "yvm.server.home"
    private let remoteKey = "yvm.server.remote"
    private let preferredKey = "yvm.server.preferred"
    private let legacyKey = "yvm.serverURL"
    private let tokenKey = "yvm.profileToken"
    private var resolving: Task<Bool, Never>?
    private let pathMonitor = NWPathMonitor()
    private var playbackWaiter: Task<Void, Never>?
    /// The server stopped answering while a video was playing: look again once it stops.
    private var recheckAfterPlayback = false

    init() {
        let defaults = UserDefaults.standard
        // Phase 8 stored a single address: move it to the matching slot.
        if let legacy = defaults.string(forKey: legacyKey), let url = URL(string: legacy) {
            let isTailscale = url.host?.hasSuffix(".ts.net") == true
            defaults.set(url.absoluteString, forKey: isTailscale ? remoteKey : homeKey)
            if isTailscale { defaults.set(ServerKind.remote.rawValue, forKey: preferredKey) }
            defaults.removeObject(forKey: legacyKey)
        }
        homeURL = defaults.string(forKey: homeKey).flatMap(URL.init(string:))
        remoteURL = defaults.string(forKey: remoteKey).flatMap(URL.init(string:))
        preferred = defaults.string(forKey: preferredKey).flatMap(ServerKind.init(rawValue:)) ?? .home
        if hasServers { stage = Keychain.get(tokenKey) == nil ? .pickProfile : .ready }

        pathMonitor.pathUpdateHandler = { [weak self] path in
            let ok = path.status == .satisfied
            Task { @MainActor in self?.networkChanged(ok) }
        }
        pathMonitor.start(queue: DispatchQueue(label: "com.phuckhang.yvm.network"))
    }

    var hasServers: Bool { homeURL != nil || remoteURL != nil }

    func url(for kind: ServerKind) -> URL? { kind == .home ? homeURL : remoteURL }

    /// Preferred server first, then the other one.
    private var candidates: [(ServerKind, URL)] {
        let order: [ServerKind] = preferred == .home ? [.home, .remote] : [.remote, .home]
        return order.compactMap { kind in url(for: kind).map { (kind, $0) } }
    }

    /// Client with the current profile token (nil while no server is reachable).
    var api: APIClient? {
        guard let serverURL else { return nil }
        return APIClient(baseURL: serverURL, token: Keychain.get(tokenKey))
    }

    var publicAPI: APIClient? {
        guard let serverURL else { return nil }
        return APIClient(baseURL: serverURL, token: nil)
    }

    // MARK: servers

    /// Picks the server to use: the preferred one if it answers within 3 s, otherwise the other.
    /// Concurrent callers share one probe.
    @discardableResult
    func resolveServer() async -> Bool {
        if let resolving { return await resolving.value }
        let task = Task { await performResolve() }
        resolving = task
        let result = await task.value
        resolving = nil
        return result
    }

    private func performResolve() async -> Bool {
        guard hasServers else { return false }
        if serverURL == nil { reachability = .checking }
        // No network at all: no point waiting for the probes to time out.
        if networkAvailable {
            for (kind, url) in candidates {
                if await APIClient.probe(url) {
                    activate(kind, url)
                    await ciAutoSignIn()
                    return true
                }
            }
        }
        markUnreachable()
        return false
    }

    /// Neither server answers. Saved videos (if any) open instead of the "can't reach" screen.
    /// A video that is already playing keeps playing: the switch waits until its screen closes.
    private func markUnreachable() {
        if PlaybackActivity.shared.isActive && reachability == .ok && !offlineBrowsing {
            recheckAfterPlayback = true
            whenPlaybackStops()
            return
        }
        reachability = .unreachable
        if OfflineStore.shared.hasItemsForSavedProfile { offlineBrowsing = true }
    }

    // MARK: offline

    /// "Watch saved videos" while the app is still looking for a server.
    func enterOffline() {
        offlineBrowsing = true
    }

    /// Back to the online app (the server answers again).
    func leaveOffline() {
        offlineBrowsing = false
    }

    private func networkChanged(_ ok: Bool) {
        guard ok != networkAvailable else { return }
        networkAvailable = ok
        guard hasServers, !editingServers else { return }
        if ok {
            // Network is back: find the server again (leaves offline mode when one answers).
            Task { await resolveServer() }
        } else {
            // Wait a moment: switching from Wi-Fi to mobile data can drop the network briefly.
            Task {
                try? await Task.sleep(nanoseconds: 2_000_000_000)
                if !networkAvailable { await resolveServer() }
            }
        }
    }

    /// Looks every 2 s whether the video has stopped (paused, ended, or stalled without network).
    private func whenPlaybackStops() {
        guard playbackWaiter == nil else { return }
        playbackWaiter = Task { [weak self] in
            while !Task.isCancelled {
                try? await Task.sleep(nanoseconds: 2_000_000_000)
                guard let self else { return }
                if !PlaybackActivity.shared.isActive {
                    self.playbackWaiter = nil
                    self.playbackStopped()
                    return
                }
            }
        }
    }

    /// No video is playing any more: apply a switch that was held back while one was.
    private func playbackStopped() {
        if recheckAfterPlayback {
            recheckAfterPlayback = false
            Task { await resolveServer() }
        } else if offlineBrowsing && reachability == .ok {
            offlineBrowsing = false
        }
    }

    private func activate(_ kind: ServerKind, _ url: URL) {
        if serverURL != url {
            serverURL = url
            serverGeneration += 1
        }
        activeKind = kind
        reachability = .ok
        recheckAfterPlayback = false
        // Back online. While a saved video plays, the offline screen stays and offers "Back to the app".
        if offlineBrowsing {
            if PlaybackActivity.shared.isActive { whenPlaybackStops() } else { offlineBrowsing = false }
        }
        Task { await loadConfig() }
    }

    /// CI only (simulator smoke test): YVM_CI_PROFILE=<id> signs that PIN-less profile in by itself.
    private func ciAutoSignIn() async {
        guard stage == .pickProfile,
              let raw = ProcessInfo.processInfo.environment["YVM_CI_PROFILE"], let id = Int(raw),
              let publicAPI,
              let profiles: [ProfilePublic] = try? await publicAPI.get("/profiles"),
              let profile = profiles.first(where: { $0.id == id })
        else { return }
        try? await signIn(profile: profile, pin: nil)
    }

    /// Language is a server setting (Admin > Settings), shared with the web app.
    func loadConfig() async {
        guard let publicAPI, let config: PublicConfig = try? await publicAPI.get("/config") else { return }
        adminPasswordLength = config.adminPasswordLength
        if L10n.supported.contains(config.language), config.language != language {
            L10n.lang = config.language
            language = config.language
        }
    }

    /// Saves both addresses after probing them. At least one must answer, so a typo never locks the user out.
    /// Returns which servers answered, for the setup screen.
    func saveServers(home: URL?, remote: URL?, preferred newPreferred: ServerKind) async throws -> [ServerKind: Bool] {
        // One after the other (no `async let`): simpler for older iOS versions, at most a few seconds.
        let homeOK = await APIClient.probe(home, patient: true)
        let remoteOK = await APIClient.probe(remote, patient: true)
        let results: [ServerKind: Bool] = [.home: homeOK, .remote: remoteOK]
        guard results.values.contains(true) else { throw APIError.unreachable }

        let defaults = UserDefaults.standard
        defaults.set(home?.absoluteString, forKey: homeKey)
        defaults.set(remote?.absoluteString, forKey: remoteKey)
        defaults.set(newPreferred.rawValue, forKey: preferredKey)
        homeURL = home
        remoteURL = remote
        preferred = newPreferred

        let order: [ServerKind] = newPreferred == .home ? [.home, .remote] : [.remote, .home]
        if let kind = order.first(where: { results[$0] == true }), let url = url(for: kind) {
            activate(kind, url)
        }
        editingServers = false
        stage = Keychain.get(tokenKey) == nil ? .pickProfile : .ready
        return results
    }

    func editServers() { editingServers = true }

    // MARK: admin

    func adminSignIn(password: String) async throws {
        guard let publicAPI else { throw APIError.unreachable }
        let res: TokenResponse = try await publicAPI.send("POST", "/auth/admin", body: AdminLoginBody(password: password))
        adminToken = res.accessToken
    }

    // MARK: watch time

    func updateScreenTime(_ value: ScreenTime) {
        screenTime = value
        if let me { OfflineStore.shared.rememberScreenTime(value, profileId: me.id) }
    }

    func loadScreenTime() async {
        guard let api, me != nil else { return }
        if let value: ScreenTime = try? await api.get("/me/screen-time") { updateScreenTime(value) }
    }

    // MARK: profile

    func signIn(profile: ProfilePublic, pin: String?) async throws {
        guard let publicAPI else { throw APIError.unreachable }
        let res: TokenResponse = try await publicAPI.send(
            "POST", "/auth/profile/\(profile.id)", body: PinBody(pin: pin))
        Keychain.set(tokenKey, res.accessToken)
        try await refresh()
        stage = .ready
    }

    func signOut() {
        offlineBrowsing = false
        Keychain.set(tokenKey, nil)
        OfflineStore.shared.forgetProfile()
        me = nil
        screenTime = nil
        categories = []
        stage = hasServers ? .pickProfile : .needsServer
    }

    func refresh() async throws {
        guard let api else { return }
        do {
            let m: Me = try await api.get("/me")
            let c: [Category] = try await api.get("/me/categories")
            me = m
            categories = c
            OfflineStore.shared.rememberProfile(m)
            Task { await OfflineStore.shared.sync(api: api, profileId: m.id) }
        } catch {
            if let apiError = error as? APIError, case .unauthorized = apiError { signOut() }
            throw error
        }
    }

    func setAutoplay(_ on: Bool) async {
        guard let api else { return }
        do {
            me = try await api.send("PATCH", "/me/preferences", body: PreferencesBody(autoplay_next: on))
        } catch {
            handle(error)
        }
    }

    /// Central place for errors from screens. An expired token sends the user back to the picker;
    /// a network error re-checks both servers and switches to the one that answers.
    func handle(_ error: Error) {
        guard let apiError = error as? APIError else {
            lastError = (error as? LocalizedError)?.errorDescription ?? error.localizedDescription
            return
        }
        switch apiError {
        case .unauthorized:
            signOut()
            lastError = apiError.errorDescription
        case .network:
            let before = serverURL
            Task {
                let ok = await resolveServer()
                // Unreachable: the full-screen message shows. Switched: screens reload by themselves.
                if ok && serverURL == before { lastError = apiError.errorDescription }
            }
        default:
            lastError = apiError.errorDescription
        }
    }

    var visibleCategories: [Category] { categories.filter { $0.videoCount > 0 } }
}
