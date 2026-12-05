import * as React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { LanguageSelector } from "@/components/ui/language-selector";
import { useI18n } from "@/hooks/use-i18n";
import { DICTIONARIES, getIntlLocale, mapApiErrorCode, translate } from "@/i18n";
import { formatCompactDate, formatMinorCurrency } from "@/lib/format";
import { I18nProvider } from "@/providers/i18n-provider";

function flattenKeys(obj: Record<string, unknown>, prefix = ""): string[] {
  return Object.entries(obj).flatMap(([k, v]) => {
    const path = prefix ? `${prefix}.${k}` : k;
    if (v && typeof v === "object" && !Array.isArray(v)) {
      return flattenKeys(v as Record<string, unknown>, path);
    }
    return [path];
  });
}

function SampleFormWithLanguageSwitcher() {
  const { t, locale, intlLocale } = useI18n();
  const [draftNote, setDraftNote] = React.useState("");
  return (
    <div>
      <LanguageSelector />
      <h1>{t("nav.overview")}</h1>
      <p data-testid="locale-code">{locale}</p>
      <p data-testid="inr-value">
        {formatMinorCurrency(125050, "INR", 2, intlLocale)}
      </p>
      <p data-testid="date-value">
        {formatCompactDate("2026-12-05T00:00:00Z", intlLocale)}
      </p>
      <input
        aria-label="Unsaved note"
        value={draftNote}
        onChange={(e) => setDraftNote(e.target.value)}
      />
    </div>
  );
}

describe("English + Gujarati i18n", () => {
  it("has 100% key parity and non-empty translations between en and gu", () => {
    const enKeys = flattenKeys(DICTIONARIES.en as unknown as Record<string, unknown>);
    const guKeys = flattenKeys(DICTIONARIES.gu as unknown as Record<string, unknown>);
    expect(guKeys).toEqual(enKeys);

    for (const key of enKeys) {
      const enVal = translate("en", key as never);
      const guVal = translate("gu", key as never);
      expect(enVal.trim().length).toBeGreaterThan(0);
      expect(guVal.trim().length).toBeGreaterThan(0);
    }
  });

  it("maps API error codes separately from translated display messages", () => {
    expect(mapApiErrorCode("BUDGET_NOT_FOUND", "en")).toBe(
      DICTIONARIES.en.errors.notFound,
    );
    expect(mapApiErrorCode("BUDGET_NOT_FOUND", "gu")).toBe(
      DICTIONARIES.gu.errors.notFound,
    );
  });

  it("switches language in-place without losing unsaved form data and formats INR", () => {
    render(
      <I18nProvider>
        <SampleFormWithLanguageSwitcher />
      </I18nProvider>,
    );

    const input = screen.getByLabelText("Unsaved note") as HTMLInputElement;
    fireEvent.change(input, { target: { value: "Unsaved draft 123" } });

    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Overview");

    const select = screen.getByLabelText("Language") as HTMLSelectElement;
    fireEvent.change(select, { target: { value: "gu" } });

    expect(screen.getByTestId("locale-code")).toHaveTextContent("gu");
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("સારાંશ");
    expect(input.value).toBe("Unsaved draft 123");
    expect(screen.getByTestId("inr-value").textContent).toContain("₹");
    expect(getIntlLocale("gu")).toBe("gu-IN");
  });
});
