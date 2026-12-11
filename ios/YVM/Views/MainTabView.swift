import SwiftUI

struct MainTabView: View {
    var body: some View {
        TabView {
            NavigationView { HomeScreen() }
                .navigationViewStyle(.stack)
                .tabItem { Label("Trang chủ", systemImage: "house.fill") }
            NavigationView { SearchScreen() }
                .navigationViewStyle(.stack)
                .tabItem { Label("Tìm kiếm", systemImage: "magnifyingglass") }
            NavigationView { HistoryScreen() }
                .navigationViewStyle(.stack)
                .tabItem { Label("Đã xem", systemImage: "clock.arrow.circlepath") }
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
            .accessibilityLabel("Quản trị")
            if let me = session.me {
                Menu {
                    Text(me.name)
                    Button("Đổi hồ sơ", action: session.signOut)
                    Button("Đổi máy chủ", action: session.changeServer)
                } label: {
                    AvatarView(id: me.id, name: me.name, avatar: me.avatar, size: 30)
                }
                .accessibilityLabel("Hồ sơ \(me.name)")
            }
        }
    }
}

struct HomeScreen: View {
    @EnvironmentObject private var session: Session
    @State private var continueWatching: [VideoCard] = []
    @State private var rows: [(Category, [VideoCard])] = []
    @State private var loading = true
    @State private var showAdmin = false

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 28) {
                CategoryChips()
                if loading && rows.isEmpty {
                    ProgressView().frame(maxWidth: .infinity).padding(.top, 60)
                }
                VideoRowView(title: "Xem tiếp", videos: continueWatching, categoryId: nil, category: nil)
                ForEach(rows, id: \.0.id) { category, videos in
                    VideoRowView(title: category.name, videos: videos, categoryId: category.id, category: category)
                }
                if !loading && session.visibleCategories.isEmpty {
                    EmptyStateView(
                        title: "Chưa có video nào",
                        message: "Bố mẹ có thể thêm video và gán danh mục cho hồ sơ này trong trang Quản trị.")
                }
            }
            .padding(.vertical, 12)
        }
        .background(Theme.background.ignoresSafeArea())
        .navigationBarTitleDisplayMode(.inline)
        .toolbar { ProfileToolbar(showAdmin: $showAdmin) }
        .sheet(isPresented: $showAdmin) { AdminSheet() }
        .task { await load() }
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
            continueWatching = cont.items
            rows = loaded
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
