"use client";

import { Languages } from "lucide-react";
import { useI18n } from "@/hooks/use-i18n";
import type { Locale } from "@/i18n";

export function LanguageSelector({ className = "" }: { className?: string }) {
  const { locale, setLocale, t } = useI18n();

  return (
    <div
      className={`inline-flex items-center gap-1.5 rounded-full border border-border-default bg-bg-ivory px-2.5 py-1 ${className}`}
    >
      <Languages className="h-3.5 w-3.5 text-text-secondary" aria-hidden="true" />
      <label htmlFor="navbar-language-select" className="sr-only">
        {t("nav.languageLabel")}
      </label>
      <select
        id="navbar-language-select"
        aria-label={t("nav.languageLabel")}
        value={locale}
        onChange={(e) => setLocale(e.target.value as Locale, true)}
        className="cursor-pointer bg-transparent text-caption font-medium text-text-primary focus:outline-none"
      >
        <option value="en">English</option>
        <option value="gu">ગુજરાતી</option>
      </select>
    </div>
  );
}
