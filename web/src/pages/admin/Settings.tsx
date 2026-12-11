import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router";
import { adminApi, errorMessage, publicApi, tokens, unwrap } from "../../api/client";
import { ErrorBox, Spinner } from "../../components/ui";
import { useAsync } from "../../lib/useAsync";
import { Button, Card, Field, PageTitle, QUALITY_LABELS, formatBytes, inputClass, useToast } from "./kit";

export default function Settings() {
  const toast = useToast();
  const navigate = useNavigate();
  const data = useAsync(async () => {
    const [settings, system, health] = await Promise.all([
      adminApi.GET("/api/v1/admin/settings").then(unwrap),
      adminApi.GET("/api/v1/admin/system").then(unwrap),
      publicApi.GET("/api/v1/health").then(unwrap),
    ]);
    return { settings, system, health };
  }, []);
  const [quality, setQuality] = useState(720);
  const [minFree, setMinFree] = useState(30);
  const [busy, setBusy] = useState(false);
  const [pw, setPw] = useState({ current: "", next: "", again: "" });
  const [pwError, setPwError] = useState<string>();

  useEffect(() => {
    if (!data.data) return;
    setQuality(data.data.settings.default_quality);
    setMinFree(data.data.settings.min_free_gb);
  }, [data.data]);

  if (data.loading && !data.data) return <Spinner />;
  if (data.error) return <ErrorBox error={data.error} onRetry={data.reload} />;
  const { settings, system, health } = data.data!;
  const tools = [
    { name: "ffmpeg", ok: health.tools.ffmpeg, detail: health.tools.ffmpeg ? "có" : "thiếu", why: "ghép hình và tiếng thành MP4" },
    { name: "Deno", ok: !!health.tools.deno, detail: health.tools.deno ?? "thiếu", why: "giải kiểm tra JavaScript của YouTube" },
    { name: "yt-dlp-ejs", ok: !!health.tools.yt_dlp_ejs, detail: health.tools.yt_dlp_ejs ?? "thiếu", why: "đi kèm Deno" },
    { name: "yt-dlp", ok: !!health.yt_dlp_version, detail: health.yt_dlp_version ?? "thiếu", why: "tải video" },
  ];

  const saveSettings = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      unwrap(await adminApi.PATCH("/api/v1/admin/settings", { body: { default_quality: quality, min_free_gb: minFree } }));
      toast("Đã lưu cài đặt");
      data.reload();
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setBusy(false);
    }
  };

  const changePassword = async (e: FormEvent) => {
    e.preventDefault();
    setPwError(undefined);
    if (pw.next.length < 8) return setPwError("Mật khẩu mới cần ít nhất 8 ký tự.");
    if (pw.next !== pw.again) return setPwError("Hai lần nhập mật khẩu mới chưa khớp.");
    setBusy(true);
    try {
      const r = await adminApi.POST("/api/v1/admin/password", { body: { current_password: pw.current, new_password: pw.next } });
      if (!r.response.ok) unwrap(r);
      tokens.setAdmin(null);
      toast("Đã đổi mật khẩu. Đăng nhập lại bằng mật khẩu mới.");
      navigate("/");
    } catch (err) {
      setPwError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const usedPct = Math.round(((system.disk_total_gb - system.disk_free_gb) / system.disk_total_gb) * 100);

  return (
    <>
      <PageTitle title="Cài đặt" />

      <Card className="mb-4">
        <h2 className="mb-3 font-semibold">Ổ lưu trữ</h2>
        <div className="mb-2 h-2.5 overflow-hidden rounded-full bg-surface-2">
          <div className={`h-full ${system.disk_free_gb < settings.min_free_gb ? "bg-accent" : "bg-[#30a46c]"}`} style={{ width: `${usedPct}%` }} />
        </div>
        <p className="text-sm text-muted">
          Còn trống {system.disk_free_gb} GB trên {system.disk_total_gb} GB · thư viện chiếm {formatBytes(system.library_size_bytes)} (
          {system.video_count} video)
        </p>
      </Card>

      <Card className="mb-4">
        <h2 className="mb-3 font-semibold">Thành phần tải video</h2>
        <ul className="space-y-2 text-sm">
          {tools.map((t) => (
            <li key={t.name} className="flex items-center gap-3">
              <span className={`flex h-5 w-5 items-center justify-center rounded-full text-xs font-bold ${t.ok ? "bg-[#30a46c] text-white" : "bg-accent text-white"}`}>
                {t.ok ? "✓" : "!"}
              </span>
              <span className="font-medium">{t.name}</span>
              <span className="text-muted">{t.detail}</span>
              <span className="ml-auto hidden text-xs text-muted sm:inline">{t.why}</span>
            </li>
          ))}
        </ul>
      </Card>

      <Card className="mb-4">
        <h2 className="mb-4 font-semibold">Tải video</h2>
        <form onSubmit={saveSettings}>
          <Field label="Chất lượng mặc định" hint="Khi thêm video vẫn chọn lại được cho từng lần.">
            <select value={quality} onChange={(e) => setQuality(Number(e.target.value))} className={inputClass}>
              {settings.allowed_qualities.map((q) => (
                <option key={q} value={q}>
                  {QUALITY_LABELS[q] ?? `${q}p`}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Dừng tải khi ổ còn trống dưới (GB)" hint="Ổ C cũng là ổ của Windows, nên chừa khoảng 30 GB trở lên.">
            <input
              type="number"
              min={1}
              max={10000}
              value={minFree}
              onChange={(e) => setMinFree(Number(e.target.value))}
              className={inputClass}
            />
          </Field>
          <Button type="submit" variant="primary" disabled={busy}>
            Lưu cài đặt
          </Button>
        </form>
      </Card>

      <Card className="mb-4">
        <h2 className="mb-4 font-semibold">Đổi mật khẩu quản trị</h2>
        <form onSubmit={changePassword}>
          <Field label="Mật khẩu hiện tại">
            <input type="password" autoComplete="current-password" value={pw.current} onChange={(e) => setPw({ ...pw, current: e.target.value })} className={inputClass} />
          </Field>
          <Field label="Mật khẩu mới" hint="Ít nhất 8 ký tự. Các thiết bị đang đăng nhập quản trị sẽ bị thoát.">
            <input type="password" autoComplete="new-password" value={pw.next} onChange={(e) => setPw({ ...pw, next: e.target.value })} className={inputClass} />
          </Field>
          <Field label="Nhập lại mật khẩu mới">
            <input type="password" autoComplete="new-password" value={pw.again} onChange={(e) => setPw({ ...pw, again: e.target.value })} className={inputClass} />
          </Field>
          {pwError && <p className="mb-3 text-sm text-[#ff8589]">{pwError}</p>}
          <Button type="submit" disabled={busy || !pw.current || !pw.next}>
            Đổi mật khẩu
          </Button>
        </form>
      </Card>

      <p className="text-xs text-muted">
        YVM {system.app_version} · yt-dlp {system.yt_dlp_version ?? "?"} ·{" "}
        <a href="/docs" className="underline">
          API
        </a>
      </p>
    </>
  );
}
