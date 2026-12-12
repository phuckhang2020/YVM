import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router";
import { adminApi, errorMessage, publicApi, tokens, unwrap, type YtDlpStatus } from "../../api/client";
import { Toggle } from "../../components/ui";
import { timeAgo } from "../../lib/format";
import { ErrorBox, Spinner } from "../../components/ui";
import { useAsync } from "../../lib/useAsync";
import { Button, Card, Field, PageTitle, formatBytes, inputClass, qualityLabel, useToast } from "./kit";
import { useI18n, type Lang } from "../../i18n";

export default function Settings() {
  const { t, setLang } = useI18n();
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
  const [timezone, setTimezone] = useState("");
  const [busy, setBusy] = useState(false);
  const [pw, setPw] = useState({ current: "", next: "", again: "" });
  const [pwError, setPwError] = useState<string>();

  useEffect(() => {
    if (!data.data) return;
    setQuality(data.data.settings.default_quality);
    setMinFree(data.data.settings.min_free_gb);
    setTimezone(data.data.settings.timezone);
  }, [data.data]);

  if (data.loading && !data.data) return <Spinner />;
  if (data.error) return <ErrorBox error={data.error} onRetry={data.reload} />;
  const { settings, system, health } = data.data!;
  const tools = [
    { name: "ffmpeg", ok: health.tools.ffmpeg, detail: health.tools.ffmpeg ? t("set.tool.yes") : t("set.tool.missing"), why: t("set.tool.ffmpeg") },
    { name: "Deno", ok: !!health.tools.deno, detail: health.tools.deno ?? t("set.tool.missing"), why: t("set.tool.deno") },
    { name: "yt-dlp-ejs", ok: !!health.tools.yt_dlp_ejs, detail: health.tools.yt_dlp_ejs ?? t("set.tool.missing"), why: t("set.tool.ejs") },
    { name: "yt-dlp", ok: !!health.yt_dlp_version, detail: health.yt_dlp_version ?? t("set.tool.missing"), why: t("set.tool.ytdlp") },
  ];

  const saveSettings = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      unwrap(await adminApi.PATCH("/api/v1/admin/settings", { body: { default_quality: quality, min_free_gb: minFree, timezone: timezone.trim() } }));
      toast(t("set.savedToast"));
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
    if (pw.next.length < 8) return setPwError(t("set.pwTooShort"));
    if (pw.next !== pw.again) return setPwError(t("set.pwMismatch"));
    setBusy(true);
    try {
      const r = await adminApi.POST("/api/v1/admin/password", { body: { current_password: pw.current, new_password: pw.next } });
      if (!r.response.ok) unwrap(r);
      tokens.setAdmin(null);
      toast(t("set.pwChanged"));
      navigate("/");
    } catch (err) {
      setPwError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const changeLanguage = async (next: Lang) => {
    setLang(next);
    try {
      unwrap(await adminApi.PATCH("/api/v1/admin/settings", { body: { language: next } }));
      data.reload();
    } catch (err) {
      toast(errorMessage(err), "error");
    }
  };

  const usedPct = Math.round(((system.disk_total_gb - system.disk_free_gb) / system.disk_total_gb) * 100);

  return (
    <>
      <PageTitle title={t("admin.settings")} />

      <Card className="mb-4">
        <h2 className="mb-4 font-semibold">{t("set.general")}</h2>
        <Field label={t("set.language")} hint={t("set.languageHint")}>
          <select value={settings.language} onChange={(e) => changeLanguage(e.target.value as Lang)} className={inputClass}>
            {settings.allowed_languages.map((l) => (
              <option key={l} value={l}>
                {l === "vi" ? "Tiếng Việt" : "English"}
              </option>
            ))}
          </select>
        </Field>
      </Card>

      <Card className="mb-4">
        <h2 className="mb-3 font-semibold">{t("set.storage")}</h2>
        <div className="mb-2 h-2.5 overflow-hidden rounded-full bg-surface-2">
          <div className={`h-full ${system.disk_free_gb < settings.min_free_gb ? "bg-accent" : "bg-[#30a46c]"}`} style={{ width: `${usedPct}%` }} />
        </div>
        <p className="text-sm text-muted">
          {t("set.storageLine", {
            free: system.disk_free_gb,
            total: system.disk_total_gb,
            size: formatBytes(system.library_size_bytes),
            n: system.video_count,
          })}
        </p>
      </Card>

      <Card className="mb-4">
        <h2 className="mb-3 font-semibold">{t("set.tools")}</h2>
        <ul className="space-y-2 text-sm">
          {tools.map((tool) => (
            <li key={tool.name} className="flex items-center gap-3">
              <span className={`flex h-5 w-5 items-center justify-center rounded-full text-xs font-bold ${tool.ok ? "bg-[#30a46c] text-white" : "bg-accent text-white"}`}>
                {tool.ok ? "✓" : "!"}
              </span>
              <span className="font-medium">{tool.name}</span>
              <span className="text-muted">{tool.detail}</span>
              <span className="ml-auto hidden text-xs text-muted sm:inline">{tool.why}</span>
            </li>
          ))}
        </ul>
      </Card>

      <Card className="mb-4">
        <h2 className="mb-4 font-semibold">{t("set.downloads")}</h2>
        <form onSubmit={saveSettings}>
          <Field label={t("set.defaultQuality")} hint={t("set.defaultQualityHint")}>
            <select value={quality} onChange={(e) => setQuality(Number(e.target.value))} className={inputClass}>
              {settings.allowed_qualities.map((q) => (
                <option key={q} value={q}>
                  {qualityLabel(q)}
                </option>
              ))}
            </select>
          </Field>
          <Field label={t("set.minFree")} hint={t("set.minFreeHint")}>
            <input
              type="number"
              min={1}
              max={10000}
              value={minFree}
              onChange={(e) => setMinFree(Number(e.target.value))}
              className={inputClass}
            />
          </Field>
          <Field label={t("set.timezone")} hint={t("set.timezoneHint")}>
            <input value={timezone} onChange={(e) => setTimezone(e.target.value)} placeholder="Asia/Ho_Chi_Minh" className={inputClass} />
          </Field>
          <Button type="submit" variant="primary" disabled={busy}>
            {t("set.save")}
          </Button>
        </form>
      </Card>

      <YtDlpCard />

      <Card className="mb-4">
        <h2 className="mb-4 font-semibold">{t("set.changePassword")}</h2>
        <form onSubmit={changePassword}>
          <Field label={t("set.currentPassword")}>
            <input type="password" autoComplete="current-password" value={pw.current} onChange={(e) => setPw({ ...pw, current: e.target.value })} className={inputClass} />
          </Field>
          <Field label={t("set.newPassword")} hint={t("set.newPasswordHint")}>
            <input type="password" autoComplete="new-password" value={pw.next} onChange={(e) => setPw({ ...pw, next: e.target.value })} className={inputClass} />
          </Field>
          <Field label={t("set.repeatPassword")}>
            <input type="password" autoComplete="new-password" value={pw.again} onChange={(e) => setPw({ ...pw, again: e.target.value })} className={inputClass} />
          </Field>
          {pwError && <p className="mb-3 text-sm text-[#ff8589]">{pwError}</p>}
          <Button type="submit" disabled={busy || !pw.current || !pw.next}>
            {t("set.changePasswordButton")}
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

function YtDlpCard() {
  const { t } = useI18n();
  const toast = useToast();
  const [status, setStatus] = useState<YtDlpStatus | null>(null);
  const load = async () => {
    try {
      setStatus(unwrap(await adminApi.GET("/api/v1/admin/yt-dlp")));
    } catch {
      setStatus(null);
    }
  };
  useEffect(() => {
    void load();
  }, []);
  // While the worker has not picked up "update now", look again every few seconds.
  useEffect(() => {
    if (!status?.update_requested) return;
    const timer = window.setInterval(load, 5000);
    return () => window.clearInterval(timer);
  }, [status?.update_requested]);

  if (!status) return null;
  const result = status.last_result ?? "";
  const resultText = result.startsWith("updated:")
    ? t("set.ytdlpUpdated", { v: result.slice(8) })
    : result === "up_to_date"
      ? t("set.ytdlpUpToDate")
      : result.startsWith("failed:")
        ? t("set.ytdlpFailed", { msg: result.slice(7) })
        : "";

  const setAuto = async (value: boolean) => {
    try {
      setStatus(unwrap(await adminApi.PATCH("/api/v1/admin/yt-dlp", { body: { auto_update: value } })));
    } catch (err) {
      toast(errorMessage(err), "error");
    }
  };
  const updateNow = async () => {
    try {
      setStatus(unwrap(await adminApi.POST("/api/v1/admin/yt-dlp/update")));
      toast(t("set.ytdlpRequested"));
    } catch (err) {
      toast(errorMessage(err), "error");
    }
  };

  return (
    <Card className="mb-4">
      <h2 className="mb-2 font-semibold">{t("set.ytdlp")}</h2>
      <p className="mb-3 text-sm text-muted">{t("set.ytdlpHint")}</p>
      <ul className="mb-3 space-y-1 text-sm">
        <li>{t("set.ytdlpVersion", { v: status.installed_version ?? status.loaded_version ?? "?" })}</li>
        {status.latest_version && <li className="text-muted">{t("set.ytdlpLatest", { v: status.latest_version })}</li>}
        <li className="text-muted">
          {status.last_check_at ? t("set.ytdlpLastCheck", { when: timeAgo(status.last_check_at) }) : t("set.ytdlpNever")}
          {resultText && <> · <span className={result.startsWith("failed:") ? "text-[#ff8589]" : ""}>{resultText}</span></>}
        </li>
      </ul>
      <div className="mb-3">
        <Toggle label={t("set.ytdlpAuto")} checked={status.auto_update} onChange={setAuto} />
      </div>
      <Button onClick={updateNow} disabled={status.update_requested}>
        {status.update_requested ? t("set.ytdlpPending") : t("set.ytdlpNow")}
      </Button>
    </Card>
  );
}
