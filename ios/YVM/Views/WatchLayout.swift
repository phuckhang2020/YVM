import SwiftUI

/// Layout of the watch screens (online and saved videos), like the YouTube app.
///
/// - Portrait (taller than wide): the player is pinned at the top and keeps playing while the
///   details and the list scroll underneath it.
/// - Turned sideways (wider than tall): two panes like the web page on a computer. Video and
///   details on the left, the list on the right, each pane scrolling on its own.
///
/// The player always sits at the same place in the view tree, so turning the phone never
/// rebuilds the AVPlayerViewController (that would break full screen and Picture in Picture).
struct WatchLayout<Player: View, Info: View, List: View>: View {
    /// When it changes (another video starts), both panes scroll back to the top.
    let scrollKey: Int
    @ViewBuilder let player: () -> Player
    @ViewBuilder let info: () -> Info
    @ViewBuilder let list: () -> List

    var body: some View {
        GeometryReader { geo in
            let twoPane = geo.size.width > geo.size.height
            let sideWidth = twoPane ? min(max(240, geo.size.width * 0.38), 380) : 0
            let mainWidth = geo.size.width - sideWidth
            let inset: CGFloat = twoPane ? 12 : 0
            let playerWidth = max(mainWidth - inset * 2, 0)
            // 16:9. Portrait: at most 60% of the height so the list can still scroll.
            // Sideways: leave room for at least the title under the video.
            let playerHeight = min(playerWidth * 9 / 16, geo.size.height * (twoPane ? 0.78 : 0.6))

            HStack(alignment: .top, spacing: 0) {
                VStack(spacing: 0) {
                    player()
                        .frame(width: playerWidth, height: playerHeight)
                        .clipShape(RoundedRectangle(cornerRadius: twoPane ? 12 : 0))
                        .padding(.horizontal, inset)
                        .padding(.top, twoPane ? 8 : 0)

                    ScrollViewReader { proxy in
                        ScrollView {
                            LazyVStack(alignment: .leading, spacing: 0) {
                                Color.clear.frame(height: 0).id("top")
                                info()
                                if !twoPane { list() }
                            }
                        }
                        .onChange(of: scrollKey) { _ in
                            withAnimation { proxy.scrollTo("top", anchor: .top) }
                        }
                    }
                }
                .frame(width: mainWidth)

                if twoPane {
                    ScrollViewReader { proxy in
                        ScrollView {
                            LazyVStack(alignment: .leading, spacing: 0) {
                                Color.clear.frame(height: 0).id("top")
                                list()
                            }
                        }
                        .onChange(of: scrollKey) { _ in
                            withAnimation { proxy.scrollTo("top", anchor: .top) }
                        }
                    }
                    .frame(width: sideWidth)
                }
            }
        }
    }
}
