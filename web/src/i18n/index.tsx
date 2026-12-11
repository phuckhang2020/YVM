/**
 * Two languages (vi, en). The language is a server setting (Admin > Settings), read from
 * GET /api/v1/config at start-up, so the web app and the iPhone app always match.
 */
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { en } from "./en";
import { vi, type MessageKey } from "./vi";

export type Lang = "vi" | "en";
export type { MessageKey };

const DICTS: Record<Lang, Record<MessageKey, string>> = { vi, en };
const STORAGE_KEY = "yvm.lang";

function initialLang(): Lang {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved === "vi" || saved === "en") return saved;
  } catch {
    /* ignore */
  }
  return "vi";
}

let current: Lang = initialLang();

/** Translate outside React (e.g. API error messages). Inside components prefer useI18n(). */
export function translate(key: MessageKey, vars?: Record<string, string | number>): string {
  let text = DICTS[current][key] ?? vi[key] ?? key;
  if (vars) for (const [k, v] of Object.entries(vars)) text = text.split(`{${k}}`).join(String(v));
  return text;
}

export function currentLang(): Lang {
  return current;
}

export function locale(): string {
  return current === "vi" ? "vi-VN" : "en-US";
}

interface I18n {
  lang: Lang;
  t: typeof translate;
  setLang: (lang: Lang) => void;
}

const I18nContext = createContext<I18n>({ lang: current, t: translate, setLang: () => undefined });

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(current);

  const setLang = useCallback((next: Lang) => {
    current = next;
    try {
      localStorage.setItem(STORAGE_KEY, next);
    } catch {
      /* ignore */
    }
    document.documentElement.lang = next;
    setLangState(next);
  }, []);

  useEffect(() => {
    document.documentElement.lang = current;
    fetch("/api/v1/config")
      .then((r) => (r.ok ? r.json() : null))
      .then((cfg: { language?: string } | null) => {
        if (cfg?.language === "vi" || cfg?.language === "en") setLang(cfg.language);
      })
      .catch(() => undefined);
  }, [setLang]);

  // `lang` in the value makes every consumer re-render when the language changes.
  return <I18nContext.Provider value={{ lang, t: translate, setLang }}>{children}</I18nContext.Provider>;
}

export const useI18n = () => useContext(I18nContext);
