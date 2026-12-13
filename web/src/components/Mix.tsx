import { useEffect, useRef } from "react";
import { Link } from "react-router";
import type { VideoCard as Card } from "../api/client";
import { CloseIcon, MixIcon } from "./Icons";
import { Thumbnail } from "./Video";
import { formatDuration } from "../lib/format";
import { useI18n } from "../i18n";

/** A mix lives in the URL: /watch/<id>?mix=<seed>&ms=<start video>[&mc=<category>], so reloads and links rebuild it. */
export interface MixParams {
  seed: number;
  start: number;
  category?: number;
}

export const MIX_LIMIT = 200;

export function newSeed() {
  return Math.floor(Math.random() * 2 ** 31);
}

export function mixHref(videoId: number, mix: MixParams) {
  const q = new URLSearchParams({ mix: String(mix.seed), ms: String(mix.start) });
  if (mix.category) q.set("mc", String(mix.category));
  return `/watch/${videoId}?${q}`;
}

export function readMix(params: URLSearchParams): MixParams | undefined {
  const seed = params.get("mix");
  const start = params.get("ms");
  if (seed == null || start == null || !/^\d+$/.test(seed) || !/^\d+$/.test(start)) return undefined;
  const mc = params.get("mc");
  return { seed: Number(seed), start: Number(start), category: mc && /^\d+$/.test(mc) ? Number(mc) : undefined };
}

/** YouTube-style mix panel: a header and its own scrolling list, with the playing video highlighted. */
export function MixPanel({
  items,
  currentId,
  mix,
  title,
  onReshuffle,
  onClose,
}: {
  items: Card[];
  currentId: number;
  mix: MixParams;
  title: string;
  onReshuffle: () => void;
  onClose: () => void;
}) {
  const { t } = useI18n();
  const list = useRef<HTMLOListElement>(null);
  const index = items.findIndex((v) => v.id === currentId);

  useEffect(() => {
    // Keep the playing video in view inside the panel (without scrolling the page).
    const box = list.current;
    const row = box?.querySelector<HTMLElement>(`[data-id="${currentId}"]`);
    if (box && row) box.scrollTop = row.offsetTop - box.offsetTop - 8;
  }, [currentId, items]);

  return (
    <section className="mb-5 overflow-hidden rounded-xl border border-line bg-surface" aria-label={t("mix.title")}>
      <div className="flex items-start gap-2 border-b border-line p-3">
        <div className="min-w-0 flex-1">
          <h2 className="truncate font-bold">{title}</h2>
          <p className="text-xs text-muted">
            {t("mix.title")}
            {index >= 0 && ` · ${t("mix.position", { i: index + 1, n: items.length })}`}
          </p>
        </div>
        <button
          onClick={onReshuffle}
          title={t("mix.reshuffle")}
          aria-label={t("mix.reshuffle")}
          className="flex h-9 w-9 items-center justify-center rounded-full hover:bg-surface-2"
        >
          <MixIcon width={18} height={18} />
        </button>
        <button
          onClick={onClose}
          title={t("mix.close")}
          aria-label={t("mix.close")}
          className="flex h-9 w-9 items-center justify-center rounded-full hover:bg-surface-2"
        >
          <CloseIcon width={18} height={18} />
        </button>
      </div>
      <ol ref={list} className="mix-list max-h-[min(60vh,520px)] overflow-y-auto overscroll-contain py-1" data-testid="mix-list">
        {items.map((v, i) => {
          const current = v.id === currentId;
          return (
            <li key={v.id} data-id={v.id}>
              <Link
                to={mixHref(v.id, mix)}
                aria-current={current || undefined}
                className={`flex items-center gap-2 px-2 py-1.5 ${current ? "bg-surface-2" : "hover:bg-surface-2/60"}`}
              >
                <span className="w-6 shrink-0 text-center text-xs text-muted">{current ? "▶" : i + 1}</span>
                <Thumbnail video={v} className="w-28 shrink-0 !rounded-lg" />
                <div className="min-w-0">
                  <h3 className="line-clamp-2 text-sm font-medium leading-snug">{v.title}</h3>
                  <p className="mt-0.5 truncate text-xs text-muted">
                    {[v.channel_name, v.duration_sec ? formatDuration(v.duration_sec) : null].filter(Boolean).join(" · ")}
                  </p>
                </div>
              </Link>
            </li>
          );
        })}
      </ol>
    </section>
  );
}

/** A home-row tile that starts a mix: a thumbnail with a stacked look and a "Mix" badge. */
export function MixTile({ title, hint, thumb, onStart }: { title: string; hint: string; thumb: Card; onStart: () => void }) {
  return (
    <button onClick={onStart} className="group block w-full text-left">
      <div className="relative pt-2">
        <div className="absolute inset-x-4 top-0 h-3 rounded-t-xl bg-surface-2" />
        <div className="absolute inset-x-2 top-1 h-3 rounded-t-xl bg-line" />
        <div className="relative">
          <Thumbnail video={{ ...thumb, duration_sec: null, position_sec: null, completed: false }} />
          <span className="absolute bottom-1.5 right-1.5 inline-flex items-center gap-1 rounded bg-black/80 px-1.5 py-0.5 text-xs font-semibold">
            <MixIcon width={14} height={14} /> Mix
          </span>
        </div>
      </div>
      <h3 className="mt-2.5 line-clamp-2 font-medium leading-snug group-hover:underline">{title}</h3>
      <p className="mt-1 line-clamp-2 text-sm text-muted">{hint}</p>
    </button>
  );
}
