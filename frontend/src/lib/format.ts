export function formatCurrency(
  amount: number,
  currency = "USD",
  locale = "en-US",
): string {
  return new Intl.NumberFormat(locale, {
    style: "currency",
    currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(amount);
}

/**
 * Format an integer minor-unit amount for display without performing
 * financial arithmetic in JavaScript.
 */
export function formatMinorCurrency(
  amountMinor: number,
  currency = "USD",
  exponent = 2,
  locale = "en-US",
): string {
  const divisor = 10 ** exponent;
  return new Intl.NumberFormat(locale, {
    style: "currency",
    currency,
    minimumFractionDigits: exponent,
    maximumFractionDigits: exponent,
  }).format(amountMinor / divisor);
}

export function minorToDisplayNumber(amountMinor: number, exponent = 2): number {
  return amountMinor / 10 ** exponent;
}

export function formatCompactDate(isoDate: string, locale = "en-US"): string {
  const parsed = new Date(isoDate);
  if (Number.isNaN(parsed.getTime())) return isoDate;
  return new Intl.DateTimeFormat(locale, {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(parsed);
}

export function formatNumber(value: number, locale = "en-US"): string {
  return new Intl.NumberFormat(locale).format(value);
}
