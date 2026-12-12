import { useEffect, useState } from "react";
import { BackspaceIcon } from "./Icons";
import { useI18n } from "../i18n";

/** Big-button number pad that kids can use. With a known PIN length it shows exactly that many dots
 *  and submits by itself on the last digit; otherwise (older PINs) 4-6 digits and the OK button. */
export function PinPad({
  onSubmit,
  busy,
  error,
  length,
}: {
  onSubmit: (pin: string) => void;
  busy: boolean;
  error?: string;
  length?: number | null;
}) {
  const maxLength = length ?? 6;
  const minLength = length ?? 4;
  const { t } = useI18n();
  const [pin, setPin] = useState("");

  useEffect(() => {
    if (error) setPin("");
  }, [error]);

  const press = (d: string) => {
    if (busy || pin.length >= maxLength) return;
    const next = pin + d;
    setPin(next);
    if (next.length === maxLength) onSubmit(next);
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (/^\d$/.test(e.key)) press(e.key);
      else if (e.key === "Backspace") setPin((p) => p.slice(0, -1));
      else if (e.key === "Enter" && pin.length >= minLength) onSubmit(pin);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  return (
    <div>
      <div className="mb-2 flex justify-center gap-3" aria-label={t("pin.entered", { n: pin.length })}>
        {Array.from({ length: length ?? Math.max(4, pin.length) }).map((_, i) => (
          <span
            key={i}
            className={`h-3.5 w-3.5 rounded-full border-2 ${
              i < pin.length ? "border-fg bg-fg" : "border-muted"
            }`}
          />
        ))}
      </div>
      <p className="mb-4 h-5 text-center text-sm text-accent" role="alert">
        {error}
      </p>
      <div className="grid grid-cols-3 gap-3">
        {["1", "2", "3", "4", "5", "6", "7", "8", "9"].map((d) => (
          <Key key={d} onClick={() => press(d)}>
            {d}
          </Key>
        ))}
        <Key onClick={() => setPin((p) => p.slice(0, -1))} label={t("pin.delete")}>
          <BackspaceIcon />
        </Key>
        <Key onClick={() => press("0")}>0</Key>
        <Key onClick={() => onSubmit(pin)} disabled={pin.length < minLength || busy} accent label={t("pin.done")}>
          OK
        </Key>
      </div>
    </div>
  );
}

function Key({
  children,
  onClick,
  disabled,
  accent,
  label,
}: {
  children: React.ReactNode;
  onClick: () => void;
  disabled?: boolean;
  accent?: boolean;
  label?: string;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      aria-label={label}
      className={`flex h-16 items-center justify-center rounded-2xl text-2xl font-semibold transition active:scale-95 disabled:opacity-40 ${
        accent ? "bg-accent text-white hover:bg-accent-hover" : "bg-surface-2 hover:bg-line"
      }`}
    >
      {children}
    </button>
  );
}
