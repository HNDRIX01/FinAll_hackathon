// Formatting helpers. Money arrives as integer millimes (1 TND = 1000 millimes).

export function tnd(millimes: number | null | undefined, opts: { decimals?: boolean } = {}): string {
  if (millimes === null || millimes === undefined) return "n/a";
  const sign = millimes < 0 ? "-" : "";
  const abs = Math.abs(millimes);
  const dinars = Math.floor(abs / 1000);
  const rest = abs % 1000;
  const grouped = dinars.toString().replace(/\B(?=(\d{3})+(?!\d))/g, " ");
  return opts.decimals === false ? `${sign}${grouped} TND` : `${sign}${grouped},${rest.toString().padStart(3, "0")} TND`;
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
  EXCLUDED: "Excluded pending review",
  unknown: "Unknown",
};

export const DIMENSION_LABELS: Record<string, string> = {
  capacity: "Financial capacity (35%)",
  reliability: "Commercial payment reliability (25%)",
  sustainability: "Income sustainability (20%)",
  continuity: "Business continuity (20%)",
};
