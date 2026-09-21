"use client";

import { useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

/** Reads ?mode=signup from the URL (Suspense-safe, no prerender bailout). */
export function useLoginMode() {
  const params = useSearchParams();
  const [mode, setMode] = useState<"signin" | "signup" | "reset">("signin");
  useEffect(() => {
    if (params.get("mode") === "signup") setMode("signup");
  }, [params]);
  return { mode, setMode };
}
