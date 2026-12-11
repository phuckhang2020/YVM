import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router";
import { adminApi, errorMessage, unwrap, type Job } from "../../api/client";
import { ErrorBox, Spinner } from "../../components/ui";
import { JobBadge } from "./Dashboard";
import { Button, Card, PageTitle, useToast } from "./kit";
import { locale, useI18n } from "../../i18n";

type Filter = "all" | "active" | "failed";

export default function Downloads() {
  const { t } = useI18n();
  const toast = useToast();
  const [jobs, setJobs] = useState<Job[] | null>(null);
  const [error, setError] = useState<unknown>();
  const [filter, setFilter] = useState<Filter>("all");

  const load = useCallback(async () => {
    try {
      setJobs(unwrap(await adminApi.GET("/api/v1/admin/downloads", { params: { query: { limit: 200 } } })));
      setError(undefined);
    } catch (err) {
      setError(err);
    }
  }, []);

  const active = jobs?.some((j) => j.status === "queued" || j.status === "running") ?? false;
  useEffect(() => {
    void load();
    const t = window.setInterval(load, active ? 2000 : 10000);
    return () => window.clearInterval(t);
  }, [load, active]);

  const act = async (job: Job, kind: "retry" | "delete") => {
    try {
      if (kind === "retry") {
        unwrap(await adminApi.POST("/api/v1/admin/downloads/{job_id}/retry", { params: { path: { job_id: job.id } } }));
        toast(t("dl.requeued"));
      } else {
        const r = await adminApi.DELETE("/api/v1/admin/downloads/{job_id}", { params: { path: { job_id: job.id } } });
        if (!r.response.ok) unwrap(r);
      }
      await load();
    } catch (err) {
      toast(errorMessage(err), "error");
    }
  };

  if (error && !jobs) return <ErrorBox error={error} onRetry={load} />;
  if (!jobs) return <Spinner />;

  const shown = jobs.filter((j) =>
    filter === "all" ? true : filter === "failed" ? j.status === "failed" : j.status === "queued" || j.status === "running",
  );
  const counts = {
    all: jobs.length,
    active: jobs.filter((j) => j.status === "queued" || j.status === "running").length,
    failed: jobs.filter((j) => j.status === "failed").length,
  };
  const chip = (f: Filter, label: string) => (
    <button
      onClick={() => setFilter(f)}
      className={`rounded-lg px-3 py-1.5 text-sm font-medium ${filter === f ? "bg-fg text-bg" : "bg-surface-2 hover:bg-line"}`}
    >
      {label} ({counts[f]})
    </button>
  );

  return (
    <>
      <PageTitle
        title={t("admin.downloads")}
        action={
          <Link to="/admin/add">
            <Button variant="primary">{t("dl.add")}</Button>
          </Link>
        }
      />
      <div className="mb-4 flex flex-wrap gap-2">
        {chip("all", t("dl.all"))}
        {chip("active", t("dl.active"))}
        {chip("failed", t("dl.failed"))}
      </div>
      {shown.length === 0 ? (
        <Card className="text-center text-sm text-muted">{t("dl.empty")}</Card>
      ) : (
        <ul className="space-y-2">
          {shown.map((j) => (
            <li key={j.id}>
              <Card className="!p-3 sm:!p-4">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <a href={j.url} target="_blank" rel="noreferrer" className="line-clamp-2 text-sm font-medium hover:underline">
                      {j.title ?? j.youtube_id ?? j.url}
                    </a>
                    <p className="mt-0.5 text-xs text-muted">
                      {new Date(j.created_at).toLocaleString(locale())}
                      {j.requested_quality ? ` · ${j.requested_quality}p` : ""}
                    </p>
                  </div>
                  <JobBadge status={j.status} progress={j.progress} />
                </div>
                {j.status === "running" && (
                  <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-surface-2">
                    <div className="h-full bg-[#0090ff] transition-all" style={{ width: `${Math.round(j.progress * 100)}%` }} />
                  </div>
                )}
                {j.error && <p className="mt-2 break-words text-xs text-[#ff8589]">{j.error}</p>}
                {(j.status === "failed" || j.status === "done" || j.status === "queued") && (
                  <div className="mt-3 flex gap-2">
                    {j.status === "failed" && (
                      <Button className="!py-1.5" onClick={() => act(j, "retry")}>
                        {t("dl.retry")}
                      </Button>
                    )}
                    {j.status === "done" && j.video_id && (
                      <Link to={`/admin/library?video=${j.video_id}`}>
                        <Button className="!py-1.5">{t("dl.openInLibrary")}</Button>
                      </Link>
                    )}
                    <Button variant="ghost" className="!py-1.5" onClick={() => act(j, "delete")}>
                      {j.status === "queued" ? t("dl.cancel") : t("dl.remove")}
                    </Button>
                  </div>
                )}
              </Card>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
