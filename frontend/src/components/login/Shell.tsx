"use client";

import Link from "next/link";
import { Suspense, useEffect, useRef } from "react";

import loginCss from "./loginCss";
import { loginRippleJs } from "./ripple";
import { LoginForm } from "./Form";
import { useLoginMode } from "./useLoginMode";
import { LoginWaterPanel } from "./WaterPanel";

function LoginInner() {
  const { mode, setMode } = useLoginMode();
  const ran = useRef(false);

  useEffect(() => {
    const style = document.createElement("style");
    style.dataset.mi = "login";
    style.textContent = loginCss;
    document.head.appendChild(style);
    if (!ran.current) {
      ran.current = true;
      try {
        const js = loginRippleJs
          .split("getElementById('water')").join("getElementById('mi-water')")
          .split('getElementById("water")').join('getElementById("mi-water")')
          .split("getElementById('waterHost')").join("getElementById('mi-waterHost')")
          .split('getElementById("waterHost")').join('getElementById("mi-waterHost")');
        // eslint-disable-next-line @typescript-eslint/no-implied-eval
        new Function(js)();
      } catch {
        /* canvas unavailable — static panel remains */
      }
    }
    return () => {
      style.remove();
    };
  }, []);

  return (
    <div className="mi-login">
      <div className="login-wrap">
        <LoginWaterPanel />
        <LoginForm mode={mode} setMode={setMode} />
      </div>
      <p className="fine" style={{ textAlign: "center", marginTop: 16 }}>
        <Link href="/">Back to site</Link>
      </p>
    </div>
  );
}

export function LoginBody() {
  return (
    <Suspense fallback={<div className="mi-login">Loading…</div>}>
      <LoginInner />
    </Suspense>
  );
}
