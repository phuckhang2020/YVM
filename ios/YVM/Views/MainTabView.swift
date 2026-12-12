import SwiftUI

struct MainTabView: View {
    @EnvironmentObject private var session: Session
    @ObservedObject private var store = OfflineStore.shared

    private var showDownloads: Bool {
        guard let me = session.me else { return false }
        return me.canSaveOffline || !store.items(for: me.id).isEmpty
    }

    var body: some View {
        TabView {
            NavigationView { HomeScreen() }
                .navigationViewStyle(.stack)
                .tabItem { Label(L("tab.home"), systemImage: "house.fill") }
            NavigationView { SearchScreen() }
                .navigationViewStyle(.stack)
                .tabItem { Label(L("tab.search"), systemImage: "magnifyingglass") }
            NavigationView { HistoryScreen() }
                .navigationViewStyle(.stack)
                .tabItem { Label(L("tab.history"), systemImage: "clock.arrow.circlepath") }
            if showDownloads {
                NavigationView { DownloadsScreen() }
                    .navigationViewStyle(.stack)
                    .tabItem { Label(L("tab.downloads"), systemImage: "arrow.down.circle") }
            }
        }
    }
}

/// Toolbar items shared by the tabs: admin shortcut and the profile menu.
struct ProfileToolbar: ToolbarContent {
    @EnvironmentObject private var session: Session
    @Binding var showAdmin: Bool

    var body: some ToolbarContent {
        ToolbarItem(placement: .navigationBarLeading) {
            HStack(spacing: 6) {
                LogoMark(size: 26)
                Text("YVM").font(.headline)
            }
        }
        ToolbarItemGroup(placement: .navigationBarTrailing) {
            Button {
                showAdmin = true
            } label: {
                Image(systemName: "checkmark.shield")
            }
            .accessibilityLabel(L("common.admin"))
            if let me = session.me {
                Menu {
                    Text(me.name)
                    Text(L("app.version", ["v": AppInfo.display]))
                    if let kind = session.activeKind {
                        Text(L("server.using", ["name": kind.label]))
                    }
                    Button(L("menu.switchProfile"), action: session.signOut)
                    Button(L("server.settings"), action: session.editServers)
                } label: {
                    AvatarView(id: me.id, name: me.name, avatar: me.avatar, size: 30)
                }
                .accessibilityLabel(L("menu.profile", ["name": me.name]))
            }
        }
    }
}

struct HomeScreen: View {
    @EnvironmentObject private var session: Session
    @State private var continueWatching: [VideoCard] = []
    @State private var rows: [(Category, [VideoCard])] = []
    @State private var playlists: [PlaylistDetail] = []
    @State private var loading = true
    @State private var showAdmin = false

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 28) {
                CategoryChips()
                if session.screenTime?.remainingSec != nil {
                    TimeLeftPill(screenTime: session.screenTime).padding(.horizontal, 16)
                }
                if loading && rows.isEmpty {
                    ProgressView().frame(maxWidth: .infinity).padding(.top, 60)
                }
                VideoRowView(title: L("home.continue"), videos: continueWatching, categoryId: nil, category: nil)
                ForEach(playlists) { playlist in
                    VideoRowView(
                        title: playlist.name, videos: Array(playlist.items.prefix(12)), categoryId: nil, category: nil,
                        playlist: playlist)
                }
                ForEach(rows, id: \.0.id) { category, videos in
                    VideoRowView(title: category.name, videos: videos, categoryId: category.id, category: category)
                }
                if !loading && session.visibleCategories.isEmpty && playlists.isEmpty {
                    EmptyStateView(
                        title: L("home.empty"),
                        message: L("home.emptyHint"))
                }
            }
            .padding(.vertical, 12)
        }
        .background(Theme.background.ignoresSafeArea())
        .navigationBarTitleDisplayMode(.inline)
        .toolbar { ProfileToolbar(showAdmin: $showAdmin) }
        .fullScreenCover(isPresented: $showAdmin) { AdminSheet() }
        .task(id: session.serverGeneration) { await load() }
        .refreshable { await load() }
    }

    private func load() async {
        guard let api = session.api else { return }
        loading = true
        do {
            try await session.refresh()
            let cont: VideoPage = try await api.get("/me/continue", query: ["page_size": "12"])
            var loaded: [(Category, [VideoCard])] = []
            for category in session.visibleCategories {
                let page: VideoPage = try await api.get(
                    "/me/videos", query: ["category_id": String(category.id), "page_size": "12"])
                loaded.append((category, page.items))
            }
            var loadedPlaylists: [PlaylistDetail] = []
            let summaries: [PlaylistSummary] = (try? await api.get("/me/playlists")) ?? []
            for summary in summaries where summary.videoCount > 0 {
                if let detail: PlaylistDetail = try? await api.get("/me/playlists/\(summary.id)") {
                    loadedPlaylists.append(detail)
                }
            }
            continueWatching = cont.items
            playlists = loadedPlaylists
            rows = loaded
            await session.loadScreenTime()
        } catch {
            session.handle(error)
        }
        loading = false
    }
}

struct CategoryChips: View {
    @EnvironmentObject private var session: Session

    var body: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 8) {
                ForEach(session.visibleCategories) { category in
                    NavigationLink {
                        CategoryScreen(category: category)
                    } label: {
                        Text(category.name)
                            .font(.subheadline.weight(.medium))
                            .padding(.horizontal, 14)
                            .padding(.vertical, 8)
                            .background(Theme.surface2)
                            .foregroundColor(.white)
                            .cornerRadius(10)
                    }
                }
            }
            .padding(.horizontal, 16)
        }
    }
}
