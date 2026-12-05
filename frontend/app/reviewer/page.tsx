"use client";

import { ReviewQueue } from "@/components/ReviewQueue";
import { Shell } from "@/components/Shell";

export default function ReviewerPage() {
  return <Shell role="reviewer" active="/reviewer">{() => <ReviewQueue role="reviewer" />}</Shell>;
}
