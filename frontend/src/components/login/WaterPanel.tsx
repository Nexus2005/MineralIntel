/** Left water panel — same copy/theme as login.html, canvas id remapped. */
export function LoginWaterPanel() {
  return (
    <div className="water-col" id="mi-waterHost">
      <canvas id="mi-water" />
      <div className="water-inner">
        <span className="eyebrow">MineralIntel · Critical Minerals</span>
        <h1>
          Critical Minerals <span>for a Stronger India</span>
        </h1>
        <p>Evidence-backed intelligence across patents, papers and projects.</p>
      </div>
      <div className="pop pop1">
        <b>Patents</b>
        <small>linked to minerals</small>
      </div>
      <div className="pop pop2">
        <b>Papers</b>
        <small>with provenance</small>
      </div>
      <div className="pop pop3">
        <b>Gaps</b>
        <small>surfaced honestly</small>
      </div>
      <div className="hint">Move your cursor — the water responds</div>
    </div>
  );
}
