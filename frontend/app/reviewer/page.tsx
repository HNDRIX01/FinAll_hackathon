"use client";

import { ReviewQueue } from "@/components/ReviewQueue";
import { Shell } from "@/components/Shell";

export default function ReviewerPage() {
  return <Shell role="reviewer" active="/reviewer" title="Review queue" intro="Evidence flags across all users, with every decision recorded.">{() => <ReviewQueue role="reviewer" />}</Shell>;
}
