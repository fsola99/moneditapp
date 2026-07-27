import type { Currency, Money } from "./types";

const SYMBOLS: Record<Currency, string> = { usd: "US$", ars: "$" };

/** The numeric value of a money string, or 0 when it cannot be read. */
export function toNumber(value: Money | null | undefined): number {
  if (value === null || value === undefined) return 0;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : 0;
}

/** An amount written for display, with thousands separators and a currency symbol. */
export function money(value: Money | null | undefined, currency: Currency): string {
  const amount = toNumber(value);
  const formatted = amount.toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
  return `${SYMBOLS[currency]}${formatted}`;
}

/**
 * The price of one unit, kept legible when a unit is worth very little.
 *
 * A peso is worth about US$0.00067, which two decimal places would show as US$0.00.
 */
export function unitPrice(value: Money | null | undefined, currency: Currency): string {
  const amount = toNumber(value);
  if (amount !== 0 && Math.abs(amount) < 0.01) {
    const formatted = amount.toLocaleString("en-US", { maximumSignificantDigits: 4 });
    return `${SYMBOLS[currency]}${formatted}`;
  }
  return money(value, currency);
}

/** An amount written for display with its sign always shown. */
export function signedMoney(value: Money | null | undefined, currency: Currency): string {
  const amount = toNumber(value);
  return `${amount >= 0 ? "+" : "−"}${money(Math.abs(amount).toString(), currency)}`;
}

/** A percentage written for display, or a dash when there is none to show. */
export function percent(value: Money | null | undefined, signed = false): string {
  if (value === null || value === undefined) return "—";
  const amount = toNumber(value);
  const sign = signed ? (amount >= 0 ? "+" : "−") : "";
  return `${sign}${Math.abs(amount).toFixed(2)}%`;
}

/** A quantity written without trailing zeros, so 0.50000000 reads as 0.5. */
export function quantity(value: Money): string {
  const trimmed = value.replace(/(\.\d*?)0+$/, "$1").replace(/\.$/, "");
  return trimmed === "" ? "0" : trimmed;
}

/** A month written as "March 2026". */
export function monthName(month: string): string {
  const [year, index] = month.split("-");
  const date = new Date(Number(year), Number(index) - 1, 1);
  return date.toLocaleDateString("en-US", { month: "long", year: "numeric" });
}

/** A month written as "Mar 26", for axes where space is short. */
export function shortMonth(month: string): string {
  const [year, index] = month.split("-");
  const date = new Date(Number(year), Number(index) - 1, 1);
  return date.toLocaleDateString("en-US", { month: "short", year: "2-digit" });
}

/** The month before or after `month`, as YYYY-MM. */
export function shiftMonth(month: string, by: number): string {
  const [year, index] = month.split("-").map(Number);
  const date = new Date(year, index - 1 + by, 1);
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;
}

/** The current month, as YYYY-MM. */
export function thisMonth(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}
