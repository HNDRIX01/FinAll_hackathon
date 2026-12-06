"use client";

import { ReviewQueue } from "@/components/ReviewQueue";
import { Shell } from "@/components/Shell";

export default function ReviewsPage() {
  return <Shell role="merchant" active="/merchant/progress" title="Records to check" intro="Confirm or correct records that need your attention.">{() => <ReviewQueue role="merchant" />}</Shell>;
}
