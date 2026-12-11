import { useEffect, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { errorMessage } from "../api/client";
import { avatarColor } from "../lib/format";
import { CloseIcon } from "./Icons";
import { useI18n } from "../i18n";

export function Avatar({ id, name, avatar, size = 40 }: { id: number; name: string; avatar?: string | null; size?: number }) {
  const isEmoji = !!avatar && [...avatar].length <= 2;
  return (
    <span
      className="inline-flex shrink-0 select-none items-center justify-center rounded-full font-semibold text-white"
      style={{ width: size, height: size, background: avatarColor(id), fontSize: size * (isEmoji ? 0.55 : 0.42) }}
      aria-hidden
    >
      {isEmoji ? avatar : name.trim().charAt(0).toUpperCase() || "?"}
    </span>
  );
}

export function Spinner({ className = "" }: { className?: string }) {
  const { t } = useI18n();
  return (
    <div className={`flex justify-center py-10 ${className}`} role="status" aria-label={t("common.loading")}>
      <span className="h-8 w-8 animate-spin rounded-full border-2 border-line border-t-fg" />
    </div>
  );
}

export function ErrorBox({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const { t } = useI18n();
  return (
    <div className="mx-auto my-10 max-w-md rounded-xl bg-surface p-6 text-center">
      <p className="text-fg">{errorMessage(error)}</p>
      {onRetry && (
        <button onClick={onRetry} className="mt-4 rounded-full bg-surface-2 px-5 py-2 text-sm font-medium hover:bg-line">
          {t("common.retry")}
        </button>
      )}
    </div>
  );
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="mx-auto my-16 max-w-md text-center">
      <p className="text-lg font-medium">{title}</p>
      {children && <div className="mt-2 text-sm text-muted">{children}</div>}
    </div>
  );
}

export function Modal({ open, onClose, title, children }: { open: boolean; onClose: () => void; title: string; children: ReactNode }) {
  const { t } = useI18n();
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);
  if (!open) return null;
  // Rendered into <body>: a parent with backdrop-filter (the blurred header) would otherwise
  // become the containing block of this fixed overlay and squeeze it to the header's height.
  return createPortal(
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/70 sm:items-center" onClick={onClose}>
      <div
        role="dialog"
        aria-modal
        aria-label={title}
        className="safe-bottom w-full max-w-sm rounded-t-2xl bg-surface p-6 shadow-2xl sm:rounded-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-5 flex items-center justify-between">
          <h2 className="text-lg font-semibold">{title}</h2>
          <button onClick={onClose} className="-mr-2 rounded-full p-2 text-muted hover:bg-surface-2 hover:text-fg" aria-label={t("common.close")}>
            <CloseIcon width={20} height={20} />
          </button>
        </div>
        {children}
      </div>
    </div>,
    document.body,
  );
}

export function Toggle({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label: string }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      onClick={() => onChange(!checked)}
      className="inline-flex items-center gap-3 rounded-full bg-surface-2 py-2 pl-4 pr-2 text-sm font-medium hover:bg-line"
    >
      {label}
      <span className={`relative h-5 w-9 rounded-full transition-colors ${checked ? "bg-accent" : "bg-line"}`}>
        <span
          className={`absolute top-0.5 h-4 w-4 rounded-full bg-white shadow transition-all ${checked ? "left-[18px]" : "left-0.5"}`}
        />
      </span>
    </button>
  );
}
