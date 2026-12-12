import AVFoundation
import AVKit
import SwiftUI

/// Whether a video is really playing right now (not paused, not stalled without data). The app
/// waits for this to be false before swapping the whole screen (going offline or back online),
/// so a playing video is never cut off. Looks at the players themselves, so a screen that never
/// cleaned up (Picture in Picture, a missed disappear) can't block the switch forever.
@MainActor
final class PlaybackActivity {
    static let shared = PlaybackActivity()
    private struct Entry { weak var player: AVPlayer? }
    private var entries: [Entry] = []

    func register(_ player: AVPlayer) {
        entries.removeAll { $0.player == nil || $0.player === player }
        entries.append(Entry(player: player))
    }

    var isActive: Bool { entries.contains { $0.player?.timeControlStatus == .playing } }
}

/// Owns the single AVPlayer for the watch screen. Switching videos replaces the item,
/// so autoplay of the next video and Picture in Picture keep working.
@MainActor
final class PlayerController: ObservableObject {
    let player = AVPlayer()
    var onTick: ((Int) -> Void)?
    var onEnded: (() -> Void)?
    /// Called with the seconds actually played, about every 15 s (watch-time limit).
    var onHeartbeat: ((Int) -> Void)?
    private var playedSeconds = 0
    private var secondObserver: Any?
    static let heartbeatEvery = 15
    /// The video id whose item is in the player, so a re-run of the screen's task doesn't reload it.
    private(set) var loadedId: Int?
    private var timeObserver: Any?
    private var endObserver: NSObjectProtocol?

    init() {
        PlaybackActivity.shared.register(player)
        timeObserver = player.addPeriodicTimeObserver(
            forInterval: CMTime(seconds: 10, preferredTimescale: 1), queue: .main
        ) { [weak self] time in
            Task { @MainActor in
                guard let self, self.player.rate > 0, time.seconds.isFinite else { return }
                self.onTick?(Int(time.seconds))
            }
        }
        secondObserver = player.addPeriodicTimeObserver(
            forInterval: CMTime(seconds: 1, preferredTimescale: 1), queue: .main
        ) { [weak self] _ in
            Task { @MainActor in
                guard let self, self.player.rate > 0 else { return }
                self.playedSeconds += 1
                if self.playedSeconds >= Self.heartbeatEvery { self.flushHeartbeat() }
            }
        }
    }

    /// Report the seconds played since the last heartbeat (also when leaving the screen).
    func flushHeartbeat() {
        guard playedSeconds > 0 else { return }
        let seconds = playedSeconds
        playedSeconds = 0
        onHeartbeat?(seconds)
    }

    var currentSeconds: Int {
        let s = player.currentTime().seconds
        return s.isFinite ? Int(s) : 0
    }

    func load(id: Int, url: URL, startAt: Int) {
        loadedId = id
        let item = AVPlayerItem(url: url)
        if let endObserver { NotificationCenter.default.removeObserver(endObserver) }
        endObserver = NotificationCenter.default.addObserver(
            forName: .AVPlayerItemDidPlayToEndTime, object: item, queue: .main
        ) { [weak self] _ in
            Task { @MainActor in self?.onEnded?() }
        }
        player.replaceCurrentItem(with: item)
        if startAt > 0 {
            player.seek(to: CMTime(seconds: Double(startAt), preferredTimescale: 600),
                        toleranceBefore: .zero, toleranceAfter: .zero)
        }
        player.play()
    }

    func replay() {
        player.seek(to: .zero)
        player.play()
    }

    func stop() {
        flushHeartbeat()
        loadedId = nil
        player.pause()
        if let endObserver { NotificationCenter.default.removeObserver(endObserver) }
        endObserver = nil
    }
}

/// What the system player is showing right now. Updated synchronously by the
/// AVPlayerViewController delegate, so it is already correct when SwiftUI calls onDisappear.
final class PlayerPresentation {
    var fullScreen = false
    var pictureInPicture = false
    /// False once the user really left the watch screen.
    var screenVisible = true
    /// The inline player: its view has no window once the watch screen is really gone.
    weak var viewController: AVPlayerViewController?

    /// Going full screen or into Picture in Picture hides the watch screen without leaving it.
    var isPlayingElsewhere: Bool { fullScreen || pictureInPicture }
}

struct PlayerView: UIViewControllerRepresentable {
    let player: AVPlayer
    let presentation: PlayerPresentation

    func makeCoordinator() -> Coordinator { Coordinator(player: player, presentation: presentation) }

    func makeUIViewController(context: Context) -> AVPlayerViewController {
        let vc = AVPlayerViewController()
        vc.delegate = context.coordinator
        presentation.viewController = vc
        vc.player = player
        vc.allowsPictureInPicturePlayback = true
        vc.canStartPictureInPictureAutomaticallyFromInline = true
        vc.entersFullScreenWhenPlaybackBegins = false
        vc.exitsFullScreenWhenPlaybackEnds = true
        vc.videoGravity = .resizeAspect
        return vc
    }

    func updateUIViewController(_ vc: AVPlayerViewController, context: Context) {
        if vc.player !== player { vc.player = player }
    }

    final class Coordinator: NSObject, AVPlayerViewControllerDelegate {
        private let player: AVPlayer
        private let presentation: PlayerPresentation

        init(player: AVPlayer, presentation: PlayerPresentation) {
            self.player = player
            self.presentation = presentation
        }

        func playerViewController(
            _ playerViewController: AVPlayerViewController,
            willBeginFullScreenPresentationWithAnimationCoordinator coordinator: UIViewControllerTransitionCoordinator
        ) {
            presentation.fullScreen = true
        }

        func playerViewController(
            _ playerViewController: AVPlayerViewController,
            willEndFullScreenPresentationWithAnimationCoordinator coordinator: UIViewControllerTransitionCoordinator
        ) {
            // Leaving full screen must not pause: resume if it was playing when the user tapped minimise.
            let wasPlaying = player.timeControlStatus != .paused
            coordinator.animate(alongsideTransition: nil) { [presentation, player] context in
                guard !context.isCancelled else { return }
                presentation.fullScreen = false
                guard wasPlaying else { return }
                // Something (AVKit or a SwiftUI re-layout) may pause right after the transition: resume.
                for delay in [0.0, 0.4, 1.2] {
                    DispatchQueue.main.asyncAfter(deadline: .now() + delay) {
                        if player.rate == 0 && player.currentItem != nil && presentation.screenVisible { player.play() }
                    }
                }
            }
        }

        func playerViewControllerWillStartPictureInPicture(_ playerViewController: AVPlayerViewController) {
            presentation.pictureInPicture = true
        }

        func playerViewControllerDidStopPictureInPicture(_ playerViewController: AVPlayerViewController) {
            presentation.pictureInPicture = false
            // The user left the watch screen while PiP was on: closing PiP ends playback.
            if !presentation.screenVisible { player.pause() }
        }

        func playerViewController(
            _ playerViewController: AVPlayerViewController,
            restoreUserInterfaceForPictureInPictureStopWithCompletionHandler completionHandler: @escaping (Bool) -> Void
        ) {
            completionHandler(true)
        }
    }
}

struct WatchScreen: View {
    @EnvironmentObject private var session: Session
    let videoId: Int
    let categoryId: Int?
    /// Set when opened from a playlist: the list and "next" follow the playlist's order.
    var playlistId: Int? = nil

    enum EndState: Equatable {
        case playing
        case countdown(VideoCard)
        case ended(VideoCard?)
    }

    @StateObject private var controller = PlayerController()
    @State private var presentation = PlayerPresentation()
    @State private var currentId: Int?
    @State private var detail: VideoDetail?
    @State private var related: [VideoCard] = []
    @State private var endState: EndState = .playing
    @State private var secondsLeft = 5
    @State private var countdownTask: Task<Void, Never>?
    @State private var showDescription = false
    @State private var lastSaved = -1
    @State private var playlistName: String?
    @State private var blockedReason: String?
    /// "More videos" under the list: the whole library, page by page, so scrolling never runs out.
    @StateObject private var more = VideoPager()

    private var activeId: Int { currentId ?? videoId }
    private var listCategory: Int? { categoryId ?? detail?.categories.first?.id }

    var body: some View {
        if let blockedReason {
            ScreenTimeBlockedView(reason: blockedReason, screenTime: session.screenTime)
                .onAppear { controller.stop() }
        } else {
            content
        }
    }

    /// Like the YouTube app: the player stays pinned at the top and keeps playing while the
    /// title, description and other videos scroll underneath it.
    private var content: some View {
        GeometryReader { geo in
            VStack(spacing: 0) {
                ZStack {
                    Color.black
                    PlayerView(player: controller.player, presentation: presentation)
                    if detail == nil { ProgressView() }
                    endOverlay
                }
                // 16:9 across the width. Turned sideways it takes at most 60% of the height,
                // so the list underneath can still scroll.
                .frame(maxWidth: .infinity)
                .frame(height: min(geo.size.width * 9 / 16, geo.size.height * 0.6))

                ScrollViewReader { proxy in
                    ScrollView {
                        LazyVStack(alignment: .leading, spacing: 0) {
                            Color.clear.frame(height: 0).id("top")
                            if let detail { info(detail) }
                            relatedSection
                            moreSection
                        }
                    }
                    .onChange(of: activeId) { _ in
                        withAnimation { proxy.scrollTo("top", anchor: .top) }
                    }
                }
            }
        }
        .background(Theme.background.ignoresSafeArea())
        .navigationBarTitleDisplayMode(.inline)
        .task(id: activeId) { await load() }
        .onAppear {
            presentation.screenVisible = true
            controller.onTick = { seconds in save(seconds, completed: false) }
            controller.onEnded = { Task { await videoEnded() } }
            controller.onHeartbeat = { seconds in Task { await heartbeat(seconds) } }
        }
        .onDisappear {
            // Full screen and Picture in Picture cover this screen but playback must go on. SwiftUI also
            // reports "disappear" around full-screen changes, so look again a moment later and stop only
            // if the player has really left the screen (its view no longer in a window).
            if presentation.isPlayingElsewhere { return }
            Task { @MainActor in
                try? await Task.sleep(nanoseconds: 800_000_000)
                if presentation.isPlayingElsewhere || presentation.viewController?.viewIfLoaded?.window != nil { return }
                presentation.screenVisible = false
                countdownTask?.cancel()
                save(controller.currentSeconds, completed: false)
                controller.stop()
            }
        }
    }

    // MARK: sections

    @ViewBuilder
    private var relatedSection: some View {
        if !related.isEmpty {
            VStack(alignment: .leading, spacing: 10) {
                if let playlistName {
                    Text(L("watch.inPlaylist", ["name": playlistName])).font(.headline)
                } else if let name = detail?.categories.first(where: { $0.id == listCategory })?.name {
                    Text(L("watch.sameCategory", ["name": name])).font(.headline)
                }
                ForEach(related.filter { $0.id != activeId }) { video in
                    Button {
                        switchTo(video.id)
                    } label: {
                        CompactVideoRow(video: video)
                    }
                    .buttonStyle(.plain)
                }
            }
            .padding(16)
        }
    }

    /// Library videos not already in the list above.
    private var moreVideos: [VideoCard] {
        var shown = Set(related.map(\.id))
        shown.insert(activeId)
        return more.items.filter { !shown.contains($0.id) }
    }

    @ViewBuilder
    private var moreSection: some View {
        let videos = moreVideos
        if !videos.isEmpty {
            Text(L("watch.moreVideos"))
                .font(.headline)
                .padding(.horizontal, 16)
                .padding(.top, related.isEmpty ? 16 : 0)
                .padding(.bottom, 10)
            ForEach(videos) { video in
                Button {
                    switchTo(video.id)
                } label: {
                    CompactVideoRow(video: video)
                }
                .buttonStyle(.plain)
                .padding(.horizontal, 16)
                .padding(.bottom, 10)
            }
        }
        if more.loading {
            ProgressView().frame(maxWidth: .infinity).padding()
        } else if more.hasMore {
            // Reaching the bottom loads the next page. The id changes with each page, so this
            // fires again even when a whole page was already in the list above.
            Color.clear
                .frame(height: 1)
                .id("more-\(more.items.count)")
                .onAppear { loadMore() }
        }
        Color.clear.frame(height: 24)
    }

    private func loadMore() {
        Task { try? await more.loadMore(api: session.api, categoryId: nil, query: nil) }
    }

    @ViewBuilder
    private func info(_ video: VideoDetail) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(video.title).font(.title3.bold())
            HStack(spacing: 10) {
                OfflineButton(video: video)
                TimeLeftPill(screenTime: session.screenTime)
            }
            HStack(alignment: .center) {
                if let channel = video.channelName {
                    Text(channel).font(.subheadline.weight(.medium))
                }
                Spacer()
                Toggle(isOn: Binding(
                    get: { session.me?.autoplayNext ?? false },
                    set: { value in Task { await session.setAutoplay(value) } }
                )) {
                    Text(L("watch.autoplay")).font(.subheadline)
                }
                .fixedSize()
                .tint(Theme.accent)
            }
            if !video.categories.isEmpty {
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack {
                        ForEach(video.categories) { c in
                            Text(c.name)
                                .font(.caption.weight(.medium))
                                .padding(.horizontal, 10)
                                .padding(.vertical, 5)
                                .background(Theme.surface2)
                                .cornerRadius(20)
                        }
                    }
                }
            }
            if let text = video.description, !text.isEmpty {
                VStack(alignment: .leading, spacing: 6) {
                    Text(text).font(.footnote).lineLimit(showDescription ? nil : 3)
                    Button(showDescription ? L("common.collapse") : L("common.seeMore")) { showDescription.toggle() }
                        .font(.footnote.bold())
                        .foregroundColor(.white)
                }
                .padding(12)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(Theme.surface)
                .cornerRadius(12)
            }
        }
        .padding(16)
    }

    @ViewBuilder
    private var endOverlay: some View {
        switch endState {
        case .playing:
            EmptyView()
        case let .countdown(next):
            ZStack {
                Color.black.opacity(0.92)
                VStack(spacing: 12) {
                    Text(L("watch.nextIn", ["n": secondsLeft])).font(.footnote).foregroundColor(Theme.muted)
                    Text(next.title).font(.headline).multilineTextAlignment(.center).lineLimit(2).padding(.horizontal)
                    HStack(spacing: 12) {
                        Button(L("common.cancel")) {
                            countdownTask?.cancel()
                            endState = .ended(next)
                        }
                        .buttonStyle(PillButtonStyle(filled: false))
                        Button {
                            countdownTask?.cancel()
                            switchTo(next.id)
                        } label: {
                            Label(L("watch.playNow"), systemImage: "play.fill")
                        }
                        .buttonStyle(PillButtonStyle(filled: true))
                    }
                }
            }
        case let .ended(next):
            ZStack {
                Color.black.opacity(0.92)
                VStack(spacing: 14) {
                    if let next {
                        Button {
                            switchTo(next.id)
                        } label: {
                            VStack(spacing: 4) {
                                Text(L("watch.upNext")).font(.caption2.bold()).foregroundColor(Theme.muted)
                                Text(next.title).font(.headline).multilineTextAlignment(.center).lineLimit(2)
                            }
                            .padding(.horizontal)
                        }
                        .buttonStyle(.plain)
                    } else {
                        Text(L("watch.endOfList")).foregroundColor(Theme.muted)
                    }
                    Button {
                        endState = .playing
                        controller.replay()
                    } label: {
                        Label(L("watch.replay"), systemImage: "arrow.counterclockwise")
                    }
                    .buttonStyle(PillButtonStyle(filled: false))
                }
            }
        }
    }

    // MARK: actions

    private func switchTo(_ id: Int) {
        save(controller.currentSeconds, completed: false)
        endState = .playing
        currentId = id
    }

    private func load() async {
        guard let api = session.api else { return }
        // SwiftUI restarts .task when the screen reappears (after full screen or PiP): keep the video playing.
        if controller.loadedId == activeId && detail?.id == activeId { return }
        countdownTask?.cancel()
        endState = .playing
        lastSaved = -1
        do {
            let video: VideoDetail = try await api.get("/me/videos/\(activeId)")
            detail = video
            if session.screenTime == nil { await session.loadScreenTime() }
            if let url = api.absolute(video.streamUrl) {
                let pos = video.positionSec ?? 0
                let duration = video.durationSec ?? 0
                let resume = (!video.completed && pos > 5 && (duration == 0 || pos < duration - 5)) ? pos : 0
                controller.load(id: video.id, url: url, startAt: resume)
            }
            if let playlistId {
                let playlist: PlaylistDetail = try await api.get("/me/playlists/\(playlistId)")
                playlistName = playlist.name
                related = playlist.items
            } else {
                let page: VideoPage = try await api.get("/me/videos", query: [
                    "category_id": (categoryId ?? video.categories.first?.id).map { String($0) },
                    "page_size": "30",
                ])
                related = page.items
            }
            if more.items.isEmpty { try? await more.reset(api: api, categoryId: nil, query: nil) }
        } catch {
            if case let APIError.server(status, code) = error, status == 403, ScreenTime.blockingCodes.contains(code) {
                await session.loadScreenTime()
                blockedReason = code
            } else {
                session.handle(error)
            }
        }
    }

    private func save(_ seconds: Int, completed: Bool) {
        guard let api = session.api, detail?.id == activeId else { return }
        if !completed && (seconds < 1 || seconds == lastSaved) { return }
        lastSaved = seconds
        let id = activeId
        Task {
            let _: ProgressOut? = try? await api.send(
                "PUT", "/me/progress/\(id)", body: ProgressBody(position_sec: seconds, completed: completed))
        }
    }

    private func videoEnded() async {
        save(controller.currentSeconds, completed: true)
        guard let api = session.api else { return }
        var next: VideoCard?
        do {
            let res: NextVideo = try await api.get(
                "/me/videos/\(activeId)/next",
                query: ["category_id": listCategory.map { String($0) }, "playlist_id": playlistId.map { String($0) }])
            next = res.next
        } catch {
            next = nil
        }
        if let next, session.me?.autoplayNext == true {
            endState = .countdown(next)
            startCountdown(next)
        } else {
            endState = .ended(next)
        }
    }

    /// Count the seconds played; the server answers whether watching may go on.
    private func heartbeat(_ seconds: Int) async {
        guard let api = session.api else { return }
        do {
            let st: ScreenTime = try await api.send("POST", "/me/screen-time/heartbeat", body: HeartbeatBody(seconds: seconds))
            session.updateScreenTime(st)
            if !st.allowedNow, let reason = st.reason {
                save(controller.currentSeconds, completed: false)
                controller.player.pause()
                blockedReason = reason
            }
        } catch {
            // A moment without network: the next heartbeat carries on.
        }
    }

    private func startCountdown(_ next: VideoCard) {
        countdownTask?.cancel()
        secondsLeft = 5
        countdownTask = Task { @MainActor in
            while secondsLeft > 0 {
                try? await Task.sleep(nanoseconds: 1_000_000_000)
                if Task.isCancelled { return }
                secondsLeft -= 1
            }
            if case .countdown = endState { switchTo(next.id) }
        }
    }
}

struct PillButtonStyle: ButtonStyle {
    let filled: Bool

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.subheadline.weight(.semibold))
            .padding(.horizontal, 18)
            .padding(.vertical, 10)
            .background(filled ? Color.white : Theme.surface2)
            .foregroundColor(filled ? .black : .white)
            .clipShape(Capsule())
            .opacity(configuration.isPressed ? 0.7 : 1)
    }
}
