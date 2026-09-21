import type { Metadata } from "next";

import { LoginBody } from "@/components/login/Shell";

export const metadata: Metadata = {
  title: "MineralIntel — Sign in",
  description: "Sign in to open the MineralIntel platform.",
};

/** Login renders frameless (see AppShell) with the login.html theme. */
export default function LoginRoute() {
  return <LoginBody />;
}

