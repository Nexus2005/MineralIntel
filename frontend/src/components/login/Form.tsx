"use client";

import Link from "next/link";

import { supabaseConfigured } from "@/lib/supabase";
import { useLoginForm } from "./useLoginForm";

/** Right form card — email/password + OAuth, Supabase or demo fallback. */
export function LoginForm({ mode, setMode }: {
  mode: "signin" | "signup" | "reset";
  setMode: (m: "signin" | "signup" | "reset") => void;
}) {
  const f = useLoginForm(mode);
  const showPwId = "mi-pw";
  return (
    <div className="form-col">
      <h2>{mode === "signup" ? "Create account" : mode === "reset" ? "Reset password" : "Welcome back"}</h2>
      <p className="sub">
        {mode === "signup"
          ? "Join MineralIntel to query live evidence."
          : mode === "reset"
            ? "We will email you a reset link."
            : "Sign in to open the Global Research Dashboard."}
      </p>
      <div className="soc">
        <button type="button" onClick={() => void f.oauth("google")}>
          <span className="meta-mark">G</span> Google
        </button>
        <button type="button" onClick={() => void f.oauth("github")}>
          <span className="meta-mark">#</span> GitHub
        </button>
      </div>
      <div className="or">or continue with email</div>
      <form onSubmit={(e) => { e.preventDefault(); void f.submit(setMode); }}>
        {mode === "signup" && (
          <label className="f">
            Full name
            <input value={f.name} onChange={(e) => f.setName(e.target.value)} placeholder="A. Analyst" autoComplete="name" />
          </label>
        )}
        <label className="f">
          Email
          <input type="email" value={f.email} onChange={(e) => f.setEmail(e.target.value)} placeholder="analyst@mineralintel.in" autoComplete="email" />
        </label>
        {mode !== "reset" && (
          <label className="f" htmlFor={showPwId}>
            Password
            <span className="pw-wrap">
              <input
                id={showPwId}
                type="password"
                value={f.password}
                onChange={(e) => f.setPassword(e.target.value)}
                placeholder="Minimum 6 characters"
                autoComplete={mode === "signup" ? "new-password" : "current-password"}
              />
            </span>
          </label>
        )}
        {f.error && <p className="err">{f.error}</p>}
        {f.info && <p className="ok">{f.info}</p>}
        {!supabaseConfigured && (
          <p className="demo-note">Demo build — Supabase keys not set, sign-in stays local.</p>
        )}
        <button type="submit" className="cta" disabled={!f.valid || f.busy}>
          {f.busy ? "Please wait…" : mode === "signup" ? "Create account" : mode === "reset" ? "Send reset link" : "Sign in"}
        </button>
      </form>
      <div className="switch">
        {mode === "signin" ? (
          <>
            <span>
              New here?{" "}
              <button type="button" className="link" onClick={() => setMode("signup")}>
                Create account
              </button>
            </span>
            <button type="button" className="link" onClick={() => setMode("reset")}>
              Forgot password?
            </button>
          </>
        ) : (
          <button type="button" className="link" onClick={() => setMode("signin")}>
            Back to sign in
          </button>
        )}
      </div>
      <p className="fine">
        <Link href="/">Back to site</Link>
      </p>
    </div>
  );
}
