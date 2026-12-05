import { en } from "@/i18n/en";
import { gu } from "@/i18n/gu";
import type { Locale, TranslationDictionary, TranslationKey } from "@/i18n/types";

export const DICTIONARIES: Record<Locale, TranslationDictionary> = { en, gu };

export const LOCALE_STORAGE_KEY = "expense_manager_locale";

export function getIntlLocale(locale: Locale): string {
  return locale === "gu" ? "gu-IN" : "en-US";
}

export function translate(
  locale: Locale,
  key: TranslationKey,
  vars?: Record<string, string | number>,
): string {
  const [section, field] = key.split(".") as [
    keyof TranslationDictionary,
    string,
  ];
  const dict = DICTIONARIES[locale] ?? DICTIONARIES.en;
  const sectionObj = dict[section] as Record<string, string> | undefined;
  let template = sectionObj?.[field];
  if (!template) {
    const fallbackSection = DICTIONARIES.en[section] as Record<string, string>;
    template = fallbackSection?.[field] ?? key;
  }
  if (!vars) return template;
  return Object.entries(vars).reduce(
    (acc, [k, v]) => acc.replaceAll(`{${k}}`, String(v)),
    template,
  );
}

export function mapApiErrorCode(code: string | undefined, locale: Locale): string {
  if (!code) return translate(locale, "errors.generic");
  const upper = code.toUpperCase();
  if (upper.includes("UNAUTHORIZED") || upper.includes("TOKEN")) {
    return translate(locale, "errors.unauthorized");
  }
  if (upper.includes("NOT_FOUND")) {
    return translate(locale, "errors.notFound");
  }
  if (upper.includes("DUPLICATE") || upper.includes("OVERLAP") || upper.includes("CONFLICT")) {
    return translate(locale, "errors.conflict");
  }
  if (upper.includes("INVALID") || upper.includes("VALIDATION")) {
    return translate(locale, "errors.validation");
  }
  return translate(locale, "errors.generic");
}

export type { Locale, TranslationDictionary, TranslationKey };
