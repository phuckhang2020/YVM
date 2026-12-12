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
                                ProgressView(value: store.progress[item.id] ?? 0).tint(Theme.accent)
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
                        HStack(spacing: 12) {
                            OfflineThumbnail(video: item).frame(width: 110)
                            VStack(alignment: .leading, spacing: 4) {
                                Text(item.title).font(.subheadline.weight(.medium)).lineLimit(2)
                                if let channel = item.channelName {
                                    Text(channel).font(.caption).foregroundColor(Theme.muted).lineLimit(1)
                                }
                                Text(Format.duration(item.durationSec)).font(.caption2).foregroundColor(Theme.muted)
                            }
                        }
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
struct OfflineWatchScreen: View {
    @EnvironmentObject private var session: Session
    @ObservedObject private var store = OfflineStore.shared
    let video: OfflineVideo

    @StateObject private var controller = PlayerController()
    @State private var presentation = PlayerPresentation()
    @State private var blockedReason: String?

    var body: some View {
        if let blockedReason {
            ScreenTimeBlockedView(reason: blockedReason, screenTime: session.screenTime)
                .onAppear { controller.stop() }
        } else {
            content
        }
    }

    private var content: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                ZStack {
                    Color.black
                    PlayerView(player: controller.player, presentation: presentation)
                }
                .aspectRatio(16 / 9, contentMode: .fit)
                VStack(alignment: .leading, spacing: 8) {
                    Text(video.title).font(.title3.bold())
                    if let channel = video.channelName {
                        Text(channel).font(.subheadline.weight(.medium))
                    }
                    Label(L("off.playingSaved"), systemImage: "arrow.down.circle.fill")
                        .font(.caption)
                        .foregroundColor(Theme.muted)
                    if let text = video.description, !text.isEmpty {
                        Text(text).font(.footnote).foregroundColor(Theme.muted).lineLimit(6)
                    }
                }
                .padding(.horizontal, 16)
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
                store.updatePosition(
                    profileId: video.profileId, videoId: video.videoId, seconds: controller.currentSeconds, completed: false)
                controller.stop()
            }
        }
    }

    private func start() {
        presentation.screenVisible = true
        let status = store.localStatus(profileId: video.profileId)
        if !status.allowed, let reason = status.reason {
            blockedReason = reason
            return
        }
        controller.onTick = { seconds in
            store.updatePosition(profileId: video.profileId, videoId: video.videoId, seconds: seconds, completed: false)
        }
        controller.onEnded = {
            store.updatePosition(
                profileId: video.profileId, videoId: video.videoId, seconds: video.durationSec ?? 0, completed: true)
        }
        controller.onHeartbeat = { seconds in Task { await count(seconds) } }
        guard controller.loadedId != video.videoId else { return }
        let duration = video.durationSec ?? 0
        let resume = (!video.completed && video.positionSec > 5 && (duration == 0 || video.positionSec < duration - 5))
            ? video.positionSec : 0
        controller.load(id: video.videoId, url: OfflineStore.videoFile(video.profileId, video.videoId), startAt: resume)
    }

    private func count(_ seconds: Int) async {
        var reported = false
        if let api = session.api, session.me?.id == video.profileId {
            if let st: ScreenTime = try? await api.send(
                "POST", "/me/screen-time/heartbeat", body: HeartbeatBody(seconds: seconds)) {
                session.updateScreenTime(st)
                reported = true
            }
        }
        if !reported { store.addOfflineUsage(profileId: video.profileId, seconds: seconds) }
        let status = store.localStatus(profileId: video.profileId)
        if !status.allowed, let reason = status.reason {
            store.updatePosition(
                profileId: video.profileId, videoId: video.videoId, seconds: controller.currentSeconds, completed: false)
            controller.player.pause()
            blockedReason = reason
        }
    }
}

/// Neither server answers but videos are saved: show them instead of a dead end.
struct OfflineModeView: View {
    @EnvironmentObject private var session: Session
    @State private var busy = false

    var body: some View {
        NavigationView {
            DownloadsScreen()
                .safeAreaInset(edge: .top) {
                    HStack(spacing: 10) {
                        Image(systemName: "wifi.exclamationmark")
                        Text(L("off.banner")).font(.footnote.weight(.semibold))
                        Spacer()
                        Button {
                            Task {
                                busy = true
                                await session.resolveServer()
                                busy = false
                            }
                        } label: {
                            if busy { ProgressView() } else { Text(L("common.retry")).font(.footnote.bold()) }
                        }
                        .disabled(busy)
                    }
                    .padding(12)
                    .background(Theme.surface2)
                }
        }
        .navigationViewStyle(.stack)
    }
}
