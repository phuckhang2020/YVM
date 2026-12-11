import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";
import { api, errorMessage, unwrap, type VideoCard as Card } from "../api/client";
import { AppShell } from "../components/AppShell";
import { PlayIcon, ReplayIcon } from "../components/Icons";
import { ErrorBox, Spinner, Toggle } from "../components/ui";
import { Thumbnail, VideoCard } from "../components/Video";
import { timeAgo } from "../lib/format";
import { useAsync } from "../lib/useAsync";
import { usePagedVideos } from "../lib/usePagedVideos";
import { useSession } from "../session";
import { useI18n } from "../i18n";

const SAVE_EVERY_MS = 10_000;
const COUNTDOWN_SEC = 5;

type EndState = { kind: "playing" } | { kind: "countdown"; next: Card } | { kind: "ended"; next: Card | null };

export default function Watch() {
  const id = Number(useParams().id);
  const [params] = useSearchParams();
  const fromCategory = params.get("c") ? Number(params.get("c")) : undefined;
  const { t } = useI18n();
  const navigate = useNavigate();
  const { me, setMe } = useSession();

  const [reloadKey, setReloadKey] = useState(0);
  const detail = useAsync(
    async () => unwrap(await api.GET("/api/v1/me/videos/{video_id}", { params: { path: { video_id: id } } })),
    [id, reloadKey],
  );
  const video = detail.data;
  const listCategory = fromCategory ?? video?.categories[0]?.id;
  const related = usePagedVideos({ category_id: listCategory });

  const player = useRef<HTMLVideoElement>(null);
  const lastSaved = useRef(-1);
  const retriedMedia = useRef(false);
  const [end, setEnd] = useState<EndState>({ kind: "playing" });
  const [autoplayBusy, setAutoplayBusy] = useState(false);
  const [showDescription, setShowDescription] = useState(false);

  // ------------------------------------------------------------ progress
  const save = useCallback(
    (completed = false) => {
      const el = player.current;
      if (!el || !video || video.id !== id || !Number.isFinite(el.currentTime)) return;
      const pos = Math.floor(el.currentTime);
      if (!completed && (pos === lastSaved.current || pos < 1)) return;
      lastSaved.current = pos;
      void api.PUT("/api/v1/me/progress/{video_id}", {
        params: { path: { video_id: id } },
        body: { position_sec: pos, completed },
      });
    },
    [id, video],
  );
  const saveRef = useRef(save);
  saveRef.current = save;

  useEffect(() => {
    const timer = window.setInterval(() => {
      if (player.current && !player.current.paused) saveRef.current();
    }, SAVE_EVERY_MS);
    const onHide = () => document.visibilityState === "hidden" && saveRef.current();
    document.addEventListener("visibilitychange", onHide);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", onHide);
      saveRef.current(); // leaving this video (navigation or unmount)
    };
  }, [id]);

  useEffect(() => {
    setEnd({ kind: "playing" });
    lastSaved.current = -1;
    retriedMedia.current = false;
    setShowDescription(false);
    window.scrollTo({ top: 0 });
  }, [id]);

  // ------------------------------------------------------------ player events
  const onLoadedMetadata = () => {
    const el = player.current;
    if (!el || !video) return;
    const pos = video.position_sec ?? 0;
    if (!video.completed && pos > 5 && pos < el.duration - 5) el.currentTime = pos;
    el.play().catch(() => undefined); // iOS may require a tap; the controls stay visible
  };

  const onEnded = async () => {
    save(true);
    let next: Card | null = null;
    try {
      const res = unwrap(
        await api.GET("/api/v1/me/videos/{video_id}/next", {
          params: { path: { video_id: id }, query: { category_id: listCategory } },
        }),
      );
      next = res.next ?? null;
    } catch {
      next = null;
    }
    setEnd(me?.autoplay_next && next ? { kind: "countdown", next } : { kind: "ended", next });
  };

  const onMediaError = () => {
    // The media link may have expired (12 h). Fetch fresh links once.
    if (retriedMedia.current) return;
    retriedMedia.current = true;
    setReloadKey((k) => k + 1);
  };

  const goTo = useCallback(
    (next: Card) => navigate(listCategory ? `/watch/${next.id}?c=${listCategory}` : `/watch/${next.id}`),
    [listCategory, navigate],
  );

  const replay = () => {
    setEnd({ kind: "playing" });
    const el = player.current;
    if (el) {
      el.currentTime = 0;
      void el.play();
    }
  };

  const toggleAutoplay = async (value: boolean) => {
    if (!me) return;
    setAutoplayBusy(true);
    try {
      setMe(unwrap(await api.PATCH("/api/v1/me/preferences", { body: { autoplay_next: value } })));
    } catch (err) {
      alert(errorMessage(err));
    } finally {
      setAutoplayBusy(false);
    }
  };

  if (detail.error) {
    return (
      <AppShell sidebar={false}>
        <ErrorBox error={detail.error} onRetry={detail.reload} />
      </AppShell>
    );
  }

  const others = related.items.filter((v) => v.id !== id);
  const listName = video?.categories.find((c) => c.id === listCategory)?.name;

  return (
    <AppShell sidebar={false}>
      <div className="mx-auto flex max-w-[1700px] flex-col gap-6 lg:flex-row lg:px-6">
        <div className="min-w-0 flex-1">
          {/* The <video> element stays mounted across videos so iOS lets the next one play. */}
          <div className="relative -mt-3 aspect-video w-full overflow-hidden bg-black lg:mt-0 lg:rounded-xl">
            <video
              ref={player}
              src={video?.stream_url}
              controls
              playsInline
              preload="metadata"
              poster={video?.thumb_url}
              className="h-full w-full"
              onLoadedMetadata={onLoadedMetadata}
              onPause={() => save()}
              onEnded={onEnded}
              onError={onMediaError}
            />
            {!video && (
              <div className="absolute inset-0 flex items-center justify-center">
                <Spinner />
              </div>
            )}
            {end.kind === "countdown" && (
              <Countdown next={end.next} onPlay={() => goTo(end.next)} onCancel={() => setEnd({ kind: "ended", next: end.next })} />
            )}
            {end.kind === "ended" && <EndScreen next={end.next} onReplay={replay} onNext={goTo} />}
          </div>

          {video && (
            <div className="px-4 pt-3 lg:px-0">
              <h1 className="text-lg font-bold leading-snug sm:text-xl">{video.title}</h1>
              <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
                <div className="min-w-0">
                  {video.channel_name && <p className="truncate font-medium">{video.channel_name}</p>}
                  <p className="text-sm text-muted">{t("watch.added", { ago: timeAgo(video.added_at) })}</p>
                </div>
                {me && (
                  <div className={autoplayBusy ? "pointer-events-none opacity-60" : ""}>
                    <Toggle label={t("watch.autoplay")} checked={me.autoplay_next} onChange={toggleAutoplay} />
                  </div>
                )}
              </div>
              {video.categories.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-2">
                  {video.categories.map((c) => (
                    <Link key={c.id} to={`/c/${c.id}`} className="rounded-full bg-surface-2 px-3 py-1 text-xs font-medium hover:bg-line">
                      {c.name}
                    </Link>
                  ))}
                </div>
              )}
              {video.description && (
                <div className="mt-4 rounded-xl bg-surface p-3 text-sm">
                  <p className={`whitespace-pre-line break-words ${showDescription ? "" : "line-clamp-3"}`}>{video.description}</p>
                  <button onClick={() => setShowDescription((s) => !s)} className="mt-1 font-semibold">
                    {showDescription ? t("common.collapse") : t("common.seeMore")}
                  </button>
                </div>
              )}
            </div>
          )}
        </div>

        <aside className="w-full shrink-0 px-4 lg:w-[400px] lg:px-0">
          {listName && <h2 className="mb-3 font-semibold">{t("watch.sameCategory", { name: listName })}</h2>}
          <div className="flex flex-col gap-2">
            {others.map((v) => (
              <VideoCard key={v.id} video={v} categoryId={listCategory} compact />
            ))}
          </div>
          {related.hasMore && (
            <button
              onClick={related.loadMore}
              disabled={related.loadingMore}
              className="mt-3 w-full rounded-full border border-line py-2 text-sm font-medium hover:bg-surface-2"
            >
              {related.loadingMore ? t("common.loadingMore") : t("common.seeMore")}
            </button>
          )}
        </aside>
      </div>
    </AppShell>
  );
}

function Countdown({ next, onPlay, onCancel }: { next: Card; onPlay: () => void; onCancel: () => void }) {
  const { t } = useI18n();
  const [left, setLeft] = useState(COUNTDOWN_SEC);
  useEffect(() => {
    if (left <= 0) {
      onPlay();
      return;
    }
    const t = window.setTimeout(() => setLeft((s) => s - 1), 1000);
    return () => window.clearTimeout(t);
  }, [left, onPlay]);

  return (
    <div className="absolute inset-0 z-10 flex items-center justify-center bg-black/95 p-4">
      <div className="w-full max-w-sm text-center">
        <p className="mb-3 text-sm text-muted">{t("watch.nextIn", { n: left })}</p>
        <Thumbnail video={next} className="mx-auto hidden w-56 sm:block" />
        <p className="mt-3 line-clamp-2 font-semibold">{next.title}</p>
        <div className="mt-4 flex justify-center gap-3">
          <button onClick={onCancel} className="rounded-full bg-surface-2 px-5 py-2 font-medium hover:bg-line">
            {t("common.cancel")}
          </button>
          <button onClick={onPlay} className="inline-flex items-center gap-1.5 rounded-full bg-fg px-5 py-2 font-medium text-bg">
            <PlayIcon width={18} height={18} /> {t("watch.playNow")}
          </button>
        </div>
      </div>
    </div>
  );
}

function EndScreen({ next, onReplay, onNext }: { next: Card | null; onReplay: () => void; onNext: (v: Card) => void }) {
  const { t } = useI18n();
  return (
    <div className="absolute inset-0 z-10 flex items-center justify-center bg-black/95 p-4">
      <div className="flex w-full max-w-md flex-col items-center gap-4 text-center">
        {next ? (
          <button onClick={() => onNext(next)} className="group w-full text-left sm:flex sm:items-center sm:gap-3">
            <Thumbnail video={next} className="hidden w-40 shrink-0 sm:block" />
            <div className="min-w-0">
              <p className="text-xs uppercase tracking-wide text-muted">{t("watch.upNext")}</p>
              <p className="line-clamp-2 font-semibold group-hover:underline">{next.title}</p>
            </div>
          </button>
        ) : (
          <p className="text-muted">{t("watch.endOfList")}</p>
        )}
        <button onClick={onReplay} className="inline-flex items-center gap-2 rounded-full bg-surface-2 px-5 py-2 font-medium hover:bg-line">
          <ReplayIcon width={18} height={18} /> {t("watch.replay")}
        </button>
      </div>
    </div>
  );
}
