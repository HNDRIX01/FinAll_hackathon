"use client";

import { ReviewQueue } from "@/components/ReviewQueue";
import { Shell } from "@/components/Shell";

export default function ReviewsPage() {
  return <Shell role="merchant" active="/merchant/progress">{() => <ReviewQueue role="merchant" />}</Shell>;
}
