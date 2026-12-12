import Foundation
import UIKit

/// One video saved on the phone for one profile.
struct OfflineVideo: Codable, Identifiable, Hashable {
    var id: String { OfflineStore.key(profileId, videoId) }
    let profileId: Int
    let videoId: Int
    let title: String
    let channelName: String?
    let durationSec: Int?
    let description: String?
    var positionSec: Int
    var completed: Bool
    /// Position changed offline and not yet sent to the server.
    var progressDirty: Bool
    /// False while the file is still downloading.
    var complete: Bool
    var bytes: Int64
    let savedAt: Date
    /// Why the download stopped (shown with a "Try again" button). Nil while it runs or once saved.
    var failure: String? = nil
}

struct SavedProfile: Codable, Equatable {
    let id: Int
    let name: String
    let avatar: String?
    let canSaveOffline: Bool
}

/// Videos saved for offline viewing, the last signed-in profile, the last known watch time,
/// and seconds watched offline that the server has not heard about yet.
///
/// Files live in Application Support/Offline/p<profile>/<video>/ (excluded from iCloud backup).
/// Whenever the app reaches the server it asks which saved videos may stay (/me/offline/check)
/// and deletes the rest, so a parent can take a video or the whole permission back.
@MainActor
final class OfflineStore: ObservableObject {
    static let shared = OfflineStore()

    enum Status: Equatable {
        case none
        case downloading(Double)
        case failed(String)
        case saved
    }

    @Published private(set) var videos: [OfflineVideo] = []
    @Published private(set) var progress: [String: Double] = [:]
    @Published private(set) var profile: SavedProfile?

    private struct State: Codable {
        var videos: [OfflineVideo] = []
        var profile: SavedProfile?
        var screenTime: ScreenTime?
        var screenTimeProfileId: Int?
        /// profile id -> day ("yyyy-MM-dd") -> seconds watched offline
        var pendingUsage: [String: [String: Int]] = [:]
    }

    private var screenTime: ScreenTime?
    private var screenTimeProfileId: Int?
    private var pendingUsage: [String: [String: Int]] = [:]

    // MARK: files

    nonisolated static let root: URL = {
        let base = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        var url = base.appendingPathComponent("Offline", isDirectory: true)
        try? FileManager.default.createDirectory(at: url, withIntermediateDirectories: true)
        var values = URLResourceValues()
        values.isExcludedFromBackup = true
        try? url.setResourceValues(values)
        return url
    }()

    nonisolated static func key(_ profileId: Int, _ videoId: Int) -> String { "\(profileId):\(videoId)" }

    nonisolated static func parse(_ key: String) -> (Int, Int)? {
        let parts = key.split(separator: ":")
        guard parts.count == 2, let p = Int(parts[0]), let v = Int(parts[1]) else { return nil }
        return (p, v)
    }

    nonisolated static func folder(_ profileId: Int, _ videoId: Int) -> URL {
        root.appendingPathComponent("p\(profileId)", isDirectory: true).appendingPathComponent("\(videoId)", isDirectory: true)
    }

    nonisolated static func videoFile(_ profileId: Int, _ videoId: Int) -> URL {
        folder(profileId, videoId).appendingPathComponent("video.mp4")
    }

    nonisolated static func thumbFile(_ profileId: Int, _ videoId: Int) -> URL {
        folder(profileId, videoId).appendingPathComponent("thumb.jpg")
    }

    private static var stateFile: URL { root.appendingPathComponent("state.json") }

    private init() {
        if let data = try? Data(contentsOf: Self.stateFile), let state = try? JSONDecoder().decode(State.self, from: data) {
            videos = state.videos
            profile = state.profile
            screenTime = state.screenTime
            screenTimeProfileId = state.screenTimeProfileId
            pendingUsage = state.pendingUsage
        }
    }

    private func persist() {
        let state = State(
            videos: videos, profile: profile, screenTime: screenTime,
            screenTimeProfileId: screenTimeProfileId, pendingUsage: pendingUsage)
        if let data = try? JSONEncoder().encode(state) {
            try? data.write(to: Self.stateFile, options: .atomic)
        }
    }

    // MARK: queries

    func items(for profileId: Int) -> [OfflineVideo] {
        videos.filter { $0.profileId == profileId && $0.complete }.sorted { $0.savedAt > $1.savedAt }
    }

    func entry(profileId: Int, videoId: Int) -> OfflineVideo? {
        videos.first { $0.profileId == profileId && $0.videoId == videoId }
    }

    func status(profileId: Int, videoId: Int) -> Status {
        guard let item = entry(profileId: profileId, videoId: videoId) else { return .none }
        if item.complete { return .saved }
        if let failure = item.failure { return .failed(failure) }
        return .downloading(progress[item.id] ?? 0)
    }

    var hasItemsForSavedProfile: Bool {
        guard let profile else { return false }
        return !items(for: profile.id).isEmpty
    }

    func totalBytes(for profileId: Int) -> Int64 {
        items(for: profileId).reduce(0) { $0 + $1.bytes }
    }

    // MARK: downloading

    func download(_ video: VideoDetail, profileId: Int, api: APIClient) async {
        guard entry(profileId: profileId, videoId: video.id) == nil else { return }
        let folder = Self.folder(profileId, video.id)
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        guard let url = api.absolute(video.streamUrl + "&download=true") else { return }
        let item = OfflineVideo(
            profileId: profileId, videoId: video.id, title: video.title, channelName: video.channelName,
            durationSec: video.durationSec, description: video.description, positionSec: video.positionSec ?? 0,
            completed: video.completed, progressDirty: false, complete: false, bytes: 0, savedAt: Date())
        videos.append(item)
        progress[item.id] = 0
        persist()
        OfflineDownloader.shared.start(url: url, key: item.id)
        if let thumb = api.absolute(video.thumbUrl), let result = try? await URLSession.shared.data(from: thumb) {
            try? result.0.write(to: Self.thumbFile(profileId, video.id), options: .atomic)
        }
    }

    func setProgress(key: String, value: Double) {
        guard videos.contains(where: { $0.id == key && !$0.complete }) else { return }
        progress[key] = value
    }

    func finished(key: String, bytes: Int64) {
        guard let i = videos.firstIndex(where: { $0.id == key }) else {
            // Deleted while downloading: drop the file that just arrived.
            if let ids = Self.parse(key) { try? FileManager.default.removeItem(at: Self.folder(ids.0, ids.1)) }
            return
        }
        videos[i].complete = true
        videos[i].bytes = bytes
        progress[key] = nil
        persist()
    }

    /// Keep the entry with the reason, so the user sees what went wrong and can try again
    /// (before 1.2.0 a failed download vanished without a word).
    func failed(key: String, reason: String) {
        guard let i = videos.firstIndex(where: { $0.id == key }), !videos[i].complete else { return }
        videos[i].failure = reason
        progress[key] = nil
        if let ids = Self.parse(key) { try? FileManager.default.removeItem(at: Self.videoFile(ids.0, ids.1)) }
        persist()
    }

    /// Start a failed download again with a fresh link from the server.
    func retry(profileId: Int, videoId: Int, api: APIClient) async {
        do {
            let video: VideoDetail = try await api.get("/me/videos/\(videoId)")
            delete(profileId: profileId, videoId: videoId)
            await download(video, profileId: profileId, api: api)
        } catch {
            let key = Self.key(profileId, videoId)
            failed(key: key, reason: (error as? LocalizedError)?.errorDescription ?? error.localizedDescription)
        }
    }

    func delete(profileId: Int, videoId: Int) {
        let key = Self.key(profileId, videoId)
        OfflineDownloader.shared.cancel(key: key)
        try? FileManager.default.removeItem(at: Self.folder(profileId, videoId))
        videos.removeAll { $0.id == key }
        progress[key] = nil
        persist()
    }

    /// After a restart: unfinished entries whose download task is gone will never finish.
    func reconcile() async {
        let active = await OfflineDownloader.shared.activeKeys()
        let stale = videos.filter { !$0.complete && $0.failure == nil && !active.contains($0.id) }
        for item in stale { failed(key: item.id, reason: L("off.interrupted")) }
    }

    // MARK: progress

    func updatePosition(profileId: Int, videoId: Int, seconds: Int, completed: Bool) {
        guard let i = videos.firstIndex(where: { $0.profileId == profileId && $0.videoId == videoId }) else { return }
        videos[i].positionSec = seconds
        videos[i].completed = videos[i].completed || completed
        videos[i].progressDirty = true
        persist()
    }

    // MARK: profile

    func rememberProfile(_ me: Me) {
        let saved = SavedProfile(id: me.id, name: me.name, avatar: me.avatar, canSaveOffline: me.canSaveOffline)
        if profile != saved {
            profile = saved
            persist()
        }
    }

    func forgetProfile() {
        profile = nil
        persist()
    }

    // MARK: watch time

    func rememberScreenTime(_ value: ScreenTime, profileId: Int) {
        screenTime = value
        screenTimeProfileId = profileId
        persist()
    }

    private func timeZone() -> TimeZone {
        screenTime.flatMap { TimeZone(identifier: $0.timezone) } ?? .current
    }

    private func dayString(_ date: Date, _ tz: TimeZone) -> String {
        let f = DateFormatter()
        f.calendar = Calendar(identifier: .gregorian)
        f.locale = Locale(identifier: "en_US_POSIX")
        f.timeZone = tz
        f.dateFormat = "yyyy-MM-dd"
        return f.string(from: date)
    }

    private func minutes(_ hhmm: String) -> Int? {
        let parts = hhmm.split(separator: ":")
        guard parts.count == 2, let h = Int(parts[0]), let m = Int(parts[1]) else { return nil }
        return h * 60 + m
    }

    private func inWindow(_ start: String?, _ end: String?, now: Date, tz: TimeZone) -> Bool {
        guard let start, let end, let a = minutes(start), let b = minutes(end), a != b else { return true }
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = tz
        let c = calendar.dateComponents([.hour, .minute], from: now)
        let t = (c.hour ?? 0) * 60 + (c.minute ?? 0)
        return a < b ? (a <= t && t < b) : (t >= a || t < b)
    }

    /// Seconds watched on a saved video while the server could not be told.
    func addOfflineUsage(profileId: Int, seconds: Int) {
        guard seconds > 0 else { return }
        let day = dayString(Date(), timeZone())
        var days = pendingUsage[String(profileId)] ?? [:]
        days[day, default: 0] += seconds
        pendingUsage[String(profileId)] = days
        persist()
    }

    /// Whether watching may go on, using the last limit the server sent plus time watched offline since.
    /// On a new day without a fresh answer from the server, the last known daily limit is used.
    func localStatus(profileId: Int, now: Date = Date()) -> (allowed: Bool, reason: String?, remainingSec: Int?) {
        guard let st = screenTime, screenTimeProfileId == profileId else { return (true, nil, nil) }
        let tz = timeZone()
        if !inWindow(st.windowStart, st.windowEnd, now: now, tz: tz) {
            return (false, "outside_allowed_hours", nil)
        }
        guard let limit = st.limitSec else { return (true, nil, nil) }
        let today = dayString(now, tz)
        let pending = pendingUsage[String(profileId)]?[today] ?? 0
        let used = (st.day == today ? st.usedSec : 0) + pending
        let remaining = max(0, limit - used)
        return (remaining > 0, remaining > 0 ? nil : "screen_time_up", remaining)
    }

    // MARK: sync with the server

    /// Delete videos the profile may no longer keep, send offline progress and offline watch time.
    func sync(api: APIClient, profileId: Int) async {
        let mine = videos.filter { $0.profileId == profileId }
        if !mine.isEmpty {
            do {
                let check: OfflineCheck = try await api.send(
                    "POST", "/me/offline/check", body: OfflineCheckBody(video_ids: mine.map(\.videoId)))
                for id in check.revoked { delete(profileId: profileId, videoId: id) }
            } catch {
                // Not reachable right now: keep everything until the next successful check.
            }
        }
        for item in videos where item.profileId == profileId && item.progressDirty {
            do {
                let _: ProgressOut = try await api.send(
                    "PUT", "/me/progress/\(item.videoId)",
                    body: ProgressBody(position_sec: item.positionSec, completed: item.completed))
                if let i = videos.firstIndex(where: { $0.id == item.id }) { videos[i].progressDirty = false }
            } catch {
                continue
            }
        }
        if let days = pendingUsage[String(profileId)], !days.isEmpty {
            let entries = days.map { OfflineTimeEntry(day: $0.key, seconds: $0.value) }
            if let st: ScreenTime = try? await api.send("POST", "/me/screen-time/offline", body: OfflineTimeBody(entries: entries)) {
                pendingUsage[String(profileId)] = nil
                screenTime = st
                screenTimeProfileId = profileId
            }
        }
        persist()
    }
}

/// Background URLSession for saved videos: downloads go on while the app is in the background.
final class OfflineDownloader: NSObject, URLSessionDownloadDelegate {
    static let shared = OfflineDownloader()
    static let identifier = "com.phuckhang.yvm.offline"

    /// Set by the app delegate when iOS wakes the app to finish background downloads.
    var backgroundCompletion: (() -> Void)?

    /// A normal (in-app) session. A background session (downloads by the system while the app is
    /// closed) failed with "Cannot create file" on iPhones where the app is installed with eSign:
    /// the re-signed app's container is not reachable by the system download service. So saving runs
    /// in the app; when the app goes to the background iOS gives it a few more minutes at most.
    private(set) lazy var session: URLSession = {
        let config = URLSessionConfiguration.default
        config.timeoutIntervalForRequest = 60
        config.timeoutIntervalForResource = 6 * 60 * 60
        config.allowsCellularAccess = true
        return URLSession(configuration: config, delegate: self, delegateQueue: nil)
    }()

    /// Asks iOS for extra time when the app goes to the background while videos are saving.
    private var backgroundTask: UIBackgroundTaskIdentifier = .invalid
    private var running = 0

    func start(url: URL, key: String) {
        let task = session.downloadTask(with: url)
        task.taskDescription = key
        task.resume()
        DispatchQueue.main.async {
            self.running += 1
            if self.backgroundTask == .invalid {
                self.backgroundTask = UIApplication.shared.beginBackgroundTask(withName: "yvm.save") { [weak self] in
                    self?.endBackgroundTime()
                }
            }
        }
    }

    private func taskEnded() {
        DispatchQueue.main.async {
            self.running = max(0, self.running - 1)
            if self.running == 0 { self.endBackgroundTime() }
        }
    }

    private func endBackgroundTime() {
        guard backgroundTask != .invalid else { return }
        UIApplication.shared.endBackgroundTask(backgroundTask)
        backgroundTask = .invalid
    }

    func cancel(key: String) {
        session.getAllTasks { tasks in
            for task in tasks where task.taskDescription == key { task.cancel() }
        }
    }

    func activeKeys() async -> Set<String> {
        await withCheckedContinuation { continuation in
            session.getAllTasks { tasks in
                continuation.resume(returning: Set(tasks.compactMap { $0.taskDescription }))
            }
        }
    }

    func urlSession(
        _ session: URLSession, downloadTask: URLSessionDownloadTask, didWriteData bytesWritten: Int64,
        totalBytesWritten: Int64, totalBytesExpectedToWrite: Int64
    ) {
        guard let key = downloadTask.taskDescription, totalBytesExpectedToWrite > 0 else { return }
        let value = Double(totalBytesWritten) / Double(totalBytesExpectedToWrite)
        Task { @MainActor in OfflineStore.shared.setProgress(key: key, value: value) }
    }

    func urlSession(_ session: URLSession, downloadTask: URLSessionDownloadTask, didFinishDownloadingTo location: URL) {
        guard let key = downloadTask.taskDescription, let ids = OfflineStore.parse(key) else { return }
        let status = (downloadTask.response as? HTTPURLResponse)?.statusCode ?? 0
        guard status == 200 else {
            Task { @MainActor in OfflineStore.shared.failed(key: key, reason: L("err.status", ["status": status])) }
            return
        }
        // The temporary file disappears when this method returns: move it now.
        let destination = OfflineStore.videoFile(ids.0, ids.1)
        do {
            try FileManager.default.createDirectory(
                at: destination.deletingLastPathComponent(), withIntermediateDirectories: true)
            try? FileManager.default.removeItem(at: destination)
            try FileManager.default.moveItem(at: location, to: destination)
            let size = (try? destination.resourceValues(forKeys: [.fileSizeKey]))?.fileSize ?? 0
            let bytes = Int64(size)
            Task { @MainActor in OfflineStore.shared.finished(key: key, bytes: bytes) }
        } catch {
            let reason = error.localizedDescription
            Task { @MainActor in OfflineStore.shared.failed(key: key, reason: reason) }
        }
    }

    func urlSession(_ session: URLSession, task: URLSessionTask, didCompleteWithError error: Error?) {
        taskEnded()
        guard let error, let key = task.taskDescription else { return }
        let urlError = error as? URLError
        // Cancelled by the app (delete) is not a failure; cancelled because the user swiped the
        // app away shows up later as "interrupted" (see reconcile).
        if urlError?.code == .cancelled { return }
        let reason = error.localizedDescription
        Task { @MainActor in OfflineStore.shared.failed(key: key, reason: reason) }
    }

    func urlSessionDidFinishEvents(forBackgroundURLSession session: URLSession) {
        DispatchQueue.main.async {
            self.backgroundCompletion?()
            self.backgroundCompletion = nil
        }
    }
}

/// iOS relaunches the app in the background when saved-video downloads finish.
final class AppDelegate: NSObject, UIApplicationDelegate {
    func application(
        _ application: UIApplication, handleEventsForBackgroundURLSession identifier: String,
        completionHandler: @escaping () -> Void
    ) {
        guard identifier == OfflineDownloader.identifier else {
            completionHandler()
            return
        }
        OfflineDownloader.shared.backgroundCompletion = completionHandler
        _ = OfflineDownloader.shared.session
    }
}
