"use client";

import { useState } from "react";

import { useSiteContent } from "@/components/cms/useSiteContent";
import { textOf } from "@/lib/site-content";
import { useLoginForm } from "./useLoginForm";

/**
 * Right form card — exact replica of login.html's sign-in view
 * (same classes, same copy). Email + password only; every text is a
 * CMS slot (login.form), editable from /admin.
 */
export function LoginForm() {
  const f = useLoginForm();
  const cms = useSiteContent(["login.form"]);
  const t = (key: string, fallback: string) =>
    textOf(cms, "login.form", key, fallback);
  const [showPw, setShowPw] = useState(false);
  return (
    <div className="form-col">
      <section id="v-signin">
        <h2 style={{ textAlign: "left" }}>
          {t("signin_title", "Welcome back")}
        </h2>
        <p
          className="sub"
          style={{ textAlign: "left" }}
          dangerouslySetInnerHTML={{
            __html: t(
              "signin_sub_html",
              "Easily manage your mineral intelligence<br>all in one dashboard.",
            ),
          }}
        />
        <hr className="rule" />
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void f.submit();
          }}
        >
          <label className="f">
            {t("email_label", "Email address")}
            <input
              type="email"
              value={f.email}
              onChange={(e) => f.setEmail(e.target.value)}
              placeholder={t("email_ph", "Your email address")}
              autoComplete="email"
            />
          </label>
          <label className="f">
            {t("password_label", "Password")}
            <span className="pw-wrap">
              <input
                type={showPw ? "text" : "password"}
                value={f.password}
                onChange={(e) => f.setPassword(e.target.value)}
                placeholder={t("password_ph", "Enter your password")}
                autoComplete="current-password"
              />
              <button type="button" onClick={() => setShowPw((v) => !v)}>
                👁
              </button>
            </span>
          </label>
          {f.error && <p className="err">{f.error}</p>}
          <button type="submit" className="signbtn" disabled={!f.valid || f.busy}>
            {f.busy ? "Signing in…" : t("signin_button", "Sign in")}
          </button>
        </form>
        <p
          className="legal"
          dangerouslySetInnerHTML={{
            __html: t(
              "legal_html",
              "By continuing, you agree to our <span>Terms</span> and <span>Privacy Policy</span>.",
            ),
          }}
        />
      </section>
    </div>
  );
}
