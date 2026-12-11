import AVFoundation
import AVKit
import SwiftUI

/// Owns the single AVPlayer for the watch screen. Switching videos replaces the item,
/// so autoplay of the next video and Picture in Picture keep working.
@MainActor
final class PlayerController: ObservableObject {
    let player = AVPlayer()
    var onTick: ((Int) -> Void)?
    var onEnded: (() -> Void)?
    private var timeObserver: Any?
    private var endObserver: NSObjectProtocol?

    init() {
        timeObserver = player.addPeriodicTimeObserver(
            forInterval: CMTime(seconds: 10, preferredTimescale: 1), queue: .main
        ) { [weak self] time in
            Task { @MainActor in
                guard let self, self.player.rate > 0, time.seconds.isFinite else { return }
                self.onTick?(Int(time.seconds))
            }
        }
    }

    var currentSeconds: Int {
        let s = player.currentTime().seconds
        return s.isFinite ? Int(s) : 0
    }

    func load(url: URL, startAt: Int) {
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
        player.pause()
        if let endObserver { NotificationCenter.default.removeObserver(endObserver) }
        endObserver = nil
    }
}

struct PlayerView: UIViewControllerRepresentable {
    let player: AVPlayer

    func makeUIViewController(context: Context) -> AVPlayerViewController {
        let vc = AVPlayerViewController()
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
}

struct WatchScreen: View {
    @EnvironmentObject private var session: Session
    let videoId: Int
    let categoryId: Int?

    enum EndState: Equatable {
        case playing
        case countdown(VideoCard)
        case ended(VideoCard?)
    }

    @StateObject private var controller = PlayerController()
    @State private var currentId: Int?
    @State private var detail: VideoDetail?
    @State private var related: [VideoCard] = []
    @State private var endState: EndState = .playing
    @State private var secondsLeft = 5
    @State private var countdownTask: Task<Void, Never>?
    @State private var showDescription = false
    @State private var lastSaved = -1

    private var activeId: Int { currentId ?? videoId }
    private var listCategory: Int? { categoryId ?? detail?.categories.first?.id }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                ZStack {
                    Color.black
                    PlayerView(player: controller.player)
                    if detail == nil { ProgressView() }
                    endOverlay
                }
                .aspectRatio(16 / 9, contentMode: .fit)

                if let detail { info(detail) }

                if !related.isEmpty {
                    VStack(alignment: .leading, spacing: 10) {
                        if let name = detail?.categories.first(where: { $0.id == listCategory })?.name {
                            Text("Cùng danh mục: \(name)").font(.headline)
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
        }
        .background(Theme.background.ignoresSafeArea())
        .navigationBarTitleDisplayMode(.inline)
        .task(id: activeId) { await load() }
        .onAppear {
            controller.onTick = { seconds in save(seconds, completed: false) }
            controller.onEnded = { Task { await videoEnded() } }
        }
        .onDisappear {
            countdownTask?.cancel()
            save(controller.currentSeconds, completed: false)
            controller.stop()
        }
    }

    // MARK: sections

    @ViewBuilder
    private func info(_ video: VideoDetail) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(video.title).font(.title3.bold())
            HStack(alignment: .center) {
                if let channel = video.channelName {
                    Text(channel).font(.subheadline.weight(.medium))
                }
                Spacer()
                Toggle(isOn: Binding(
                    get: { session.me?.autoplayNext ?? false },
                    set: { value in Task { await session.setAutoplay(value) } }
                )) {
                    Text("Tự phát kế tiếp").font(.subheadline)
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
                    Button(showDescription ? "Thu gọn" : "Xem thêm") { showDescription.toggle() }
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
                    Text("Video tiếp theo sau \(secondsLeft) giây").font(.footnote).foregroundColor(Theme.muted)
                    Text(next.title).font(.headline).multilineTextAlignment(.center).lineLimit(2).padding(.horizontal)
                    HStack(spacing: 12) {
                        Button("Hủy") {
                            countdownTask?.cancel()
                            endState = .ended(next)
                        }
                        .buttonStyle(PillButtonStyle(filled: false))
                        Button {
                            countdownTask?.cancel()
                            switchTo(next.id)
                        } label: {
                            Label("Phát ngay", systemImage: "play.fill")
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
                                Text("TIẾP THEO").font(.caption2.bold()).foregroundColor(Theme.muted)
                                Text(next.title).font(.headline).multilineTextAlignment(.center).lineLimit(2)
                            }
                            .padding(.horizontal)
                        }
                        .buttonStyle(.plain)
                    } else {
                        Text("Đã xem hết danh sách này.").foregroundColor(Theme.muted)
                    }
                    Button {
                        endState = .playing
                        controller.replay()
                    } label: {
                        Label("Xem lại", systemImage: "arrow.counterclockwise")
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
        countdownTask?.cancel()
        endState = .playing
        lastSaved = -1
        do {
            let video: VideoDetail = try await api.get("/me/videos/\(activeId)")
            detail = video
            if let url = api.absolute(video.streamUrl) {
                let pos = video.positionSec ?? 0
                let duration = video.durationSec ?? 0
                let resume = (!video.completed && pos > 5 && (duration == 0 || pos < duration - 5)) ? pos : 0
                controller.load(url: url, startAt: resume)
            }
            let page: VideoPage = try await api.get("/me/videos", query: [
                "category_id": (categoryId ?? video.categories.first?.id).map { String($0) },
                "page_size": "30",
            ])
            related = page.items
        } catch {
            session.handle(error)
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
                "/me/videos/\(activeId)/next", query: ["category_id": listCategory.map { String($0) }])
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
