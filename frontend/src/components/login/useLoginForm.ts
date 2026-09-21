"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { supabase, supabaseConfigured } from "@/lib/supabase";

/** Auth form logic — Supabase when configured, local demo gate otherwise. */
export function useLoginForm(mode: "signin" | "signup" | "reset") {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  const valid =
    /.+@.+\..+/.test(email.trim()) &&
    (mode === "reset" || password.length >= 6) &&
    (mode !== "signup" || name.trim().length > 0);

  useEffect(() => {
    if (!supabaseConfigured || !supabase) return;
    void (async () => {
      const { data } = await supabase.auth.getSession();
      if (data.session?.user?.email) {
        try {
          localStorage.setItem("mi-auth", "analyst");
          localStorage.setItem("mi-user", data.session.user.email);
        } catch {
          /* ignore */
        }
        router.push("/dashboard");
      }
    })();
  }, [router]);

  const submit = async (setMode: (m: "signin" | "signup" | "reset") => void) => {
    setError(null);
    setInfo(null);
    if (!valid) {
      setError("Enter a valid email address and a 6+ character password.");
      return;
    }
    if (!supabaseConfigured || !supabase) {
      try {
        localStorage.setItem("mi-auth", "analyst");
        localStorage.setItem("mi-user", email.trim());
      } catch {
        /* ignore */
      }
      router.push("/dashboard");
      return;
    }
    setBusy(true);
    try {
      if (mode === "signup") {
        const { error: err } = await supabase.auth.signUp({
          email: email.trim(),
          password,
          options: { data: { full_name: name.trim() } },
        });
        if (err) throw err;
        setInfo("Account created — check your email to confirm, then sign in.");
        setMode("signin");
      } else if (mode === "reset") {
        const { error: err } = await supabase.auth.resetPasswordForEmail(email.trim(), {
          redirectTo: `${window.location.origin}/login`,
        });
        if (err) throw err;
        setInfo("Password reset email sent — check your inbox.");
      } else {
        const { error: err } = await supabase.auth.signInWithPassword({
          email: email.trim(),
          password,
        });
        if (err) throw err;
        try {
          localStorage.setItem("mi-auth", "analyst");
          localStorage.setItem("mi-user", email.trim());
        } catch {
          /* ignore */
        }
        router.push("/dashboard");
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Sign-in failed.");
    } finally {
      setBusy(false);
    }
  };

  const oauth = async (provider: "google" | "github") => {
    setError(null);
    if (!supabaseConfigured || !supabase) {
      setError("OAuth needs Supabase keys — add them to frontend/.env.local first.");
      return;
    }
    const { error: err } = await supabase.auth.signInWithOAuth({
      provider,
      options: { redirectTo: `${window.location.origin}/login` },
    });
    if (err) setError(err.message);
  };

  return {
    email, setEmail, password, setPassword, name, setName,
    busy, error, info, valid, submit, oauth,
  };
}
