export default function AboutPage() {
  return (
    <div className="flex max-w-3xl flex-col gap-5">
      <div>
        <h1 className="display-xl">About MineralIntel</h1>
        <p className="mt-1.5 text-[13px] leading-relaxed muted">
          Indian Critical Mineral R&amp;D Intelligence — connecting knowledge for
          critical minerals. Every figure on this platform is a live read from the
          indexed corpus; unavailable figures render as an em-dash rather than an
          invented zero.
        </p>
      </div>
      <section className="card p-5">
        <h2 className="section-label">What the numbers mean</h2>
        <ul className="mt-3 flex flex-col gap-2 text-[12.5px] leading-relaxed muted">
          <li>Record counts are indexed documents, not national statistics.</li>
          <li>A gap says the corpus is thin, never that no research exists.</li>
          <li>An overlap is a ranked similarity to review, not a duplicate verdict.</li>
          <li>Map bubbles count author affiliations as recorded upstream.</li>
        </ul>
      </section>
      <section className="card p-5">
        <h2 className="section-label">Coverage caveats travel with the numbers</h2>
        <p className="mt-3 text-[12.5px] leading-relaxed muted">
          Each analysis surface renders the backend&apos;s own coverage notes
          verbatim, so a stated limitation is never separated from the number it
          qualifies.
        </p>
      </section>
    </div>
  );
}
