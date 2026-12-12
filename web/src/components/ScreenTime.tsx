import { Link } from "react-router";
import { api, unwrap, type ScreenTime } from "../api/client";
import { useAsync } from "../lib/useAsync";
import { useSession } from "../session";
import { useI18n } from "../i18n";

/** Today's watch time for the signed-in profile (null while loading or on error). */
export function useScreenTime(deps: unknown[] = []) {
  const { me } = useSession();
  return useAsync<ScreenTime | null>(
    async () => (me ? unwrap(await api.GET("/api/v1/me/screen-time")) : null),
    [me?.id, ...deps],
  );
}

export function minutesLeft(st: ScreenTime): number | null {
  return st.remaining_sec == null ? null : Math.ceil(st.remaining_sec / 60);
}

/** Small "N min left today" pill, only for profiles with a daily limit. */
export function TimeLeftPill({ st }: { st: ScreenTime | null | undefined }) {
  const { t } = useI18n();
  if (!st || st.remaining_sec == null || !st.allowed_now) return null;
  const min = minutesLeft(st) ?? 0;
  return (
    <span
      className={`inline-flex items-center rounded-full px-3 py-1 text-xs font-semibold ${
        min <= 5 ? "bg-accent/20 text-accent" : "bg-surface-2 text-muted"
      }`}
    >
      {t("st.left", { min })}
    </span>
  );
}

/** Full message shown instead of a video when watching is not allowed now. */
export function ScreenTimeBlock({ reason, st }: { reason: string; st?: ScreenTime | null }) {
  const { t } = useI18n();
  const outside = reason === "outside_allowed_hours";
  return (
    <div className="mx-auto flex max-w-md flex-col items-center px-6 py-16 text-center">
      <div className="mb-5 text-6xl" aria-hidden>
        {outside ? "🌙" : "⏰"}
      </div>
      <h1 className="text-2xl font-bold">{outside ? t("st.outsideTitle") : t("st.timeUpTitle")}</h1>
      <p className="mt-3 text-muted">
        {outside && st?.window_start && st.window_end
          ? t("st.outsideBody", { start: st.window_start, end: st.window_end })
          : outside
            ? t("err.outside_allowed_hours")
            : t("st.timeUpBody")}
      </p>
      <p className="mt-2 text-sm text-muted">{t("st.askParent")}</p>
      <Link to="/" className="mt-6 rounded-full bg-fg px-6 py-2.5 font-semibold text-bg">
        {t("st.backHome")}
      </Link>
    </div>
  );
}
