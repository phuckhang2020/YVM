import { Link } from "react-router";
import { adminApi, unwrap } from "../../api/client";
import { ErrorBox, Spinner } from "../../components/ui";
import { useAsync } from "../../lib/useAsync";
import { Badge, Button, Card, PageTitle, formatBytes } from "./kit";
import { useI18n } from "../../i18n";

export default function Dashboard() {
  const { t } = useI18n();
  const data = useAsync(async () => {
    const [system, jobs, profiles, categories] = await Promise.all([
      adminApi.GET("/api/v1/admin/system").then(unwrap),
      adminApi.GET("/api/v1/admin/downloads", { params: { query: { limit: 5 } } }).then(unwrap),
      adminApi.GET("/api/v1/admin/profiles").then(unwrap),
      adminApi.GET("/api/v1/admin/categories").then(unwrap),
    ]);
    return { system, jobs, profiles, categories };
  }, []);

  if (data.loading && !data.data) return <Spinner />;
  if (data.error) return <ErrorBox error={data.error} onRetry={data.reload} />;
  const { system, jobs, profiles, categories } = data.data!;
  const lowDisk = system.disk_free_gb < system.min_free_gb;

  return (
    <>
      <PageTitle
        title={t("admin.overview")}
        action={
          <Link to="/admin/add">
            <Button variant="primary">{t("dash.addVideo")}</Button>
          </Link>
        }
      />
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label={t("dash.videos")} value={String(system.video_count)} sub={formatBytes(system.library_size_bytes)} to="/admin/library" />
        <Stat label={t("dash.categories")} value={String(categories.length)} to="/admin/categories" />
        <Stat label={t("dash.profiles")} value={String(profiles.length)} to="/admin/profiles" />
        <Stat
          label={t("dash.diskFree")}
          value={`${system.disk_free_gb} GB`}
          sub={lowDisk ? t("dash.diskLow", { gb: system.min_free_gb }) : t("dash.diskOf", { gb: system.disk_total_gb })}
          warn={lowDisk}
          to="/admin/settings"
        />
      </div>

      {(system.pending_channel_items ?? 0) > 0 && (
        <Card className="mt-4 flex flex-wrap items-center gap-3">
          <Badge tone="yellow">{t("dash.pendingChannel", { n: system.pending_channel_items ?? 0 })}</Badge>
          <Link to="/admin/channels" className="ml-auto text-sm font-medium text-muted hover:text-fg">
            {t("dash.review")}
          </Link>
        </Card>
      )}

      {(system.jobs.queued > 0 || system.jobs.running > 0 || system.jobs.failed > 0) && (
        <Card className="mt-4 flex flex-wrap items-center gap-3">
          {system.jobs.running + system.jobs.queued > 0 && <Badge tone="blue">{t("dash.activeJobs", { n: system.jobs.running + system.jobs.queued })}</Badge>}
          {system.jobs.failed > 0 && <Badge tone="red">{t("dash.failedJobs", { n: system.jobs.failed })}</Badge>}
          <Link to="/admin/downloads" className="ml-auto text-sm font-medium text-muted hover:text-fg">
            {t("dash.viewQueue")}
          </Link>
        </Card>
      )}

      {profiles.length === 0 || categories.length === 0 ? (
        <Card className="mt-4">
          <h2 className="mb-3 font-semibold">{t("dash.start")}</h2>
          <ol className="list-decimal space-y-2 pl-5 text-sm text-muted">
            <li className={categories.length ? "line-through" : ""}>
              <Link to="/admin/categories" className="text-fg underline">{t("dash.step1")}</Link>
            </li>
            <li className={profiles.length ? "line-through" : ""}>
              <Link to="/admin/profiles" className="text-fg underline">{t("dash.step2")}</Link>
            </li>
            <li>
              <Link to="/admin/add" className="text-fg underline">{t("dash.step3")}</Link>
            </li>
          </ol>
        </Card>
      ) : null}

      {jobs.length > 0 && (
        <Card className="mt-4">
          <h2 className="mb-3 font-semibold">{t("dash.recent")}</h2>
          <ul className="divide-y divide-line text-sm">
            {jobs.map((j) => (
              <li key={j.id} className="flex items-center justify-between gap-3 py-2.5">
                <span className="truncate text-muted">{j.title ?? j.youtube_id ?? j.url}</span>
                <JobBadge status={j.status} progress={j.progress} />
              </li>
            ))}
          </ul>
        </Card>
      )}

      <p className="mt-6 text-xs text-muted">
        YVM {system.app_version} · yt-dlp {system.yt_dlp_version ?? "?"}
      </p>
    </>
  );
}

function Stat({ label, value, sub, warn, to }: { label: string; value: string; sub?: string; warn?: boolean; to: string }) {
  return (
    <Link to={to} className={`rounded-2xl p-4 transition hover:bg-surface-2 ${warn ? "bg-accent/15" : "bg-surface"}`}>
      <p className="text-xs text-muted">{label}</p>
      <p className="mt-1 text-2xl font-bold">{value}</p>
      {sub && <p className={`mt-0.5 text-xs ${warn ? "text-[#ff8589]" : "text-muted"}`}>{sub}</p>}
    </Link>
  );
}

export function JobBadge({ status, progress }: { status: string; progress: number }) {
  const { t } = useI18n();
  if (status === "done") return <Badge tone="green">{t("job.done")}</Badge>;
  if (status === "failed") return <Badge tone="red">{t("job.failed")}</Badge>;
  if (status === "running") return <Badge tone="blue">{t("job.running", { pct: Math.round(progress * 100) })}</Badge>;
  return <Badge tone="yellow">{t("job.queued")}</Badge>;
}
