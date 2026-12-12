import Foundation

// Mirrors docs/api-v1.json. JSON keys are snake_case; the decoder converts them.
// Dates stay as ISO strings: the app only needs them for display.

struct Health: Decodable {
    struct Database: Decodable { let ok: Bool; let revision: String? }
    let status: String
    let appVersion: String
    let database: Database
}

struct PublicConfig: Decodable {
    let language: String
    let timezone: String
    let appVersion: String
}

struct ProfilePublic: Decodable, Identifiable, Hashable {
    let id: Int
    let name: String
    let avatar: String?
    let hasPin: Bool
}

struct TokenResponse: Decodable {
    let accessToken: String
    let expiresIn: Int
    let role: String
    let profile: ProfilePublic?
}

struct Me: Decodable, Equatable {
    let id: Int
    let name: String
    let avatar: String?
    let hasPin: Bool
    let allCategories: Bool
    let autoplayNext: Bool
    /// May save videos on this phone (older servers don't send it).
    let allowOffline: Bool?

    var canSaveOffline: Bool { allowOffline ?? false }
}

struct Category: Decodable, Identifiable, Hashable {
    let id: Int
    let name: String
    let slug: String
    let icon: String?
    let color: String?
    let sortOrder: Int
    let videoCount: Int
}

struct CategoryRef: Decodable, Identifiable, Hashable {
    let id: Int
    let name: String
    let color: String?
}

struct VideoCard: Decodable, Identifiable, Hashable {
    let id: Int
    let title: String
    let channelName: String?
    let durationSec: Int?
    let addedAt: String
    let thumbUrl: String
    let positionSec: Int?
    let completed: Bool
}

struct VideoPage: Decodable {
    let items: [VideoCard]
    let total: Int
    let page: Int
    let pageSize: Int
}

struct VideoDetail: Decodable, Identifiable {
    let id: Int
    let title: String
    let channelName: String?
    let durationSec: Int?
    let addedAt: String
    let thumbUrl: String
    let positionSec: Int?
    let completed: Bool
    let description: String?
    let streamUrl: String
    let categories: [CategoryRef]
}

struct NextVideo: Decodable {
    let next: VideoCard?
}

struct ProgressOut: Decodable {
    let videoId: Int
    let positionSec: Int
    let completed: Bool
}

struct PlaylistSummary: Decodable, Identifiable, Hashable {
    let id: Int
    let name: String
    let description: String?
    let videoCount: Int
    let thumbUrl: String?
}

struct PlaylistDetail: Decodable, Identifiable {
    let id: Int
    let name: String
    let description: String?
    let videoCount: Int
    let thumbUrl: String?
    let items: [VideoCard]
}

/// Today's watch time. remainingSec/limitSec are nil without a daily limit.
struct ScreenTime: Codable, Equatable {
    let limited: Bool
    let allowedNow: Bool
    let reason: String?
    let day: String
    let usedSec: Int
    let limitSec: Int?
    let remainingSec: Int?
    let windowStart: String?
    let windowEnd: String?
    let timezone: String

    static let blockingCodes: Set<String> = ["screen_time_up", "outside_allowed_hours"]
}

struct OfflineCheck: Decodable {
    let allowOffline: Bool
    let allowed: [Int]
    let revoked: [Int]
}
