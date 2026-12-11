/** Admin entry. Phase 5 replaces the body with the full admin pages. */
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router";
import { AUTH_EXPIRED_EVENT, adminApi, tokens, unwrap } from "../api/client";
import { AdminLoginDialog } from "../components/AdminButton";
import { BackIcon, ShieldIcon } from "../components/Icons";
import { ErrorBox, Spinner } from "../components/ui";
import { useAsync } from "../lib/useAsync";

export default function Admin() {
  const navigate = useNavigate();
  const [signedIn, setSignedIn] = useState(!!tokens.admin());

  useEffect(() => {
    const onExpired = (e: Event) => (e as CustomEvent).detail === "admin" && setSignedIn(false);
    window.addEventListener(AUTH_EXPIRED_EVENT, onExpired);
    return () => window.removeEventListener(AUTH_EXPIRED_EVENT, onExpired);
  }, []);

  const signOut = () => {
    tokens.setAdmin(null);
    navigate("/");
  };

  return (
    <div className="safe-top min-h-dvh">
      <header className="flex h-14 items-center justify-between border-b border-line px-4 sm:px-6">
        <Link to="/" className="inline-flex items-center gap-2 text-sm font-medium text-muted hover:text-fg">
          <BackIcon width={20} height={20} /> Về trang xem video
        </Link>
        <span className="inline-flex items-center gap-2 font-semibold">
          <ShieldIcon width={20} height={20} /> Quản trị
        </span>
        {signedIn ? (
          <button onClick={signOut} className="text-sm font-medium text-muted hover:text-fg">
            Thoát
          </button>
        ) : (
          <span className="w-10" />
        )}
      </header>
      {signedIn ? (
        <AdminHome />
      ) : (
        <AdminLoginDialog open onClose={() => navigate("/")} onSuccess={() => setSignedIn(true)} />
      )}
    </div>
  );
}

function AdminHome() {
  const system = useAsync(async () => unwrap(await adminApi.GET("/api/v1/admin/system")), []);
  return (
    <main className="mx-auto max-w-3xl px-4 py-8 sm:px-6">
      {system.loading && <Spinner />}
      {system.error ? <ErrorBox error={system.error} onRetry={system.reload} /> : null}
      {system.data && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Stat label="Video" value={String(system.data.video_count)} />
          <Stat label="Thư viện" value={`${(system.data.library_size_bytes / 1024 ** 3).toFixed(1)} GB`} />
          <Stat label="Ổ đĩa còn trống" value={`${system.data.disk_free_gb} GB`} />
          <Stat label="Đang chờ tải" value={String(system.data.jobs.queued + system.data.jobs.running)} />
        </div>
      )}
      <div className="mt-8 rounded-xl bg-surface p-5 text-sm text-muted">
        Trang quản trị đầy đủ (thêm video, danh mục, hồ sơ gia đình, cài đặt) sẽ có ở Phase 5. Trong lúc chờ, có thể dùng
        trang API tại{" "}
        <a href="/docs" className="text-fg underline">
          /docs
        </a>
        .
      </div>
    </main>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl bg-surface p-4">
      <p className="text-xs text-muted">{label}</p>
      <p className="mt-1 text-xl font-bold">{value}</p>
    </div>
  );
}
