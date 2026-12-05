"use client";

import * as React from "react";
import { apiRequest } from "@/lib/api-client";
import {
  getIntlLocale,
  LOCALE_STORAGE_KEY,
  translate,
  type Locale,
  type TranslationKey,
} from "@/i18n";

export interface I18nContextValue {
  locale: Locale;
  intlLocale: string;
  setLocale: (next: Locale, persistToServer?: boolean) => void;
  syncAuthenticatedLocale: (serverLocale?: string | null) => void;
  t: (key: TranslationKey, vars?: Record<string, string | number>) => string;
}

export const I18nContext = React.createContext<I18nContextValue | null>(null);

const listeners = new Set<() => void>();
let activeLocale: Locale | null = null;

function readBrowserLocale(): Locale {
  if (typeof window === "undefined") return "en";
  if (activeLocale !== null) return activeLocale;
  try {
    const stored = window.localStorage.getItem(LOCALE_STORAGE_KEY);
    if (stored === "gu" || stored === "en") {
      activeLocale = stored;
      return stored;
    }
    const navLang = window.navigator?.language?.toLowerCase() ?? "";
    if (navLang.startsWith("gu")) {
      activeLocale = "gu";
      return "gu";
    }
  } catch {
    // Ignore storage access failures
  }
  activeLocale = "en";
  return "en";
}

function subscribeLocale(cb: () => void): () => void {
  listeners.add(cb);
  return () => {
    listeners.delete(cb);
  };
}

function emitLocale(next: Locale) {
  activeLocale = next;
  if (typeof document !== "undefined") {
    document.documentElement.lang = next;
  }
  if (typeof window !== "undefined") {
    try {
      window.localStorage.setItem(LOCALE_STORAGE_KEY, next);
    } catch {
      // Ignore storage failures
    }
  }
  listeners.forEach((cb) => cb());
}

export function I18nProvider({ children }: { children: React.ReactNode }) {
  const locale = React.useSyncExternalStore<Locale>(
    subscribeLocale,
    readBrowserLocale,
    () => "en",
  );

  React.useEffect(() => {
    if (typeof document !== "undefined") {
      document.documentElement.lang = locale;
    }
  }, [locale]);

  const setLocale = React.useCallback((next: Locale, persistToServer = true) => {
    emitLocale(next);
    if (persistToServer) {
      void apiRequest<{ preferred_locale: Locale }>("/api/v1/users/preferences", {
        method: "PATCH",
        body: JSON.stringify({ preferred_locale: next }),
      }).catch(() => {
        // Unauthenticated users fall back to browser-side preference cleanly
      });
    }
  }, []);

  const syncAuthenticatedLocale = React.useCallback((serverLocale?: string | null) => {
    const resolved: Locale = serverLocale === "gu" ? "gu" : "en";
    emitLocale(resolved);
  }, []);

  const t = React.useCallback(
    (key: TranslationKey, vars?: Record<string, string | number>) =>
      translate(locale, key, vars),
    [locale],
  );

  const value = React.useMemo<I18nContextValue>(
    () => ({
      locale,
      intlLocale: getIntlLocale(locale),
      setLocale,
      syncAuthenticatedLocale,
      t,
    }),
    [locale, setLocale, syncAuthenticatedLocale, t],
  );

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}
