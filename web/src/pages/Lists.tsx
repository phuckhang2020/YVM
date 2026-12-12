/** Category page, search results and watch history: all are grids of video cards. */
import { useParams, useSearchParams } from "react-router";
import { api, unwrap, type PlaylistDetail } from "../api/client";
import { AppShell, CategoryChips } from "../components/AppShell";
import { Empty, ErrorBox, Spinner } from "../components/ui";
import { VideoGrid } from "../components/Video";
import { useAsync } from "../lib/useAsync";
import { usePagedVideos } from "../lib/usePagedVideos";
import { useSession } from "../session";
import { useI18n } from "../i18n";

export function CategoryPage() {
  const { t } = useI18n();
  const id = Number(useParams().id);
  const { categories } = useSession();
  const category = categories.find((c) => c.id === id);
  const list = usePagedVideos({ category_id: id });

  return (
    <AppShell>
      <CategoryChips activeId={id} />
      <h1 className="mb-5 px-4 text-2xl font-bold sm:px-6">{category?.name ?? t("common.category")}</h1>
      {list.loading && <Spinner />}
      {list.error ? <ErrorBox error={list.error} onRetry={list.reload} /> : null}
      {!list.loading && !list.error && list.items.length === 0 && <Empty title={t("list.categoryEmpty")} />}
      <VideoGrid
        videos={list.items}
        categoryId={id}
        hasMore={list.hasMore}
        loadingMore={list.loadingMore}
        onLoadMore={list.loadMore}
      />
    </AppShell>
  );
}

export function SearchPage() {
  const { t } = useI18n();
  const [params] = useSearchParams();
  const q = params.get("q") ?? "";
  const list = usePagedVideos({ q });

  return (
    <AppShell>
      <h1 className="mb-5 px-4 text-xl font-semibold sm:px-6">
        {t("list.searchResults", { q })}
        {!list.loading && <span className="font-normal text-muted"> · {t("common.videos", { n: list.total })}</span>}
      </h1>
      {list.loading && <Spinner />}
      {list.error ? <ErrorBox error={list.error} onRetry={list.reload} /> : null}
      {!list.loading && !list.error && list.items.length === 0 && (
        <Empty title={t("list.searchEmpty")}>{t("list.searchHint")}</Empty>
      )}
      <VideoGrid videos={list.items} hasMore={list.hasMore} loadingMore={list.loadingMore} onLoadMore={list.loadMore} />
    </AppShell>
  );
}

export function HistoryPage() {
  const { t } = useI18n();
  const history = useAsync(async () => unwrap(await api.GET("/api/v1/me/history", { params: { query: { page_size: 100 } } })), []);
  return (
    <AppShell>
      <CategoryChips />
      <h1 className="mb-5 px-4 text-2xl font-bold sm:px-6">{t("common.history")}</h1>
      {history.loading && <Spinner />}
      {history.error ? <ErrorBox error={history.error} onRetry={history.reload} /> : null}
      {history.data && history.data.items.length === 0 && <Empty title={t("list.historyEmpty")} />}
      {history.data && (
        <VideoGrid videos={history.data.items} hasMore={false} loadingMore={false} onLoadMore={() => undefined} />
      )}
    </AppShell>
  );
}

export function PlaylistPage() {
  const { t } = useI18n();
  const id = Number(useParams().id);
  const playlist = useAsync<PlaylistDetail>(
    async () => unwrap(await api.GET("/api/v1/me/playlists/{playlist_id}", { params: { path: { playlist_id: id } } })),
    [id],
  );
  const data = playlist.data;
  return (
    <AppShell>
      <CategoryChips />
      {playlist.loading && !data && <Spinner />}
      {playlist.error ? <ErrorBox error={playlist.error} onRetry={playlist.reload} /> : null}
      {data && (
        <>
          <div className="mb-5 px-4 sm:px-6">
            <h1 className="text-2xl font-bold">{data.name}</h1>
            <p className="mt-1 text-sm text-muted">{t("common.videos", { n: data.video_count })}</p>
            {data.description && <p className="mt-2 max-w-3xl whitespace-pre-line text-sm text-muted">{data.description}</p>}
          </div>
          {data.items.length === 0 && <Empty title={t("list.playlistEmpty")} />}
          <VideoGrid videos={data.items} playlistId={data.id} hasMore={false} loadingMore={false} onLoadMore={() => undefined} />
        </>
      )}
    </AppShell>
  );
}
