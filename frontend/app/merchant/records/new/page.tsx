"use client";

// Add activity (Phase 3, section 1): two clear choices, scan a document or speak about the activity. Typing it
// and partner connections stay available as secondary paths. Each choice opens its own single-purpose page.

import Link from "next/link";
import { Icon, type IconName } from "@/components/Icon";
import { Shell } from "@/components/Shell";

function Choice({ href, icon, title, detail, extra }: { href: string; icon: IconName; title: string; detail: string; extra?: string }) {
  return (
    <Link href={href} className="group flex min-h-28 items-center gap-4 rounded-[1.375rem] border border-line bg-paper p-5 no-underline transition-colors duration-150 hover:border-slate-400 sm:p-6">
      <span className="grid h-14 w-14 shrink-0 place-items-center rounded-full bg-emerald-50 text-teal-ink"><Icon name={icon} size={28} /></span>
      <span className="min-w-0 flex-1">
        <span className="block text-lg font-bold text-navy">{title}</span>
        {extra && <span lang="ar-TN" dir="rtl" className="block text-base font-semibold text-ink">{extra}</span>}
        <span className="block text-[0.9375rem] text-ink-muted">{detail}</span>
      </span>
      <Icon name="chevronRight" size={22} className="text-ink-muted group-hover:text-ink" />
    </Link>
  );
}

export default function AddActivityPage() {
  return (
    <Shell role="merchant" active="/merchant/records" back={{ href: "/merchant/records", label: "History" }}
      title="Add activity" intro="Choose how you want to add what you sold, bought or paid.">
      {() => (
        <div className="flex max-w-3xl flex-col gap-4">
          <Choice href="/merchant/voice" icon="mic" title="Speak about your activity" extra="احكي على نهارك"
            detail="Say it in Tunisian Arabic or French. You check every line before it is saved." />
          <Choice href="/merchant/records/add" icon="camera" title="Scan or upload a document"
            detail="A receipt, an invoice, a notebook page or a partner export." />
          <div className="mt-2 flex flex-col gap-1 border-t border-line pt-4 text-[0.9375rem]">
            <Link href="/merchant/records/add" className="inline-flex min-h-10 items-center gap-2 font-bold text-teal-ink"><Icon name="pencil" size={18} />Type a cash sale or expense</Link>
            <Link href="/merchant/sources" className="inline-flex min-h-10 items-center gap-2 font-bold text-teal-ink"><Icon name="truck" size={18} />Connect a delivery or supplier partner</Link>
            <Link href="/merchant/voice/review" className="inline-flex min-h-10 items-center gap-2 font-bold text-teal-ink"><Icon name="history" size={18} />Recordings waiting for your check</Link>
          </div>
        </div>
      )}
    </Shell>
  );
}
