"use client";

import * as React from "react";
import { I18nContext, type I18nContextValue } from "@/providers/i18n-provider";

export function useI18n(): I18nContextValue {
  const ctx = React.useContext(I18nContext);
  if (!ctx) {
    throw new Error("useI18n must be used within an I18nProvider");
  }
  return ctx;
}
