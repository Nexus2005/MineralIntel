import type { Metadata } from "next";

import { LandingBody } from "@/components/landing/Body";

export const metadata: Metadata = {
  title: "MineralIntel — Critical Minerals Intelligence",
  description:
    "Evidence-backed intelligence for India's critical-minerals ecosystem. Search patents, papers and projects with full provenance.",
};

/** Public landing page — renders outside the app shell (see AppShell). */
export default function LandingRoute() {
  return <LandingBody />;
}

