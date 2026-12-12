import AVKit
import SwiftUI

// MARK: - Watch time

/// Shown instead of a video when the daily time is used up or it's outside the allowed hours.
struct ScreenTimeBlockedView: View {
    let reason: String
    let screenTime: ScreenTime?

    private var outside: Bool { reason == "outside_allowed_hours" }

    var body: some View {
        VStack(spacing: 16) {
            Spacer()
            Text(outside ? "🌙" : "⏰").font(.system(size: 64))
            Text(outside ? L("st.outsideTitle") : L("st.timeUpTitle"))
                .font(.title2.bold())
                .multilineTextAlignment(.center)
            Text(message).foregroundColor(Theme.muted).multilineTextAlignment(.center)
            Text(L("st.askParent")).font(.footnote).foregroundColor(Theme.muted).multilineTextAlignment(.center)
            Spacer()
        }
        .padding(32)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Theme.background.ignoresSafeArea())
    }

    private var message: String {
        if outside, let start = screenTime?.windowStart, let end = screenTime?.windowEnd {
            return L("st.outsideBody", ["start": start, "end": end])
        }
        return outside ? L("err.outside_allowed_hours") : L("st.timeUpBody")
    }
}

/// "N min left today", only for profiles with a daily limit.
struct TimeLeftPill: View {
    let screenTime: ScreenTime?

    var body: some View {
        if let st = screenTime, st.allowedNow, let remaining = st.remainingSec {
            let minutes = Int((Double(remaining) / 60).rounded(.up))
            Text(L("st.left", ["min": minutes]))
                .font(.caption.weight(.semibold))
                .padding(.horizontal, 10)
                .padding(.vertical, 5)
                .background(minutes <= 5 ? Theme.accent.opacity(0.25) : Theme.surface2)
                .foregroundColor(minutes <= 5 ? Theme.accent : Theme.muted)
                .clipShape(Capsule())
        }
    }
}

// MARK: - Playlists

struct PlaylistScreen: View {
    @EnvironmentObject private var session: Session
    let playlistId: Int
    let title: String
    @State private var playlist: PlaylistDetail?

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                if let text = playlist?.description, !text.isEmpty {
                    Text(text).font(.subheadline).foregroundColor(Theme.muted).padding(.horizontal, 16)
                }
                if let playlist {
                    if playlist.items.isEmpty {
                        EmptyStateView(title: L("list.playlistEmpty"))
                    }
                    VideoGrid(videos: playlist.items, categoryId: nil, playlistId: playlist.id, onReachEnd: {})
                } else {
                    ProgressView().frame(maxWidth: .infinity).padding(.top, 60)
                }
            }
            .padding(.vertical, 12)
        }
        .background(Theme.background.ignoresSafeArea())
        .navigationTitle(playlist?.name ?? title)
        .task(id: session.serverGeneration) { await load() }
        .refreshable { await load() }
    }

    private func load() async {
        guard let api = session.api else { return }
        do {
            playlist = try await api.get("/me/playlists/\(playlistId)")
        } catch {
            session.handle(error)
        }
    }
}

// MARK: - Offline

/// Save / saving / saved button under a video (only for profiles allowed to save videos).
struct OfflineButton: View {
    @EnvironmentObject private var session: Session
    @ObservedObject private var store = OfflineStore.shared
    let video: VideoDetail
    @State private var confirmDelete = false

    var body: some View {
        if let me = session.me, me.canSaveOffline || store.entry(profileId: me.id, videoId: video.id) != nil {
            switch store.status(profileId: me.id, videoId: video.id) {
            case .none:
                Button {
                    Task {
                        if let api = session.api { await store.download(video, profileId: me.id, api: api) }
                    }
                } label: {
                    Label(L("off.save"), systemImage: "arrow.down.circle")
                }
                .buttonStyle(PillButtonStyle(filled: false))
            case let .downloading(value):
                HStack(spacing: 8) {
                    ProgressView(value: value).frame(width: 70).tint(Theme.accent)
                    Text(L("off.saving", ["pct": Int(value * 100)])).font(.caption).foregroundColor(Theme.muted)
                    Button {
                        store.delete(profileId: me.id, videoId: video.id)
                    } label: {
                        Image(systemName: "xmark.circle.fill").foregroundColor(Theme.muted)
                    }
                    .accessibilityLabel(L("common.cancel"))
                }
            case let .failed(reason):
                OfflineRetryRow(profileId: me.id, videoId: video.id, reason: reason)
            case .saved:
                Button {
                    confirmDelete = true
                } label: {
                    Label(L("off.saved"), systemImage: "checkmark.circle.fill")
                }
                .buttonStyle(PillButtonStyle(filled: false))
                .confirmationDialog(L("off.deleteTitle"), isPresented: $confirmDelete, titleVisibility: .visible) {
                    Button(L("off.delete"), role: .destructive) { store.delete(profileId: me.id, videoId: video.id) }
                    Button(L("common.cancel"), role: .cancel) {}
                }
            }
        }
    }
}

/// A download that stopped: the reason and "Try again" (a fresh link is fetched from the server).
struct OfflineRetryRow: View {
    @EnvironmentObject private var session: Session
    @ObservedObject private var store = OfflineStore.shared
    let profileId: Int
    let videoId: Int
    let reason: String

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Label(L("off.failed"), systemImage: "exclamationmark.triangle.fill")
                .font(.caption.weight(.semibold))
                .foregroundColor(Theme.accent)
            Text(reason).font(.caption2).foregroundColor(Theme.muted).lineLimit(3)
            HStack(spacing: 10) {
                Button(L("common.retry")) {
                    Task {
                        if let api = session.api { await store.retry(profileId: profileId, videoId: videoId, api: api) }
                    }
                }
                .buttonStyle(PillButtonStyle(filled: false))
                .disabled(session.api == nil || session.reachability != .ok)
                Button(L("off.delete"), role: .destructive) { store.delete(profileId: profileId, videoId: videoId) }
                    .font(.caption)
                    .buttonStyle(.borderless)
            }
        }
    }
}

struct OfflineThumbnail: View {
    let video: OfflineVideo

    var body: some View {
        Group {
            if let image = UIImage(contentsOfFile: OfflineStore.thumbFile(video.profileId, video.videoId).path) {
                Image(uiImage: image).resizable().scaledToFill()
            } else {
                ZStack {
                    Theme.surface2
                    Image(systemName: "film").foregroundColor(Theme.muted)
                }
            }
        }
        .aspectRatio(16 / 9, contentMode: .fit)
        .clipped()
        .cornerRadius(10)
    }
}

/// Videos saved on this phone for the current (or last) profile. Works without a connection.
struct DownloadsScreen: View {
    @EnvironmentObject private var session: Session
    @ObservedObject private var store = OfflineStore.shared

    private var profileId: Int? { session.me?.id ?? store.profile?.id }
    private var items: [OfflineVideo] { profileId.map { store.items(for: $0) } ?? [] }
    private var downloading: [OfflineVideo] {
        store.videos.filter { $0.profileId == profileId && !$0.complete }
    }

    var body: some View {
        List {
            if !downloading.isEmpty {
                Section(header: Text(L("off.inProgress"))) {
                    ForEach(downloading) { item in
                        HStack(spacing: 12) {
                            OfflineThumbnail(video: item).frame(width: 110)
                            VStack(alignment: .leading, spacing: 6) {
                                Text(item.title).font(.subheadline).lineLimit(2)
                                if let failure = item.failure {
                                    OfflineRetryRow(profileId: item.profileId, videoId: item.videoId, reason: failure)
                                } else {
                                    ProgressView(value: store.progress[item.id] ?? 0).tint(Theme.accent)
                                    Text(L("off.keepOpen")).font(.caption2).foregroundColor(Theme.muted)
                                }
                            }
                        }
                        .listRowBackground(Theme.background)
                    }
                    .onDelete { offsets in
                        for i in offsets { store.delete(profileId: downloading[i].profileId, videoId: downloading[i].videoId) }
                    }
                }
            }
            Section(header: Text(sizeText)) {
                ForEach(items) { item in
                    NavigationLink {
                        OfflineWatchScreen(video: item)
                    } label: {
                        OfflineVideoRow(video: item)
                    }
                    .listRowBackground(Theme.background)
                }
                .onDelete { offsets in
                    for i in offsets { store.delete(profileId: items[i].profileId, videoId: items[i].videoId) }
                }
            }
        }
        .listStyle(.plain)
        .overlay {
            if items.isEmpty && downloading.isEmpty {
                EmptyStateView(title: L("off.empty"), message: L("off.emptyHint"))
            }
        }
        .background(Theme.background.ignoresSafeArea())
        .navigationTitle(L("tab.downloads"))
    }

    private var sizeText: String {
        let bytes = profileId.map { store.totalBytes(for: $0) } ?? 0
        return L("off.total", ["n": items.count, "size": ByteCountFormatter.string(fromByteCount: bytes, countStyle: .file)])
    }
}

/// Plays a saved file. Watch time is still counted: sent to the server when it answers,
/// otherwise kept on the phone and enforced with the last limit the server sent.
/// Same layout as the online player: pinned at the top, the other saved videos scroll underneath.
struct OfflineWatchScreen: View {
    @EnvironmentObject private var session: Session
    @ObservedObject private var store = OfflineStore.shared
    let video: OfflineVideo

    @StateObject private var controller = PlayerController()
    @State private var presentation = PlayerPresentation()
    @State private var blockedReason: String?
    /// The video playing now: starts as `video`, changes when another saved video is tapped.
    @State private var current: OfflineVideo?

    private var playing: OfflineVideo { current ?? video }
    private var others: [OfflineVideo] {
        store.items(for: playing.profileId).filter { $0.videoId != playing.videoId }
    }

    var body: some View {
        if let blockedReason {
            ScreenTimeBlockedView(reason: blockedReason, screenTime: session.screenTime)
                .onAppear { controller.stop() }
        } else {
            content
        }
    }

    private var content: some View {
        GeometryReader { geo in
            VStack(spacing: 0) {
                ZStack {
                    Color.black
                    PlayerView(player: controller.player, presentation: presentation)
                }
                .frame(maxWidth: .infinity)
                .frame(height: min(geo.size.width * 9 / 16, geo.size.height * 0.6))

                ScrollViewReader { proxy in
                    ScrollView {
                        LazyVStack(alignment: .leading, spacing: 8) {
                            Color.clear.frame(height: 0).id("top")
                            Text(playing.title).font(.title3.bold())
                            if let channel = playing.channelName {
                                Text(channel).font(.subheadline.weight(.medium))
                            }
                            Label(L("off.playingSaved"), systemImage: "arrow.down.circle.fill")
                                .font(.caption)
                                .foregroundColor(Theme.muted)
                            if let text = playing.description, !text.isEmpty {
                                Text(text).font(.footnote).foregroundColor(Theme.muted).lineLimit(6)
                            }
                            if !others.isEmpty {
                                Text(L("off.otherSaved")).font(.headline).padding(.top, 12)
                                ForEach(others) { item in
                                    Button {
                                        switchTo(item)
                                    } label: {
                                        OfflineVideoRow(video: item)
                                    }
                                    .buttonStyle(.plain)
                                }
                            }
                        }
                        .padding(16)
                    }
                    .onChange(of: playing.videoId) { _ in
                        withAnimation { proxy.scrollTo("top", anchor: .top) }
                    }
                }
            }
        }
        .background(Theme.background.ignoresSafeArea())
        .navigationBarTitleDisplayMode(.inline)
        .onAppear(perform: start)
        .onDisappear {
            if presentation.isPlayingElsewhere { return }
            Task { @MainActor in
                try? await Task.sleep(nanoseconds: 800_000_000)
                if presentation.isPlayingElsewhere || presentation.viewController?.viewIfLoaded?.window != nil { return }
                presentation.screenVisible = false
                savePosition()
                controller.stop()
            }
        }
    }

    private func savePosition() {
        store.updatePosition(
            profileId: playing.profileId, videoId: playing.videoId, seconds: controller.currentSeconds, completed: false)
    }

    private func start() {
        presentation.screenVisible = true
        guard controller.loadedId != playing.videoId else { return }
        play(playing)
    }

    private func switchTo(_ item: OfflineVideo) {
        savePosition()
        current = item
        play(item)
    }

    private func play(_ item: OfflineVideo) {
        let status = store.localStatus(profileId: item.profileId)
        if !status.allowed, let reason = status.reason {
            blockedReason = reason
            return
        }
        controller.onTick = { seconds in
            store.updatePosition(profileId: item.profileId, videoId: item.videoId, seconds: seconds, completed: false)
        }
        controller.onEnded = {
            store.updatePosition(
                profileId: item.profileId, videoId: item.videoId, seconds: item.durationSec ?? 0, completed: true)
        }
        controller.onHeartbeat = { seconds in Task { await count(seconds, item) } }
        // Latest saved position (the list entry may be older than what was just watched).
        let saved = store.entry(profileId: item.profileId, videoId: item.videoId) ?? item
        let duration = saved.durationSec ?? 0
        let resume = (!saved.completed && saved.positionSec > 5 && (duration == 0 || saved.positionSec < duration - 5))
            ? saved.positionSec : 0
        controller.load(id: item.videoId, url: OfflineStore.videoFile(item.profileId, item.videoId), startAt: resume)
    }

    private func count(_ seconds: Int, _ item: OfflineVideo) async {
        var reported = false
        if let api = session.api, session.me?.id == item.profileId, session.reachability == .ok {
            if let st: ScreenTime = try? await api.send(
                "POST", "/me/screen-time/heartbeat", body: HeartbeatBody(seconds: seconds)) {
                session.updateScreenTime(st)
                reported = true
            }
        }
        if !reported { store.addOfflineUsage(profileId: item.profileId, seconds: seconds) }
        let status = store.localStatus(profileId: item.profileId)
        if !status.allowed, let reason = status.reason {
            savePosition()
            controller.player.pause()
            blockedReason = reason
        }
    }
}

/// One saved video in a list: thumbnail, title, channel, length.
struct OfflineVideoRow: View {
    let video: OfflineVideo

    var body: some View {
        HStack(spacing: 12) {
            OfflineThumbnail(video: video).frame(width: 110)
            VStack(alignment: .leading, spacing: 4) {
                Text(video.title).font(.subheadline.weight(.medium)).lineLimit(2)
                if let channel = video.channelName {
                    Text(channel).font(.caption).foregroundColor(Theme.muted).lineLimit(1)
                }
                Text(Format.duration(video.durationSec)).font(.caption2).foregroundColor(Theme.muted)
            }
            Spacer(minLength: 0)
        }
        .contentShape(Rectangle())
    }
}

/// The saved videos instead of the online app: entered by itself when no server answers or the
/// phone has no network, or from "Watch saved videos" while connecting.
struct OfflineModeView: View {
    @EnvironmentObject private var session: Session
    @State private var busy = false

    private var reconnected: Bool { session.reachability == .ok }

    var body: some View {
        NavigationView {
            DownloadsScreen()
                .safeAreaInset(edge: .top) {
                    HStack(spacing: 10) {
                        Image(systemName: reconnected ? "wifi" : "wifi.exclamationmark")
                        Text(reconnected ? L("off.reconnected") : L("off.banner"))
                            .font(.footnote.weight(.semibold))
                        Spacer()
                        if reconnected {
                            Button(L("off.backOnline")) { session.leaveOffline() }
                                .font(.footnote.bold())
                                .accessibilityIdentifier("offline.backOnline")
                        } else {
                            Button {
                                Task {
                                    busy = true
                                    if await session.resolveServer() { session.leaveOffline() }
                                    busy = false
                                }
                            } label: {
                                if busy { ProgressView() } else { Text(L("common.retry")).font(.footnote.bold()) }
                            }
                            .disabled(busy)
                            Button {
                                session.editServers()
                            } label: {
                                Image(systemName: "gearshape")
                            }
                            .accessibilityLabel(L("server.settings"))
                        }
                    }
                    .padding(12)
                    .background(Theme.surface2)
                }
        }
        .navigationViewStyle(.stack)
    }
}
