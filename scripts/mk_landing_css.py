import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "index.html"
DST = ROOT / "frontend" / "src" / "components" / "landing" / "landing.css"

text = SRC.read_text(encoding="utf-8")
m = re.search(r"<style[^>]*>(.*?)</style>", text, re.S | re.I)
css = m.group(1) if m else ""
# Scope every rule under .mi-landing so the theme cannot leak into the app.
scoped: list[str] = []
for line in css.splitlines():
    mm = re.match(r"^([^{@][^{]*)\{(.*)$", line)
    if mm and not line.startswith((" ", "\t")):
        sel, rest = mm.group(1), mm.group(2)
        parts = [p.strip() for p in sel.split(",") if p.strip() and p.strip() != "*"]
        if parts:
            scoped.append(", ".join(f".mi-landing {p}" for p in parts) + "{" + rest)
            continue
    scoped.append(line)
scoped.append("")
scoped.append("/* Reveal-on-scroll (replaces GSAP for the port). */")
scoped.append(".mi-landing .mi-reveal{opacity:0;transform:translateY(26px);")
scoped.append("transition:opacity .7s ease,transform .7s ease}")
scoped.append(".mi-landing .mi-reveal.on{opacity:1;transform:none}")
scoped.append(".mi-landing .avatars img{width:32px;height:32px;border-radius:50%;")
scoped.append("object-fit:cover;border:2px solid #fff;margin-left:-8px}")
scoped.append(".mi-landing .mchip img{width:120px;height:34px;object-fit:contain}")
scoped.append(".mi-landing .fsoc img{width:22px;height:22px;object-fit:contain;")
scoped.append("border-radius:6px}")
scoped.append(".mi-landing .cal-photo{width:100%;height:120px;object-fit:cover;")
scoped.append("border-radius:12px}")
DST.write_text("\n".join(scoped), encoding="utf-8")
print("landing.css bytes:", DST.stat().st_size)
# Browser-safe TS module: CSS inlined as an escaped string (no node:fs).
escaped = (
    "\n".join(scoped).replace("\\", "\\\\").replace("`", "\\`").replace("${", "\\${")
)
TSDST = DST.parent / "landingCss.ts"
TSDST.write_text(
    "/** index.html theme CSS, scoped under .mi-landing (generated). */\n"
    f"const landingCss = `{escaped}`;\nexport default landingCss;\n",
    encoding="utf-8",
)
print("landingCss.ts bytes:", TSDST.stat().st_size)
