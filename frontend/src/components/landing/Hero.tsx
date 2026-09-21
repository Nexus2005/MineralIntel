"use client";

import Link from "next/link";

import { BRAND_IMAGES } from "@/lib/supabase";

/** Nav + hero stage — same theme as index.html, MineralIntel copy. */
export function LandingHero({ docs, authed }: { docs: number | null; authed: boolean }) {
  const primary = authed ? "/dashboard" : "/login?mode=signup";
  const secondary = authed ? "/dashboard" : "/login";
  return (
    <>
      <nav className="nav">
        <Link href="/" className="logo">
          <span className="trimark">
            <i />
            <span className="tr">
              <i />
              <i />
            </span>
          </span>
          MineralIntel
        </Link>
        <div className="nav-links">
          <Link href="/dashboard">Platform</Link>
          <Link href="/dashboard">Use cases</Link>
          <Link href="/about">Docs</Link>
          <Link href="/dashboard">Coverage</Link>
        </div>
        <div className="nav-right">
          <Link href={secondary}>Sign in</Link>
          <Link className="btn-outline" href={primary}>
            {authed ? "Open platform" : "Get demo"}
          </Link>
        </div>
      </nav>

      <header className="hero">
        <div className="hero-inner">
          <div className="paper" />
          <div className="paper2" />
          <div className="sticky">Track minerals and tech across every ingested record.</div>
          <div className="check3d">
            <b>✓</b>
          </div>
          <div className="hero-logo">
            <span className="trimark">
              <i />
              <span className="tr">
                <i />
                <i />
              </span>
            </span>
          </div>
          <h1>
            Search, link, and map <span>critical-mineral R&amp;D in one place</span>
          </h1>
          <p className="sub">
            Evidence-backed intelligence across patents, papers and projects
            {docs !== null ? ` — ${docs.toLocaleString()} records indexed` : ""}.
          </p>
          <Link className="btn-blue" href={primary}>
            Open the platform
          </Link>
          <HeroCards docs={docs} />
        </div>
      </header>
    </>
  );
}

function HeroCards({ docs }: { docs: number | null }) {
  return (
    <>
      <div className="rem-stack">
        <div className="rem-back" />
        <div className="rem-card">
          <h4>Live corpus</h4>
          <div className="rem-line" />
          <div className="meet">
            <b>Today&apos;s intake</b>
            <br />
            <small>Fresh records from connected sources</small>
            <span className="time-pill">
              {docs !== null ? `${docs.toLocaleString()} records` : "Live from corpus"}
            </span>
          </div>
        </div>
      </div>
      <div className="tasks-hero">
        <div className="front">
          <h4>Today&apos;s signals</h4>
          <div className="trow">
            <div className="t">
              <span>
                <span className="nbadge" style={{ background: "#ff5a1f" }}>
                  Li
                </span>
                New records for lithium
              </span>
              <span className="avatars">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={BRAND_IMAGES.dashboard} alt="Dashboard" />
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={BRAND_IMAGES.minerals} alt="Minerals" />
              </span>
            </div>
            <div className="bar">
              <i style={{ width: "72%" }} />
            </div>
          </div>
        </div>
      </div>
      <div className="cal-hero">
        <div className="cal-top">Research Trends</div>
        <div className="cal-main">
          <div>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={BRAND_IMAGES.heroTall} alt="Battery research" className="cal-photo" />
          </div>
          <div className="cal-list">
            <div className="cal-item">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={BRAND_IMAGES.dashboard} alt="" />
              <div>
                <b>Dashboard</b>
                <span>Global Research</span>
              </div>
            </div>
            <div className="cal-item">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={BRAND_IMAGES.minerals} alt="" />
              <div>
                <b>Minerals</b>
                <span>Catalogue</span>
              </div>
            </div>
          </div>
        </div>
      </div>
      <div className="sched-hero">
        <div className="sched-head">Gap analysis</div>
        <div className="sched-list">
          <div className="sched-row">
            <div className="sdot">Li</div>
            <div>
              <b>Lithium processing</b>
              <span>thin in corpus</span>
            </div>
          </div>
          <div className="sched-row">
            <div className="sdot" style={{ background: "#167dff" }}>
              Co
            </div>
            <div>
              <b>Cobalt refining</b>
              <span>overlap flagged</span>
            </div>
          </div>
        </div>
      </div>
      <div className="prio-hero">
        <div className="prio-row">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={BRAND_IMAGES.recycle} alt="Recycling" />
          <div>
            <b>Recycling routes</b>
            <span>opportunity map</span>
          </div>
        </div>
        <Link href="/dashboard" className="prio-cta">
          Open dashboard
        </Link>
      </div>
    </>
  );
}
