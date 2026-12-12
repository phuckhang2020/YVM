import { api, unwrap, type Category, type PlaylistDetail, type VideoCard } from "../api/client";
import { AppShell, CategoryChips } from "../components/AppShell";
import { Empty, ErrorBox, Spinner } from "../components/ui";
import { VideoRow } from "../components/Video";
import { TimeLeftPill, useScreenTime } from "../components/ScreenTime";
import { useAsync } from "../lib/useAsync";
import { useSession } from "../session";
import { useI18n } from "../i18n";

const ROW_SIZE = 12;

interface HomeData {
  continueWatching: VideoCard[];
  playlists: PlaylistDetail[];
  rows: { category: Category; videos: VideoCard[] }[];
}

export default function Home() {
  const { t, lang } = useI18n();
  const { me, categories } = useSession();
  const visible = categories.filter((c) => c.video_count > 0);
  const screenTime = useScreenTime();

  const home = useAsync<HomeData>(async () => {
    const playlistsReq = api
      .GET("/api/v1/me/playlists")
      .then(unwrap)
      .then((list) =>
        Promise.all(
          list
            .filter((p) => p.video_count > 0)
            .map((p) =>
              api.GET("/api/v1/me/playlists/{playlist_id}", { params: { path: { playlist_id: p.id } } }).then(unwrap),
            ),
        ),
      );
    const [cont, playlists, ...rows] = await Promise.all([
      api.GET("/api/v1/me/continue", { params: { query: { page_size: ROW_SIZE } } }).then(unwrap),
      playlistsReq,
      ...visible.map((c) =>
        api
          .GET("/api/v1/me/videos", { params: { query: { category_id: c.id, page_size: ROW_SIZE } } })
          .then(unwrap)
          .then((page) => ({ category: c, videos: page.items })),
      ),
    ]);
    return { continueWatching: cont.items, playlists, rows };
  }, [me?.id, visible.map((c) => c.id).join(","), lang]);

  return (
    <AppShell>
      <CategoryChips />
      {screenTime.data?.remaining_sec != null && (
        <div className="-mt-2 mb-4 px-4 sm:px-6">
          <TimeLeftPill st={screenTime.data} />
        </div>
      )}
      {home.loading && !home.data && <Spinner />}
      {home.error ? <ErrorBox error={home.error} onRetry={home.reload} /> : null}
      {home.data && (
        <>
          <VideoRow title={t("home.continue")} videos={home.data.continueWatching} />
          {home.data.playlists.map((p) => (
            <VideoRow
              key={`p${p.id}`}
              title={p.name}
              videos={p.items.slice(0, ROW_SIZE)}
              playlistId={p.id}
              moreHref={`/playlist/${p.id}`}
            />
          ))}
          {home.data.rows.map(({ category, videos }) => (
            <VideoRow
              key={category.id}
              title={category.name}
              videos={videos}
              categoryId={category.id}
              moreHref={category.video_count > videos.length ? `/c/${category.id}` : undefined}
            />
          ))}
          {visible.length === 0 && home.data.playlists.length === 0 && (
            <Empty title={t("home.empty")}>
              {t("home.emptyHint")}
            </Empty>
          )}
        </>
      )}
    </AppShell>
  );
}
