"use client";

import Link from "next/link";

/** Feature band + checklist band — platform copy, same classes. */
export function LandingBands() {
  return (
    <>
      <section className="feat-band mi-reveal">
        <div className="feat-bg">SEARCH</div>
        <div className="feat-head">
          <p className="kicker">
            <span className="kdot" /> Platform
          </p>
          <h2>
            Link minerals, tech and orgs <span>automatically</span>
          </h2>
          <p>Provenance on every claim — no guesswork, no stale exports.</p>
        </div>
        <div className="feat-grid2">
          <div className="feat-card mi-reveal">
            <p className="feat-tag">Search</p>
            <h3>No guesswork</h3>
            <p>Ditch the spreadsheets and query the corpus directly.</p>
            <Link className="feat-link" href="/search">
              Search now
            </Link>
          </div>
          <div className="feat-card peach mi-reveal">
            <p className="feat-tag">Graph</p>
            <h3>Linked, not listed</h3>
            <p>Every mineral, technology and organisation resolved to one record.</p>
            <Link className="feat-link" href="/graph">
              Open graph
            </Link>
          </div>
        </div>
      </section>

      <section className="check-band mi-reveal">
        <div className="check-head">
          <p className="kicker">
            <span className="kdot" /> Why MineralIntel
          </p>
          <h2>
            Decide with evidence, <span>not exports</span>
          </h2>
        </div>
        <div className="check-grid">
          {[
            ["Live corpus", "Patents, papers, projects and reports ingest on schedule."],
            ["Linking", "Minerals, technologies and organisations extracted per record."],
            ["Gaps", "Heatmaps plus overlap scoring on measured coverage."],
            ["Provenance", "Every claim traces back to its source record."],
          ].map(([t, d]) => (
            <div key={t} className="check-item">
              <span className="ck">✓</span>
              <div>
                <b>{t}</b>
                <span>{d}</span>
              </div>
            </div>
          ))}
        </div>
      </section>
    </>
  );
}
