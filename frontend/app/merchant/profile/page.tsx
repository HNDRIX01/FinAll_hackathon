"use client";

// My account: who you are in the demo, your Inclusion ID and reference, every secondary page about your own
// records (progress, rewards, report, connections, detailed records), and sign out.

import { useRouter } from "next/navigation";
import { Icon } from "@/components/Icon";
import { RecordsList } from "@/components/Records";
import { Shell } from "@/components/Shell";
import { Button, Section, useApi } from "@/components/ui";
import { clearSession, type Me, type Wallet } from "@/lib/api";
import { displayName } from "@/lib/format";

function Profile({ me }: { me: Me }) {
  const router = useRouter();
  const wallet = useApi<Wallet>("/wallet/me");
  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12 lg:gap-8">
      <Section title="My account" className="min-w-0 lg:col-span-5">
        <dl className="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-paper text-[0.9375rem]">
          {[
            ["Name", displayName(me.merchant?.display_name ?? me.display_name)],
            ["Inclusion ID", wallet.data?.account.public_id ?? "…"],
            ["Reference for partners", me.merchant?.public_ref ?? "n/a"],
            ["Activity", me.merchant?.sector.replaceAll("_", " ") ?? "n/a"],
            ["Sign-in", me.email],
          ].map(([k, v]) => (
            <div key={k} className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-0.5 px-4 py-3">
              <dt className="text-ink-muted">{k}</dt><dd className="amount min-w-0 break-all font-bold text-ink">{v}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-2 text-sm text-ink-muted">Synthetic demo profile. Give your reference only to partners you choose.</p>
        <Button variant="secondary" className="mt-4" onClick={() => { clearSession(); router.replace("/"); }}><Icon name="logout" size={18} />Sign out</Button>
      </Section>
      <Section title="My records (always available to you)" className="min-w-0 lg:col-span-7">
        <RecordsList only={["progress", "rewards", "reviews", "sources", "report", "passport", "detailed"]} />
      </Section>
    </div>
  );
}

export default function ProfilePage() {
  return <Shell role="merchant" active="/merchant/profile" title="My account" intro="Your details, and every page about your records.">{(me) => <Profile me={me} />}</Shell>;
}
