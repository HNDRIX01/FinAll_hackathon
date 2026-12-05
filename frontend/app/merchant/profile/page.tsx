"use client";

import Link from "next/link";
import { Shell } from "@/components/Shell";
import { Card, useApi } from "@/components/ui";
import type { Me, Wallet } from "@/lib/api";

function Profile({ me }: { me: Me }) {
  const wallet = useApi<Wallet>("/wallet/me");
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card title="My account">
        <dl className="grid grid-cols-2 gap-1 text-sm">
          <dt className="text-slate-500">Name</dt><dd>{me.merchant?.display_name}</dd>
          <dt className="text-slate-500">Reference</dt><dd className="font-mono">{me.merchant?.public_ref}</dd>
          <dt className="text-slate-500">Activity</dt><dd>{me.merchant?.sector.replaceAll("_", " ")}</dd>
          <dt className="text-slate-500">Inclusion ID</dt><dd className="font-mono">{wallet.data?.account.public_id ?? "…"}</dd>
          <dt className="text-slate-500">Sign-in</dt><dd>{me.email}</dd>
        </dl>
        <p className="mt-2 text-xs text-slate-500">Synthetic demo profile. Share your reference only with partners you choose.</p>
      </Card>
      <Card title="My records (always available to you)">
        <ul className="flex flex-col gap-1 text-sm">
          <li><Link className="text-emerald-800 underline" href="/merchant/sources">Uploads, partner connections and missing months</Link></li>
          <li><Link className="text-emerald-800 underline" href="/merchant/transactions">All my recorded transactions</Link></li>
          <li><Link className="text-emerald-800 underline" href="/merchant/reviews">Records to check and correct</Link></li>
          <li><Link className="text-emerald-800 underline" href="/merchant/report">My detailed report</Link></li>
          <li><Link className="text-emerald-800 underline" href="/merchant/passport">Snapshots, download and sharing</Link></li>
          <li><Link className="text-emerald-800 underline" href="/merchant/progress">Partner requests</Link></li>
        </ul>
      </Card>
    </div>
  );
}

export default function ProfilePage() {
  return <Shell role="merchant" active="/merchant/profile">{(me) => <Profile me={me} />}</Shell>;
}
