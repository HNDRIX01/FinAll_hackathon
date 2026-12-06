"use client";

// Language frame for the Phase 3 flows (D47): a Français / تونسي switch and a wrapper that sets lang and dir,
// so Tunisian Arabic lays out right to left. Amounts keep left-to-right digits (see globals.css).

import type { ReactNode } from "react";
import { dirOf, langOf, t, useLocale, type Locale } from "@/lib/i18n";

export function LocaleSwitch() {
  const [locale, setLocale] = useLocale();
  return (
    <div role="group" aria-label={t(locale, "lang.label")} className="inline-flex rounded-full border border-slate-300 bg-paper p-0.5">
      {([["fr", "lang.fr"], ["ar-TN", "lang.ar"]] as [Locale, string][]).map(([l, k]) => (
        <button key={l} type="button" aria-pressed={locale === l} onClick={() => setLocale(l)} lang={langOf(l)}
          className={`min-h-10 rounded-full px-4 text-[0.9375rem] font-bold transition-colors duration-150 ${locale === l ? "bg-navy text-ivory" : "text-ink hover:bg-[#ebe7d4]"}`}>
          {t(l, k)}
        </button>
      ))}
    </div>
  );
}

export function LocaleFrame({ children }: { children: (locale: Locale) => ReactNode }) {
  const [locale] = useLocale();
  return (
    <div lang={langOf(locale)} dir={dirOf(locale)} className="flex flex-col gap-5">
      <div className="flex justify-end"><LocaleSwitch /></div>
      {children(locale)}
    </div>
  );
}
