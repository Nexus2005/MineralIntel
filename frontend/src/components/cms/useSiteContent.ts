"use client";

import { useEffect, useState } from "react";

import { fetchSections, type SiteContentMap } from "@/lib/site-content";

/**
 * CMS content hook. Returns the merged backend content (or null when the
 * backend is unreachable, in which case callers render compiled defaults).
 */
export function useSiteContent(sections: string[]) {
  const [map, setMap] = useState<SiteContentMap | null>(null);
  const key = sections.slice().sort().join("|");
  useEffect(() => {
    let cancelled = false;
    void (async () => {
      const got = await fetchSections(sections);
      if (!cancelled && got) setMap(got);
    })();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  return map;
}
