"use client";

import Link from "next/link";

import { PLATFORM_ICONS } from "@/lib/supabase";

/** Introw cards + honesty band + CTA + footer (platform icons, no socials). */
export function LandingClose() {
  return (
    <>
      <section className="introw mi-reveal">
        <div className="incard">
          <p className="kicker">
            <span className="kdot" /> Use cases
          </p>
          <h2>
            Built for India&apos;s <span>critical-mineral mission</span>
          </h2>
          <p>Policy teams, research labs and analysts query one corpus.</p>
          <Link className="btn-blue" href="/dashboard">
            Open dashboard
          </Link>
        </div>
        <div className="incard peach">
          <p className="kicker">
            <span className="kdot" /> Honesty rule
          </p>
          <h2>
            Missing data shows as <span>—, never a guess</span>
          </h2>
          <p>Coverage notes travel with every number, verbatim.</p>
          <Link className="btn-outline" href="/about">
            Read the policy
          </Link>
        </div>
      </section>

      <section className="testi mi-reveal">
        <div className="tcard">
          <div className="tstars">★★★★★</div>
          <p>Every brief cites its records — reviewers check the evidence.</p>
          <div className="tperson">
            <span className="tav">RA</span>
            <div>
              <b>Research Analyst</b>
              <span>Evidence review</span>
            </div>
          </div>
        </div>
        <div className="tcard">
          <div className="tstars">★★★★★</div>
          <p>Overlap flags surface duplicate risk with the method shown.</p>
          <div className="tperson">
            <span className="tav">PT</span>
            <div>
              <b>Patent Team</b>
              <span>Overlap review</span>
            </div>
          </div>
        </div>
      </section>

      <section className="cta-band mi-reveal">
        <h2>
          Open the platform <span>and query live evidence</span>
        </h2>
        <p>Dashboards, search, gaps, trends, lab and alerts — one corpus.</p>
        <div style={{ display: "flex", gap: 12, justifyContent: "center", flexWrap: "wrap" }}>
          <Link className="btn-blue" href="/login?mode=signup">
            Get demo
          </Link>
          <Link className="btn-outline" href="/login">
            Sign in
          </Link>
        </div>
      </section>

      <footer className="footer">
        <div className="fgrid2">
          <div>
            <div className="flogo">
              <span className="trimark">
                <i />
                <span className="tr">
                  <i />
                  <i />
                </span>
              </span>
              MineralIntel
            </div>
            <p className="fdesc">Evidence-backed R&amp;D intelligence.</p>
            <div className="fsoc">
              {PLATFORM_ICONS.map((icon) => (
                <Link key={icon.label} href={icon.href} title={icon.label}>
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={icon.src} alt={icon.label} />
                </Link>
              ))}
            </div>
          </div>
          <div>
            <h5>Platform</h5>
            <Link href="/dashboard">Dashboard</Link>
            <Link href="/search">Search</Link>
            <Link href="/gaps">Gaps</Link>
            <Link href="/trends">Trends</Link>
          </div>
          <div>
            <h5>Intelligence</h5>
            <Link href="/lab">Lab</Link>
            <Link href="/graph">Graph</Link>
            <Link href="/alerts">Alerts</Link>
            <Link href="/about">About</Link>
          </div>
        </div>
        <div className="fbot">
          <span>© 2026 MineralIntel · Evidence-backed R&amp;D intelligence.</span>
          <span>Unavailable figures render as —.</span>
        </div>
      </footer>
    </>
  );
}
