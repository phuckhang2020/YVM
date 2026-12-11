import { api, unwrap, type Category, type VideoCard } from "../api/client";
import { AppShell, CategoryChips } from "../components/AppShell";
import { Empty, ErrorBox, Spinner } from "../components/ui";
import { VideoRow } from "../components/Video";
import { useAsync } from "../lib/useAsync";
import { useSession } from "../session";

const ROW_SIZE = 12;

interface HomeData {
  continueWatching: VideoCard[];
  rows: { category: Category; videos: VideoCard[] }[];
}

export default function Home() {
  const { me, categories } = useSession();
  const visible = categories.filter((c) => c.video_count > 0);

  const home = useAsync<HomeData>(async () => {
    const [cont, ...rows] = await Promise.all([
      api.GET("/api/v1/me/continue", { params: { query: { page_size: ROW_SIZE } } }).then(unwrap),
      ...visible.map((c) =>
        api
          .GET("/api/v1/me/videos", { params: { query: { category_id: c.id, page_size: ROW_SIZE } } })
          .then(unwrap)
          .then((page) => ({ category: c, videos: page.items })),
      ),
    ]);
    return { continueWatching: cont.items, rows };
  }, [me?.id, visible.map((c) => c.id).join(",")]);

  return (
    <AppShell>
      <CategoryChips />
      {home.loading && !home.data && <Spinner />}
      {home.error ? <ErrorBox error={home.error} onRetry={home.reload} /> : null}
      {home.data && (
        <>
          <VideoRow title="Xem tiếp" videos={home.data.continueWatching} />
          {home.data.rows.map(({ category, videos }) => (
            <VideoRow
              key={category.id}
              title={category.name}
              videos={videos}
              categoryId={category.id}
              moreHref={category.video_count > videos.length ? `/c/${category.id}` : undefined}
            />
          ))}
          {visible.length === 0 && (
            <Empty title="Chưa có video nào">
              Bố mẹ có thể thêm video và gán danh mục cho hồ sơ này trong trang Quản trị.
            </Empty>
          )}
        </>
      )}
    </AppShell>
  );
}
