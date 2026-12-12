import { api, unwrap, type Category, type PlaylistDetail, type VideoCard } from "../api/client";
import { AppShell, CategoryChips } from "../components/AppShell";
import { Empty, ErrorBox, Spinner } from "../components/ui";
import { VideoRow } from "../components/Video";
import { TimeLeftPill, useScreenTime } from "../components/ScreenTime";
import { useAsync } from "../lib/useAsync";
import { useSession } from "../session";
import { useI18n } from "../i18n";
import { useNavigate } from "react-router";
import { MixTile, mixHref } from "../components/Mix";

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
  const navigate = useNavigate();

  const startMix = async (categoryId?: number) => {
    try {
      const res = unwrap(await api.GET("/api/v1/me/mix", { params: { query: { category_id: categoryId, limit: 1 } } }));
      const first = res.items[0];
      if (first) navigate(mixHref(first.id, { seed: res.seed, start: first.id, category: categoryId }));
    } catch {
      home.reload();
    }
  };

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
          <MixRow
            data={home.data}
            onStart={startMix}
          />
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

/** "Mixes": one tile for everything, one per category with at least two videos. */
function MixRow({ data, onStart }: { data: HomeData; onStart: (categoryId?: number) => void }) {
  const { t } = useI18n();
  const cats = data.rows.filter((r) => r.category.video_count >= 2 && r.videos.length > 0);
  const anyVideo = data.continueWatching[0] ?? data.rows.find((r) => r.videos.length > 0)?.videos[0] ?? data.playlists[0]?.items[0];
  const total = data.rows.reduce((n, r) => n + r.category.video_count, 0) + data.playlists.reduce((n, p) => n + p.items.length, 0);
  if (!anyVideo || total < 2) return null;
  const tiles = [
    { key: "all", title: t("mix.mine"), hint: t("mix.mineHint"), thumb: anyVideo, categoryId: undefined as number | undefined },
    ...cats.map((r) => ({
      key: `c${r.category.id}`,
      title: t("mix.of", { name: r.category.name }),
      hint: t("mix.categoryHint", { name: r.category.name }),
      thumb: r.videos[Math.min(1, r.videos.length - 1)],
      categoryId: r.category.id,
    })),
  ];
  return (
    <section className="mb-9">
      <div className="mb-3 px-4 sm:px-6">
        <h2 className="text-xl font-bold">{t("mix.row")}</h2>
      </div>
      <div className="no-scrollbar flex snap-x gap-4 overflow-x-auto scroll-px-4 px-4 pb-1 sm:scroll-px-6 sm:px-6">
        {tiles.map((tile) => (
          <div key={tile.key} className="w-[72vw] max-w-[320px] shrink-0 snap-start sm:w-[300px]">
            <MixTile title={tile.title} hint={tile.hint} thumb={tile.thumb} onStart={() => onStart(tile.categoryId)} />
          </div>
        ))}
      </div>
    </section>
  );
}
