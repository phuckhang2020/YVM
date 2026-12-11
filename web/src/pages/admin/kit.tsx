/** Small building blocks shared by the admin pages. */
import { createContext, useCallback, useContext, useState, type ButtonHTMLAttributes, type ReactNode } from "react";
import type { Category } from "../../api/client";
import { Modal } from "../../components/ui";
import { translate, useI18n, type MessageKey } from "../../i18n";

export const CATEGORY_COLORS = ["#e5484d", "#f76b15", "#ffc53d", "#30a46c", "#12a594", "#0090ff", "#6e56cf", "#d6409f", "#8d8d8d"];
export const AVATAR_EMOJIS = ["👨", "👩", "👦", "👧", "👶", "👴", "👵", "🐰", "🦖", "🐻", "🐼", "🦊", "🐱", "🐶", "🦁", "🐸", "🐵", "🦄", "🐙", "🚀"];
export function qualityLabel(q: number): string {
  return [360, 480, 720, 1080].includes(q) ? translate(`quality.${q}` as MessageKey) : `${q}p`;
}

type Variant = "primary" | "secondary" | "danger" | "ghost";
const VARIANTS: Record<Variant, string> = {
  primary: "bg-accent text-white hover:bg-accent-hover",
  secondary: "bg-surface-2 text-fg hover:bg-line",
  danger: "bg-transparent text-accent border border-accent/50 hover:bg-accent/10",
  ghost: "bg-transparent text-muted hover:text-fg hover:bg-surface-2",
};

export function Button({
  variant = "secondary",
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }) {
  return (
    <button
      {...props}
      className={`inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold transition disabled:cursor-not-allowed disabled:opacity-50 ${VARIANTS[variant]} ${className}`}
    />
  );
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`rounded-2xl bg-surface p-4 sm:p-5 ${className}`}>{children}</div>;
}

export function PageTitle({ title, action }: { title: string; action?: ReactNode }) {
  return (
    <div className="mb-5 flex items-center justify-between gap-3">
      <h1 className="text-2xl font-bold">{title}</h1>
      {action}
    </div>
  );
}

/** A labelled form row. Use group for rows of buttons (chips, colours, avatars):
 *  a <label> around several buttons would make them all answer to the label. */
export function Field({ label, hint, group, children }: { label: string; hint?: ReactNode; group?: boolean; children: ReactNode }) {
  if (group) {
    return (
      <div className="mb-4" role="group" aria-label={label}>
        <span className="mb-1.5 block text-sm font-medium">{label}</span>
        {children}
        {hint && <span className="mt-1.5 block text-xs text-muted">{hint}</span>}
      </div>
    );
  }
  return (
    <label className="mb-4 block">
      <span className="mb-1.5 block text-sm font-medium">{label}</span>
      {children}
      {hint && <span className="mt-1.5 block text-xs text-muted">{hint}</span>}
    </label>
  );
}

export const inputClass =
  "w-full rounded-xl border border-line bg-bg px-3.5 py-2.5 text-base outline-none placeholder:text-muted/70 focus:border-fg";

export function Badge({ children, tone = "neutral" }: { children: ReactNode; tone?: "neutral" | "green" | "red" | "blue" | "yellow" }) {
  const tones = {
    neutral: "bg-surface-2 text-muted",
    green: "bg-[#30a46c]/20 text-[#4cc38a]",
    red: "bg-accent/20 text-[#ff8589]",
    blue: "bg-[#0090ff]/20 text-[#70b8ff]",
    yellow: "bg-[#ffc53d]/20 text-[#ffd666]",
  };
  return <span className={`inline-flex items-center rounded-md px-2 py-0.5 text-xs font-medium ${tones[tone]}`}>{children}</span>;
}

/** Multi-select chips for categories. */
export function CategoryPicker({
  categories,
  value,
  onChange,
  disabled,
}: {
  categories: Category[];
  value: number[];
  onChange: (ids: number[]) => void;
  disabled?: boolean;
}) {
  const { t } = useI18n();
  const toggle = (id: number) => onChange(value.includes(id) ? value.filter((v) => v !== id) : [...value, id]);
  if (categories.length === 0) return <p className="text-sm text-muted">{t("cat.none")}</p>;
  return (
    <div className={`flex flex-wrap gap-2 ${disabled ? "pointer-events-none opacity-40" : ""}`}>
      {categories.map((c) => {
        const on = value.includes(c.id);
        return (
          <button
            key={c.id}
            type="button"
            onClick={() => toggle(c.id)}
            aria-pressed={on}
            className={`inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-sm font-medium transition ${
              on ? "border-fg bg-fg text-bg" : "border-line bg-transparent text-fg hover:bg-surface-2"
            }`}
          >
            <span className="h-2.5 w-2.5 rounded-full" style={{ background: c.color ?? "#8d8d8d" }} />
            {c.name}
          </button>
        );
      })}
    </div>
  );
}

export function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel,
  onConfirm,
  onClose,
  busy,
}: {
  open: boolean;
  title: string;
  message: ReactNode;
  confirmLabel: string;
  onConfirm: () => void;
  onClose: () => void;
  busy?: boolean;
}) {
  const { t } = useI18n();
  return (
    <Modal open={open} onClose={onClose} title={title}>
      <div className="mb-6 text-sm text-muted">{message}</div>
      <div className="flex gap-3">
        <Button className="flex-1" onClick={onClose}>
          {t("common.no")}
        </Button>
        <Button className="flex-1" variant="primary" onClick={onConfirm} disabled={busy}>
          {confirmLabel}
        </Button>
      </div>
    </Modal>
  );
}

// ------------------------------------------------------------------- toasts

const ToastContext = createContext<(msg: string, tone?: "ok" | "error") => void>(() => undefined);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toast, setToast] = useState<{ msg: string; tone: "ok" | "error"; id: number } | null>(null);
  const show = useCallback((msg: string, tone: "ok" | "error" = "ok") => {
    const id = Date.now();
    setToast({ msg, tone, id });
    window.setTimeout(() => setToast((t) => (t?.id === id ? null : t)), 3500);
  }, []);
  return (
    <ToastContext.Provider value={show}>
      {children}
      {toast && (
        <div className="safe-bottom pointer-events-none fixed inset-x-0 bottom-4 z-[60] flex justify-center px-4">
          <div
            role="status"
            className={`pointer-events-auto rounded-xl px-4 py-3 text-sm font-medium shadow-2xl ${
              toast.tone === "error" ? "bg-accent text-white" : "bg-fg text-bg"
            }`}
          >
            {toast.msg}
          </div>
        </div>
      )}
    </ToastContext.Provider>
  );
}

export const useToast = () => useContext(ToastContext);

export function formatBytes(bytes: number | null | undefined): string {
  if (!bytes) return "";
  const units = ["B", "KB", "MB", "GB", "TB"];
  let v = bytes;
  let i = 0;
  while (v >= 1024 && i < units.length - 1) {
    v /= 1024;
    i++;
  }
  return `${v.toFixed(v >= 10 || i === 0 ? 0 : 1)} ${units[i]}`;
}
