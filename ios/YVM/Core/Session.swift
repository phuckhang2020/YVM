import Foundation
import SwiftUI

/// App-wide state: which server, which family member, and what they may see.
@MainActor
final class Session: ObservableObject {
    enum Stage: Equatable { case needsServer, pickProfile, ready }

    @Published private(set) var stage: Stage = .needsServer
    @Published private(set) var serverURL: URL?
    @Published private(set) var me: Me?
    @Published private(set) var categories: [Category] = []
    @Published var lastError: String?

    private let serverKey = "yvm.serverURL"
    private let tokenKey = "yvm.profileToken"

    init() {
        if let saved = UserDefaults.standard.string(forKey: serverKey), let url = URL(string: saved) {
            serverURL = url
            stage = Keychain.get(tokenKey) == nil ? .pickProfile : .ready
        }
    }

    /// Client with the current profile token (nil before a server is chosen).
    var api: APIClient? {
        guard let serverURL else { return nil }
        return APIClient(baseURL: serverURL, token: Keychain.get(tokenKey))
    }

    var publicAPI: APIClient? {
        guard let serverURL else { return nil }
        return APIClient(baseURL: serverURL, token: nil)
    }

    // MARK: server

    /// Checks /health before saving, so a typo never locks the user out.
    func connect(to raw: String) async throws {
        guard let url = APIClient.normalize(raw) else { throw APIError.badServerURL }
        let health: Health = try await APIClient(baseURL: url, token: nil).get("/health")
        guard health.database.ok else { throw APIError.server(status: 503, code: "internal_error") }
        UserDefaults.standard.set(url.absoluteString, forKey: serverKey)
        if url != serverURL { Keychain.set(tokenKey, nil) }
        serverURL = url
        me = nil
        stage = Keychain.get(tokenKey) == nil ? .pickProfile : .ready
    }

    func changeServer() {
        Keychain.set(tokenKey, nil)
        me = nil
        categories = []
        stage = .needsServer
    }

    // MARK: profile

    func signIn(profile: ProfilePublic, pin: String?) async throws {
        guard let publicAPI else { throw APIError.badServerURL }
        let res: TokenResponse = try await publicAPI.send(
            "POST", "/auth/profile/\(profile.id)", body: PinBody(pin: pin))
        Keychain.set(tokenKey, res.accessToken)
        try await refresh()
        stage = .ready
    }

    func signOut() {
        Keychain.set(tokenKey, nil)
        me = nil
        categories = []
        stage = serverURL == nil ? .needsServer : .pickProfile
    }

    func refresh() async throws {
        guard let api else { return }
        do {
            async let meReq: Me = api.get("/me")
            async let catsReq: [Category] = api.get("/me/categories")
            let (m, c) = try await (meReq, catsReq)
            me = m
            categories = c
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

    /// Central place for errors from screens: an expired token sends the user back to the picker.
    func handle(_ error: Error) {
        if let apiError = error as? APIError, case .unauthorized = apiError {
            signOut()
            lastError = apiError.errorDescription
        } else {
            lastError = (error as? LocalizedError)?.errorDescription ?? error.localizedDescription
        }
    }

    var visibleCategories: [Category] { categories.filter { $0.videoCount > 0 } }
}
