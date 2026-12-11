import { translate, type MessageKey } from "../i18n";

export function formatDuration(totalSec: number | null | undefined): string {
  if (!totalSec || totalSec < 0) return "";
  const s = Math.floor(totalSec % 60);
  const m = Math.floor((totalSec / 60) % 60);
  const h = Math.floor(totalSec / 3600);
  const pad = (n: number) => String(n).padStart(2, "0");
  return h > 0 ? `${h}:${pad(m)}:${pad(s)}` : `${m}:${pad(s)}`;
}

export function timeAgo(iso: string): string {
  const diff = (Date.now() - new Date(iso).getTime()) / 1000;
  if (diff < 60) return translate("time.justNow");
  const steps: [number, MessageKey][] = [
    [60, "time.minute"],
    [24, "time.hour"],
    [30, "time.day"],
    [12, "time.month"],
    [Number.POSITIVE_INFINITY, "time.year"],
  ];
  let value = diff / 60;
  for (const [size, unit] of steps) {
    if (value < size) return translate("time.ago", { n: Math.floor(value), unit: translate(unit) });
    value /= size;
  }
  return "";
}

/** Fraction watched, for the red bar under thumbnails. */
export function watchedFraction(position: number | null | undefined, duration: number | null | undefined, completed: boolean) {
  if (completed) return 1;
  if (!position || !duration) return 0;
  return Math.min(position / duration, 1);
}

const AVATAR_COLORS = ["#e5484d", "#f76b15", "#ffc53d", "#30a46c", "#12a594", "#0090ff", "#6e56cf", "#d6409f"];

export function avatarColor(id: number): string {
  return AVATAR_COLORS[id % AVATAR_COLORS.length];
}
