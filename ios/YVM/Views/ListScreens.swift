import SwiftUI

/// Loads /me/videos page by page.
@MainActor
final class VideoPager: ObservableObject {
    @Published private(set) var items: [VideoCard] = []
    @Published private(set) var total = 0
    @Published private(set) var loading = false
    private var page = 0
    private var generation = 0
    private let pageSize = 24

    var hasMore: Bool { items.count < total }

    func reset(api: APIClient?, categoryId: Int?, query: String?) async throws {
        generation += 1
        page = 0
        items = []
        total = 0
        try await loadMore(api: api, categoryId: categoryId, query: query, force: true)
    }

    func loadMore(api: APIClient?, categoryId: Int?, query: String?, force: Bool = false) async throws {
        guard let api, force || (!loading && hasMore) else { return }
        let gen = generation
        loading = true
        defer { loading = false }
        let next = page + 1
        let result: VideoPage = try await api.get("/me/videos", query: [
            "category_id": categoryId.map { String($0) },
            "q": (query?.isEmpty ?? true) ? nil : query,
            "page": String(next),
            "page_size": String(pageSize),
        ])
        guard gen == generation else { return }
        let known = Set(items.map(\.id))
        items += result.items.filter { !known.contains($0.id) }
        total = result.total
        page = next
    }
}

struct CategoryScreen: View {
    @EnvironmentObject private var session: Session
    let category: Category
    @StateObject private var pager = VideoPager()

    var body: some View {
        ScrollView {
            VideoGrid(videos: pager.items, categoryId: category.id) {
                Task { await run { try await pager.loadMore(api: session.api, categoryId: category.id, query: nil) } }
            }
            .padding(.vertical, 12)
            if pager.loading { ProgressView().padding() }
            if !pager.loading && pager.items.isEmpty { EmptyStateView(title: L("list.categoryEmpty")) }
        }
        .background(Theme.background.ignoresSafeArea())
        .navigationTitle(category.name)
        .task(id: session.serverGeneration) { await run { try await pager.reset(api: session.api, categoryId: category.id, query: nil) } }
        .refreshable { await run { try await pager.reset(api: session.api, categoryId: category.id, query: nil) } }
    }

    private func run(_ work: () async throws -> Void) async {
        do { try await work() } catch { session.handle(error) }
    }
}

struct SearchScreen: View {
    @EnvironmentObject private var session: Session
    @StateObject private var pager = VideoPager()
    @State private var text = ""
    @State private var submitted = ""
    @State private var showAdmin = false

    var body: some View {
        ScrollView {
            if submitted.isEmpty {
                EmptyStateView(title: L("search.prompt"), message: L("search.hint"))
            } else {
                Text(L("search.results", ["n": pager.total, "q": submitted]))
                    .font(.subheadline)
                    .foregroundColor(Theme.muted)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.horizontal, 16)
                    .padding(.top, 8)
                VideoGrid(videos: pager.items, categoryId: nil) {
                    Task { await run { try await pager.loadMore(api: session.api, categoryId: nil, query: submitted) } }
                }
                .padding(.vertical, 12)
                if pager.loading { ProgressView().padding() }
                if !pager.loading && pager.items.isEmpty { EmptyStateView(title: L("search.empty")) }
            }
        }
        .background(Theme.background.ignoresSafeArea())
        .navigationTitle(L("tab.search"))
        .navigationBarTitleDisplayMode(.inline)
        .searchable(text: $text, placement: .navigationBarDrawer(displayMode: .always), prompt: L("search.prompt"))
        .onSubmit(of: .search) {
            submitted = text.trimmingCharacters(in: .whitespaces)
            Task { await run { try await pager.reset(api: session.api, categoryId: nil, query: submitted) } }
        }
        .toolbar { ProfileToolbar(showAdmin: $showAdmin) }
        .fullScreenCover(isPresented: $showAdmin) { AdminSheet() }
    }

    private func run(_ work: () async throws -> Void) async {
        do { try await work() } catch { session.handle(error) }
    }
}

struct HistoryScreen: View {
    @EnvironmentObject private var session: Session
    @State private var items: [VideoCard] = []
    @State private var loading = true
    @State private var showAdmin = false

    var body: some View {
        ScrollView {
            if loading && items.isEmpty { ProgressView().padding(.top, 60) }
            if !loading && items.isEmpty { EmptyStateView(title: L("history.empty")) }
            VideoGrid(videos: items, categoryId: nil) {}
                .padding(.vertical, 12)
        }
        .background(Theme.background.ignoresSafeArea())
        .navigationTitle(L("tab.history"))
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
            let page: VideoPage = try await api.get("/me/history", query: ["page_size": "100"])
            items = page.items
        } catch {
            session.handle(error)
        }
        loading = false
    }
}
