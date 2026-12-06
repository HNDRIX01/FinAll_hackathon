// Formatting helpers. Money arrives as integer millimes (1 DT = 1000 millimes).
// The UI is English, so amounts use English separators ("1,234.500 DT"). The earlier French-style
// "181,000 TND" read as one hundred eighty-one thousand to English readers.

export const CURRENCY = "DT";

function group(n: number): string {
  return n.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
}

/** Full amount with the three millime decimals (detailed views, tables). */
export function tnd(millimes: number | null | undefined, opts: { decimals?: boolean } = {}): string {
  if (millimes === null || millimes === undefined) return "n/a";
  const sign = millimes < 0 ? "−" : "";
  const abs = Math.abs(millimes);
  const dinars = Math.floor(abs / 1000);
  const rest = abs % 1000;
  return opts.decimals === false ? `${sign}${group(dinars)} ${CURRENCY}` : `${sign}${group(dinars)}.${rest.toString().padStart(3, "0")} ${CURRENCY}`;
}

/** Everyday amount: drops ".000" for whole dinars ("25 DT", "12.500 DT"). */
export function money(millimes: number | null | undefined): string {
  if (millimes === null || millimes === undefined) return "n/a";
  return millimes % 1000 === 0 ? tnd(millimes, { decimals: false }) : tnd(millimes);
}

/** Parts for display typography: whole dinars, optional millimes, currency. */
export function amountParts(millimes: number): { sign: string; whole: string; millimes: string | null; currency: string } {
  const abs = Math.abs(millimes);
  const rest = abs % 1000;
  return { sign: millimes < 0 ? "−" : "", whole: group(Math.floor(abs / 1000)), millimes: rest ? rest.toString().padStart(3, "0") : null, currency: CURRENCY };
}

/** Parse a typed DT amount ("25", "12.5", "12,5") into millimes; null when not a positive amount. */
export function parseDt(v: string): number | null {
  const n = Number(v.trim().replace(",", "."));
  if (!v.trim() || !Number.isFinite(n) || n <= 0) return null;
  return Math.round(n * 1000);
}

const DATE = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

/** "2026-12-05" -> "5 Dec 2026" (dates from the API are calendar dates; formatted in UTC so they never shift). */
export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(`${iso.slice(0, 10)}T00:00:00Z`);
  return Number.isNaN(d.getTime()) ? iso : DATE.format(d);
}

/** Strip the "(SYNTHETIC …)" suffix from seeded names for display; the shell labels the whole app simulated. */
export function displayName(name: string): string {
  return name.split(" (SYNTHETIC")[0].split(" (synthetic")[0];
}

export function tndShort(millimes: number): number {
  return Math.round(millimes / 1000);
}

export function pct(v: number | null | undefined, digits = 1): string {
  return v === null || v === undefined ? "n/a" : `${v.toFixed(digits)}%`;
}

export const STATUS_LABELS: Record<string, string> = {
  complete: "Complete assessment",
  no_data: "Not enough evidence (empty passport)",
  insufficient_information: "Insufficient information for full assessment",
  partial_low_verification: "Partial: low verified coverage",
  partial_unresolved_flags: "Partial: unresolved material flags",
  seasonal_profile_unsupported: "Seasonal profile: descriptive only",
};

export const TIER_LABELS: Record<string, string> = {
  APP_SETTLED: "App settled (simulated) · 100",
  PARTNER_AUTHENTICATED: "Partner connector (simulated) · 95",
  STAMPED_CHECKED_REVIEWED: "Stamped, checked, reviewed · 90",
  UPLOADED_PARTNER_EXPORT: "Uploaded partner export · 75",
  ORDINARY_DOCUMENT: "Ordinary document · 70",
  HANDWRITTEN_LEDGER_REVIEWED: "Handwritten ledger · 45",
  MANUAL_SELF_REPORTED: "Self-reported · 30",
  VOICE_SELF_REPORTED: "Voice, self-reported · 30",
  EXCLUDED: "Excluded pending review",
  unknown: "Unknown",
};

export const DIMENSION_LABELS: Record<string, string> = {
  capacity: "Financial capacity (35%)",
  reliability: "Commercial payment reliability (25%)",
  sustainability: "Income sustainability (20%)",
  continuity: "Business continuity (20%)",
};
