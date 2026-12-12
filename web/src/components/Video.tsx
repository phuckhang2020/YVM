import { useEffect, useRef } from "react";
import { Link } from "react-router";
import type { VideoCard as Card } from "../api/client";
import { formatDuration, watchedFraction } from "../lib/format";
import { useI18n } from "../i18n";

export function watchHref(video: { id: number }, categoryId?: number, playlistId?: number) {
  if (playlistId) return `/watch/${video.id}?p=${playlistId}`;
  return categoryId ? `/watch/${video.id}?c=${categoryId}` : `/watch/${video.id}`;
}

export function Thumbnail({ video, className = "" }: { video: Card; className?: string }) {
  const watched = watchedFraction(video.position_sec, video.duration_sec, video.completed);
  return (
    <div className={`relative aspect-video overflow-hidden rounded-xl bg-surface-2 ${className}`}>
      <img src={video.thumb_url} alt="" loading="lazy" className="h-full w-full object-cover" />
      {video.duration_sec ? (
        <span className="absolute bottom-1.5 right-1.5 rounded bg-black/80 px-1.5 py-0.5 text-xs font-medium">
          {formatDuration(video.duration_sec)}
        </span>
      ) : null}
      {watched > 0 && (
        <div className="absolute inset-x-0 bottom-0 h-1 bg-white/30">
          <div className="h-full bg-accent" style={{ width: `${watched * 100}%` }} />
        </div>
      )}
    </div>
  );
}

export function VideoCard({
  video,
  categoryId,
  playlistId,
  compact = false,
}: {
  video: Card;
  categoryId?: number;
  playlistId?: number;
  compact?: boolean;
}) {
  if (compact) {
    return (
      <Link to={watchHref(video, categoryId, playlistId)} className="group flex gap-3 rounded-xl p-1 hover:bg-surface">
        <Thumbnail video={video} className="w-40 shrink-0" />
        <div className="min-w-0 py-0.5">
          <h3 className="line-clamp-2 text-sm font-medium leading-snug">{video.title}</h3>
          {video.channel_name && <p className="mt-1 truncate text-xs text-muted">{video.channel_name}</p>}
        </div>
      </Link>
    );
  }
  return (
    <Link to={watchHref(video, categoryId, playlistId)} className="group block">
      <Thumbnail video={video} className="transition group-hover:rounded-md" />
      <h3 className="mt-2.5 line-clamp-2 font-medium leading-snug">{video.title}</h3>
      {video.channel_name && <p className="mt-1 truncate text-sm text-muted">{video.channel_name}</p>}
    </Link>
  );
}

/** One horizontal row, YouTube-style. */
export function VideoRow({
  title,
  videos,
  categoryId,
  playlistId,
  moreHref,
}: {
  title: string;
  videos: Card[];
  categoryId?: number;
  playlistId?: number;
  moreHref?: string;
}) {
  const { t } = useI18n();
  if (videos.length === 0) return null;
  return (
    <section className="mb-9">
      <div className="mb-3 flex items-baseline justify-between px-4 sm:px-6">
        <h2 className="text-xl font-bold">{title}</h2>
        {moreHref && (
          <Link to={moreHref} className="text-sm font-medium text-muted hover:text-fg">
            {t("common.seeAll")}
          </Link>
        )}
      </div>
      <div className="no-scrollbar flex snap-x gap-4 overflow-x-auto scroll-px-4 px-4 pb-1 sm:scroll-px-6 sm:px-6">
        {videos.map((v) => (
          <div key={v.id} className="w-[72vw] max-w-[320px] shrink-0 snap-start sm:w-[300px]">
            <VideoCard video={v} categoryId={categoryId} playlistId={playlistId} />
          </div>
        ))}
      </div>
    </section>
  );
}

/** Responsive grid with "load more" when the sentinel scrolls into view. */
export function VideoGrid({
  videos,
  categoryId,
  playlistId,
  hasMore,
  loadingMore,
  onLoadMore,
}: {
  videos: Card[];
  categoryId?: number;
  playlistId?: number;
  hasMore: boolean;
  loadingMore: boolean;
  onLoadMore: () => void;
}) {
  const sentinel = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = sentinel.current;
    if (!el || !hasMore) return;
    const io = new IntersectionObserver((entries) => entries[0].isIntersecting && !loadingMore && onLoadMore(), {
      rootMargin: "600px",
    });
    io.observe(el);
    return () => io.disconnect();
  }, [hasMore, loadingMore, onLoadMore]);

  return (
    <>
      <div className="grid grid-cols-1 gap-x-4 gap-y-8 px-4 sm:grid-cols-2 sm:px-6 lg:grid-cols-3 2xl:grid-cols-4">
        {videos.map((v) => (
          <VideoCard key={v.id} video={v} categoryId={categoryId} playlistId={playlistId} />
        ))}
      </div>
      <div ref={sentinel} className="h-10" />
      {loadingMore && (
        <div className="flex justify-center pb-10">
          <span className="h-6 w-6 animate-spin rounded-full border-2 border-line border-t-fg" />
        </div>
      )}
    </>
  );
}
