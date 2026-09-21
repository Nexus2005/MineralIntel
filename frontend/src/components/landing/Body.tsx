"use client";

import { useEffect, useState } from "react";

import { apiGet } from "@/lib/api-client";
import type { MetricsResponse } from "@/lib/types";
import { LandingBands } from "./Bands";
import { LandingClose } from "./Close";
import { LandingHero } from "./Hero";
import { Showcase } from "./Showcase";
import landingCss from "./landingCss";

/** Landing composition — index.html sections, MineralIntel copy. */
export function LandingBody() {
  const [docs, setDocs] = useState<number | null>(null);
  const [authed, setAuthed] = useState(false);

  useEffect(() => {
    const style = document.createElement("style");
    style.dataset.mi = "landing";
    style.textContent = landingCss;
    document.head.appendChild(style);
    try {
      setAuthed(localStorage.getItem("mi-auth") === "analyst");
    } catch {
      setAuthed(false);
    }
    void (async () => {
      const r = await apiGet<MetricsResponse>("/api/v1/metrics");
      if (r.ok && r.data) setDocs(r.data.documents_total);
    })();
    const targets = Array.from(document.querySelectorAll(".mi-reveal"));
    const io =
      "IntersectionObserver" in window
        ? new IntersectionObserver((entries) =>
            entries.forEach((e) => {
              if (e.isIntersecting) {
                e.target.classList.add("on");
                observer?.unobserve(e.target);
              }
            }),
          )
        : null;
    const observer = io;
    if (observer) targets.forEach((t) => observer.observe(t));
    else targets.forEach((t) => t.classList.add("on"));
    return () => {
      observer?.disconnect();
      style.remove();
    };
  }, []);

  return (
    <div className="mi-landing">
      <div className="wrap">
        <LandingHero docs={docs} authed={authed} />
        <LandingBands />
        <Showcase />
        <LandingClose />
      </div>
    </div>
  );
}
