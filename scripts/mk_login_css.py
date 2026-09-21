import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
text = (ROOT / "login.html").read_text(encoding="utf-8")
m = re.search(r"<style[^>]*>(.*?)</style>", text, re.S | re.I)
css = m.group(1) if m else ""
scoped: list[str] = []
for line in css.splitlines():
    mm = re.match(r"^([^{@][^{]*)\{(.*)$", line)
    if mm and not line.startswith((" ", "\t")):
        sel, rest = mm.group(1), mm.group(2)
        parts = [p.strip() for p in sel.split(",") if p.strip() and p.strip() != "*"]
        if parts:
            scoped.append(", ".join(f".mi-login {p}" for p in parts) + "{" + rest)
            continue
    scoped.append(line)
DST = ROOT / "frontend" / "src" / "components" / "login" / "login.css"
DST.parent.mkdir(parents=True, exist_ok=True)
DST.write_text("\n".join(scoped), encoding="utf-8")
print("login.css bytes:", DST.stat().st_size)
# Browser-safe TS module: CSS inlined as an escaped string (no node:fs).
escaped = (
    "\n".join(scoped).replace("\\", "\\\\").replace("`", "\\`").replace("${", "\\${")
)
TSDST = DST.parent / "loginCss.ts"
TSDST.write_text(
    "/** login.html theme CSS, scoped under .mi-login (generated). */\n"
    f"const loginCss = `{escaped}`;\nexport default loginCss;\n",
    encoding="utf-8",
)
print("loginCss.ts bytes:", TSDST.stat().st_size)

inl = [s for s in re.findall(r"<script(?![^>]*src=)[^>]*>(.*?)</script>", text, re.S | re.I) if s.strip()]
ripple = next((s for s in inl if "gl_FragColor" in s), "")
RDST = ROOT / "frontend" / "src" / "components" / "login" / "ripple.ts"
escaped = (
    ripple.replace("\\", "\\\\").replace("`", "\\`").replace("${", "\\${")
)
RDST.write_text(
    "/** login.html WebGL water-ripple engine (runs against #mi-water). */\n"
    f"export const loginRippleJs = `{escaped}`;\n",
    encoding="utf-8",
)
print("ripple bytes:", RDST.stat().st_size)
