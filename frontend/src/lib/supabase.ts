import { createClient } from "@supabase/supabase-js";

/**
 * Supabase browser client for MineralIntel auth.
 *
 * Configure in frontend/.env.local (never commit real keys):
 *   NEXT_PUBLIC_SUPABASE_URL=https://<ref>.supabase.co
 *   NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=<publishable key>
 * When either is missing the client is null and the login page falls back
 * to the local demo gate, so the app keeps working offline.
 */

const url = process.env.NEXT_PUBLIC_SUPABASE_URL ?? "";
const publishableKey = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY ?? "";

export const supabaseConfigured = url.length > 0 && publishableKey.length > 0;

export const supabase = supabaseConfigured
  ? createClient(url, publishableKey)
  : null;

/** Brand image catalogue: local /brand/* copies of the repo icon set. */
export const BRAND_IMAGES = {
  heroTall: "/brand/battery.jpg",
  heroWide: "/brand/explore.jpg",
  dashboard: "/brand/dashboard.jpg",
  minerals: "/brand/minerals.jpg",
  extract: "/brand/extract.jpg",
  recycle: "/brand/recycle.jpg",
} as const;

/** Source-logo catalogue for the integrations marquee (repo icon set). */
export const SOURCE_LOGOS = [
  { src: "/brand/google-patents.png", label: "Google Patents" },
  { src: "/brand/google-scholar.jpg", label: "Google Scholar" },
  { src: "/brand/lens.png", label: "Lens.org" },
  { src: "/brand/pubmed.webp", label: "PubMed" },
  { src: "/brand/openalex.png", label: "OpenAlex" },
  { src: "/brand/derwent.jpg", label: "Derwent Innovation" },
  { src: "/brand/cordis.jpg", label: "CORDIS" },
  { src: "/brand/shodhganga.jpg", label: "Shodhganga" },
  { src: "/brand/csir.jpg", label: "CSIR-NML" },
  { src: "/brand/ibm.jpg", label: "IBM" },
] as const;

/** Platform tile icons replacing the social row on the landing footer. */
export const PLATFORM_ICONS = [
  { src: "/brand/datasearch.png", label: "Search", href: "/search" },
  { src: "/brand/miningtech.png", label: "Gaps", href: "/gaps" },
  { src: "/brand/mining.png", label: "Trends", href: "/trends" },
  { src: "/brand/mintech.png", label: "Lab", href: "/lab" },
  { src: "/brand/lexisnexis.png", label: "Graph", href: "/graph" },
] as const;
