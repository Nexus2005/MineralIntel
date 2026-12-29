"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { currentSession, startSession, verifyCredentials } from "@/lib/auth";

/** Sign-in logic — single local admin/user store, straight to /dashboard. */
export function useLoginForm() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const valid = /.+@.+\..+/.test(email.trim()) && password.length > 0;

  useEffect(() => {
    if (currentSession()) router.push("/dashboard");
  }, [router]);

  const submit = async () => {
    setError(null);
    if (!valid) {
      setError("Enter your email address and password.");
      return;
    }
    setBusy(true);
    try {
      const user = await verifyCredentials(email, password);
      if (!user) {
        setError("Invalid email or password.");
        return;
      }
      startSession(user);
      router.push("/dashboard");
    } finally {
      setBusy(false);
    }
  };

  return { email, setEmail, password, setPassword, busy, error, valid, submit };
}
