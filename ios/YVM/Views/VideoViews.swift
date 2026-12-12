import SwiftUI

struct ThumbnailView: View {
    @EnvironmentObject private var session: Session
    let video: VideoCard

    var body: some View {
        let fraction = Format.watchedFraction(video)
        RemoteImage(url: session.api?.absolute(video.thumbUrl))
            .aspectRatio(16 / 9, contentMode: .fit)
            .overlay(alignment: .bottomTrailing) {
                if video.durationSec != nil {
                    Text(Format.duration(video.durationSec))
                        .font(.caption2.weight(.semibold))
                        .padding(.horizontal, 5)
                        .padding(.vertical, 2)
                        .background(Color.black.opacity(0.8))
                        .cornerRadius(4)
                        .padding(6)
                }
            }
            .overlay(alignment: .bottom) {
                if fraction > 0 {
                    GeometryReader { geo in
                        ZStack(alignment: .leading) {
                            Rectangle().fill(Color.white.opacity(0.3))
                            Rectangle().fill(Theme.accent).frame(width: geo.size.width * fraction)
                        }
                    }
                    .frame(height: 3)
                }
            }
            .cornerRadius(12)
    }
}

struct VideoCardView: View {
    let video: VideoCard

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            ThumbnailView(video: video)
            Text(video.title)
                .font(.subheadline.weight(.semibold))
                .foregroundColor(.white)
                .lineLimit(2)
                .multilineTextAlignment(.leading)
            if let channel = video.channelName {
                Text(channel).font(.caption).foregroundColor(Theme.muted).lineLimit(1)
            }
        }
    }
}

struct CompactVideoRow: View {
    let video: VideoCard

    var body: some View {
        HStack(alignment: .top, spacing: 12) {
            ThumbnailView(video: video).frame(width: 150)
            VStack(alignment: .leading, spacing: 4) {
                Text(video.title).font(.subheadline.weight(.medium)).foregroundColor(.white).lineLimit(2)
                if let channel = video.channelName {
                    Text(channel).font(.caption).foregroundColor(Theme.muted).lineLimit(1)
                }
            }
            Spacer(minLength: 0)
        }
    }
}

/// Horizontal row on the home screen.
struct VideoRowView: View {
    let title: String
    let videos: [VideoCard]
    let categoryId: Int?
    let category: Category?
    /// A parent's playlist: videos open in playlist order and "See all" opens the playlist.
    var playlist: PlaylistDetail? = nil

    var body: some View {
        if !videos.isEmpty {
            VStack(alignment: .leading, spacing: 12) {
                HStack {
                    Text(title).font(.title3.bold())
                    Spacer()
                    if let playlist {
                        NavigationLink {
                            PlaylistScreen(playlistId: playlist.id, title: playlist.name)
                        } label: {
                            Text(L("common.seeAll")).font(.subheadline.weight(.medium)).foregroundColor(Theme.muted)
                        }
                    } else if let category, category.videoCount > videos.count {
                        NavigationLink {
                            CategoryScreen(category: category)
                        } label: {
                            Text(L("common.seeAll")).font(.subheadline.weight(.medium)).foregroundColor(Theme.muted)
                        }
                    }
                }
                .padding(.horizontal, 16)
                ScrollView(.horizontal, showsIndicators: false) {
                    LazyHStack(alignment: .top, spacing: 14) {
                        ForEach(videos) { video in
                            NavigationLink {
                                WatchScreen(videoId: video.id, categoryId: categoryId, playlistId: playlist?.id)
                            } label: {
                                VideoCardView(video: video).frame(width: 260)
                            }
                            .buttonStyle(.plain)
                            .accessibilityIdentifier("video.\(video.title)")
                        }
                    }
                    .padding(.horizontal, 16)
                }
            }
        }
    }
}

/// Paged grid for a category, search results or history.
struct VideoGrid: View {
    let videos: [VideoCard]
    let categoryId: Int?
    var playlistId: Int? = nil
    let onReachEnd: () -> Void

    private let columns = [GridItem(.adaptive(minimum: 300), spacing: 16, alignment: .top)]

    var body: some View {
        LazyVGrid(columns: columns, spacing: 24) {
            ForEach(videos) { video in
                NavigationLink {
                    WatchScreen(videoId: video.id, categoryId: categoryId, playlistId: playlistId)
                } label: {
                    VideoCardView(video: video)
                }
                .buttonStyle(.plain)
                .accessibilityIdentifier("video.\(video.title)")
                .onAppear { if video.id == videos.last?.id { onReachEnd() } }
            }
        }
        .padding(.horizontal, 16)
    }
}

struct EmptyStateView: View {
    let title: String
    var message: String? = nil

    var body: some View {
        VStack(spacing: 8) {
            Text(title).font(.headline)
            if let message {
                Text(message).font(.subheadline).foregroundColor(Theme.muted).multilineTextAlignment(.center)
            }
        }
        .padding(32)
        .frame(maxWidth: .infinity)
    }
}
