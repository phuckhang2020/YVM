import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router";
import { errorMessage, publicApi, tokens, unwrap } from "../api/client";
import { ShieldIcon } from "./Icons";
import { Modal } from "./ui";
import { useI18n } from "../i18n";

/** "Quản trị" shortcut. Always visible; opening it needs the admin password. */
export function AdminButton({ compact = false }: { compact?: boolean }) {
  const { t } = useI18n();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);

  const go = () => {
    if (tokens.admin()) navigate("/admin");
    else setOpen(true);
  };

  return (
    <>
      <button
        onClick={go}
        className="inline-flex items-center gap-2 rounded-full border border-line px-3 py-1.5 text-sm font-medium text-fg hover:bg-surface-2"
        aria-label={t("common.admin")}
      >
        <ShieldIcon width={18} height={18} />
        {!compact && <span>{t("common.admin")}</span>}
      </button>
      <AdminLoginDialog open={open} onClose={() => setOpen(false)} onSuccess={() => navigate("/admin")} />
    </>
  );
}

export function AdminLoginDialog({ open, onClose, onSuccess }: { open: boolean; onClose: () => void; onSuccess: () => void }) {
  const { t } = useI18n();
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!password) return;
    setBusy(true);
    setError(undefined);
    try {
      const res = unwrap(await publicApi.POST("/api/v1/auth/admin", { body: { password } }));
      tokens.setAdmin(res.access_token);
      setPassword("");
      onClose();
      onSuccess();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal open={open} onClose={onClose} title={t("adminLogin.title")}>
      <form onSubmit={submit}>
        <label className="mb-2 block text-sm text-muted" htmlFor="admin-password">
          {t("adminLogin.password")}
        </label>
        <input
          id="admin-password"
          type="password"
          autoFocus
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          className="w-full rounded-xl border border-line bg-bg px-4 py-3 text-base outline-none focus:border-fg"
        />
        <p className="mt-2 h-5 text-sm text-accent" role="alert">
          {error}
        </p>
        <button
          type="submit"
          disabled={busy || !password}
          className="mt-2 w-full rounded-xl bg-accent py-3 font-semibold text-white hover:bg-accent-hover disabled:opacity-50"
        >
          {busy ? t("adminLogin.checking") : t("adminLogin.open")}
        </button>
      </form>
    </Modal>
  );
}
