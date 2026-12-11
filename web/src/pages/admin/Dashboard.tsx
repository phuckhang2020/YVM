import { Link } from "react-router";
import { adminApi, unwrap } from "../../api/client";
import { ErrorBox, Spinner } from "../../components/ui";
import { useAsync } from "../../lib/useAsync";
import { Badge, Button, Card, PageTitle, formatBytes } from "./kit";

export default function Dashboard() {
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
        title="Tổng quan"
        action={
          <Link to="/admin/add">
            <Button variant="primary">+ Thêm video</Button>
          </Link>
        }
      />
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label="Video" value={String(system.video_count)} sub={formatBytes(system.library_size_bytes)} to="/admin/library" />
        <Stat label="Danh mục" value={String(categories.length)} to="/admin/categories" />
        <Stat label="Hồ sơ" value={String(profiles.length)} to="/admin/profiles" />
        <Stat
          label="Ổ đĩa còn trống"
          value={`${system.disk_free_gb} GB`}
          sub={lowDisk ? `Dưới ${system.min_free_gb} GB, đã dừng tải` : `trên ${system.disk_total_gb} GB`}
          warn={lowDisk}
          to="/admin/settings"
        />
      </div>

      {(system.jobs.queued > 0 || system.jobs.running > 0 || system.jobs.failed > 0) && (
        <Card className="mt-4 flex flex-wrap items-center gap-3">
          {system.jobs.running + system.jobs.queued > 0 && <Badge tone="blue">{system.jobs.running + system.jobs.queued} đang chờ hoặc đang tải</Badge>}
          {system.jobs.failed > 0 && <Badge tone="red">{system.jobs.failed} lỗi</Badge>}
          <Link to="/admin/downloads" className="ml-auto text-sm font-medium text-muted hover:text-fg">
            Xem hàng đợi
          </Link>
        </Card>
      )}

      {profiles.length === 0 || categories.length === 0 ? (
        <Card className="mt-4">
          <h2 className="mb-3 font-semibold">Bắt đầu</h2>
          <ol className="list-decimal space-y-2 pl-5 text-sm text-muted">
            <li className={categories.length ? "line-through" : ""}>
              Tạo <Link to="/admin/categories" className="text-fg underline">danh mục</Link>, ví dụ Hoạt hình, Khoa học, Âm nhạc.
            </li>
            <li className={profiles.length ? "line-through" : ""}>
              Tạo <Link to="/admin/profiles" className="text-fg underline">hồ sơ</Link> cho từng người: bố mẹ bật "Xem tất cả danh mục", các con chọn danh mục được xem.
            </li>
            <li>
              <Link to="/admin/add" className="text-fg underline">Thêm video</Link> bằng link YouTube và chọn danh mục.
            </li>
          </ol>
        </Card>
      ) : null}

      {jobs.length > 0 && (
        <Card className="mt-4">
          <h2 className="mb-3 font-semibold">Tải gần đây</h2>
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
  if (status === "done") return <Badge tone="green">Xong</Badge>;
  if (status === "failed") return <Badge tone="red">Lỗi</Badge>;
  if (status === "running") return <Badge tone="blue">Đang tải {Math.round(progress * 100)}%</Badge>;
  return <Badge tone="yellow">Chờ</Badge>;
}
