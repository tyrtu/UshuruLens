/**
 * Formatting helpers.
 *
 * The back end serialises money as a fixed two-decimal **string** in KES, and timestamps as
 * ISO-8601 UTC. All helpers are deterministic (fixed locale + UTC) so rendered output and
 * tests do not depend on the machine's locale or time zone.
 */

const EM_DASH = "—";

const moneyFormatter = new Intl.NumberFormat("en-US", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const numberFormatter = new Intl.NumberFormat("en-US");

const dateFormatter = new Intl.DateTimeFormat("en-GB", {
  day: "2-digit",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

const timeFormatter = new Intl.DateTimeFormat("en-GB", {
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
  timeZone: "UTC",
});

/**
 * Format a monetary value (a decimal string or number of KES) with thousands separators
 * and the "KES" prefix, e.g. `"125000.00"` → `"KES 125,000.00"`.
 */
export function formatMoney(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === "") return EM_DASH;
  const amount = typeof value === "number" ? value : Number(value);
  if (!Number.isFinite(amount)) return EM_DASH;
  const sign = amount < 0 ? "-" : "";
  return `${sign}KES ${moneyFormatter.format(Math.abs(amount))}`;
}

/** Format an integer/count with thousands separators, e.g. `10120` → `"10,120"`. */
export function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return EM_DASH;
  return numberFormatter.format(value);
}

/** Format a percentage value, e.g. `4.8` → `"4.8%"`. */
export function formatPercent(
  value: number | null | undefined,
  fractionDigits = 1,
): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return EM_DASH;
  return `${value.toFixed(fractionDigits)}%`;
}

function toDate(value: string | number | Date | null | undefined): Date | null {
  if (value === null || value === undefined || value === "") return null;
  const date = value instanceof Date ? value : new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

/** Format an ISO timestamp as a UTC calendar date, e.g. `"2026-04-01T09:15:00Z"` → `"01 Apr 2026"`. */
export function formatDate(value: string | number | Date | null | undefined): string {
  const date = toDate(value);
  return date ? dateFormatter.format(date) : EM_DASH;
}

/** Format an ISO timestamp as a UTC date and time, e.g. `"01 Apr 2026, 09:15"`. */
export function formatDateTime(value: string | number | Date | null | undefined): string {
  const date = toDate(value);
  return date ? `${dateFormatter.format(date)}, ${timeFormatter.format(date)}` : EM_DASH;
}

/** Turn a SCREAMING_SNAKE_CASE enum value into a human label, e.g. `"IN_REVIEW"` → `"In review"`. */
export function humanize(value: string | null | undefined): string {
  if (!value) return EM_DASH;
  const spaced = value.replace(/_/g, " ").toLowerCase();
  return spaced.charAt(0).toUpperCase() + spaced.slice(1);
}

/**
 * Payment channels keep the source system's spelling, e.g. `"MobileMoney"`. This maps the
 * few that need it to a presentable label; unknown values pass through unchanged.
 */
const PAYMENT_CHANNEL_LABELS: Record<string, string> = {
  MobileMoney: "Mobile money",
};

/** Present a payment-channel value for display, e.g. `"MobileMoney"` → `"Mobile money"`. */
export function channelLabel(value: string | null | undefined): string {
  if (!value) return EM_DASH;
  return PAYMENT_CHANNEL_LABELS[value] ?? value;
}

/**
 * Human-readable label for an audit action code, e.g. `"review.note_added"` →
 * `"Review · Note added"`. The stored code is unchanged; only the display is affected.
 */
export function auditActionLabel(action: string): string {
  return action
    .split(".")
    .filter(Boolean)
    .map((part) => humanize(part))
    .join(" · ");
}
