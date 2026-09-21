"use client";

import Link from "next/link";

import { SOURCE_LOGOS } from "@/lib/supabase";

const MODULES = [
  "Dashboard",
  "Minerals",
  "Patents",
  "Papers",
  "Trends",
  "Gaps",
] as const;

/** Pinned orbit carousel + integrations marquee, platform copy + source logos. */
export function Showcase() {
  return (
    <>
      <section className="process-showcase mi-reveal">
        <div className="ps-pin">
          <div className="ps-head">
            <h2>Every module reads the same live corpus</h2>
            <p>Nine surfaces, one evidence base — unavailable figures show as —.</p>
          </div>
          <div className="ps-grid">
            <div className="ps-copy">
              <h3>From search to brief without leaving evidence</h3>
              <p>
                Query records, trace entities, score overlaps, watch trends and generate
                grounded briefs — each step cites the records behind it.
              </p>
              <Link className="btn-blue" href="/dashboard">
                Open the platform
              </Link>
            </div>
            <div className="orbit">
              <div className="planet" />
              <svg className="ring-svg" viewBox="0 0 600 600">
                <circle cx="300" cy="300" r="265" fill="none" stroke="#eee" strokeWidth="1.5" />
                <circle cx="300" cy="300" r="190" fill="none" stroke="#eee" strokeWidth="1.5" />
              </svg>
              {MODULES.map((label, i) => (
                <div key={label} className={`sat s${i + 1}`}>
                  {label.slice(0, 2)}
                </div>
              ))}
              <div className="avatar-main">MI</div>
            </div>
          </div>
        </div>
      </section>

      <section className="intg mi-reveal">
        <p className="kicker">
          <span className="kdot" /> Sources
        </p>
        <h2>
          Ingests from the sources <span>you already cite</span>
        </h2>
        <div className="marquee">
          <div className="mtrack">
            {[...SOURCE_LOGOS, ...SOURCE_LOGOS].map((logo, i) => (
              <span key={`${logo.label}-${i}`} className="mchip">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={logo.src} alt={logo.label} title={logo.label} />
              </span>
            ))}
          </div>
        </div>
      </section>
    </>
  );
}
