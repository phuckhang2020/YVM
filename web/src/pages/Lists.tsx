/** Category page, search results and watch history: all are grids of video cards. */
import { useParams, useSearchParams } from "react-router";
import { api, unwrap } from "../api/client";
import { AppShell, CategoryChips } from "../components/AppShell";
import { Empty, ErrorBox, Spinner } from "../components/ui";
import { VideoGrid } from "../components/Video";
import { useAsync } from "../lib/useAsync";
import { usePagedVideos } from "../lib/usePagedVideos";
import { useSession } from "../session";

export function CategoryPage() {
  const id = Number(useParams().id);
  const { categories } = useSession();
  const category = categories.find((c) => c.id === id);
  const list = usePagedVideos({ category_id: id });

  return (
    <AppShell>
      <CategoryChips activeId={id} />
      <h1 className="mb-5 px-4 text-2xl font-bold sm:px-6">{category?.name ?? "Danh mục"}</h1>
      {list.loading && <Spinner />}
      {list.error ? <ErrorBox error={list.error} onRetry={list.reload} /> : null}
      {!list.loading && !list.error && list.items.length === 0 && <Empty title="Danh mục này chưa có video" />}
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
  const [params] = useSearchParams();
  const q = params.get("q") ?? "";
  const list = usePagedVideos({ q });

  return (
    <AppShell>
      <h1 className="mb-5 px-4 text-xl font-semibold sm:px-6">
        Kết quả cho “{q}”{!list.loading && <span className="font-normal text-muted"> · {list.total} video</span>}
      </h1>
      {list.loading && <Spinner />}
      {list.error ? <ErrorBox error={list.error} onRetry={list.reload} /> : null}
      {!list.loading && !list.error && list.items.length === 0 && (
        <Empty title="Không tìm thấy video nào">Thử từ khóa khác, có dấu hay không dấu đều được.</Empty>
      )}
      <VideoGrid videos={list.items} hasMore={list.hasMore} loadingMore={list.loadingMore} onLoadMore={list.loadMore} />
    </AppShell>
  );
}

export function HistoryPage() {
  const history = useAsync(async () => unwrap(await api.GET("/api/v1/me/history", { params: { query: { page_size: 100 } } })), []);
  return (
    <AppShell>
      <CategoryChips />
      <h1 className="mb-5 px-4 text-2xl font-bold sm:px-6">Đã xem</h1>
      {history.loading && <Spinner />}
      {history.error ? <ErrorBox error={history.error} onRetry={history.reload} /> : null}
      {history.data && history.data.items.length === 0 && <Empty title="Chưa xem video nào" />}
      {history.data && (
        <VideoGrid videos={history.data.items} hasMore={false} loadingMore={false} onLoadMore={() => undefined} />
      )}
    </AppShell>
  );
}
