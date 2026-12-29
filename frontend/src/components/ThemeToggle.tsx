"use client";

import { useEffect, useState } from "react";

const STORAGE_KEY = "mi-theme";

type Theme = "dark" | "light";

/**
 * Dark/light switch for the whole app.
 *
 * The initial theme is applied before first paint by the boot script in
 * layout.tsx; this control reads that attribute back instead of assuming, so
 * the label can never disagree with the page it is sitting on.
 */
export function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>("light");

  useEffect(() => {
    const applied = document.documentElement.getAttribute("data-theme");
    setTheme(applied === "light" ? "light" : "dark");
  }, []);

  function toggle() {
    const next: Theme = theme === "light" ? "dark" : "light";
    setTheme(next);
    document.documentElement.setAttribute("data-theme", next);
    try {
      localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // Private mode: the theme still applies for this session.
    }
  }

  const nextLabel = theme === "light" ? "dark" : "light";

  return (
    <button
      type="button"
      onClick={toggle}
      className="chip shrink-0"
      aria-label={`Switch to ${nextLabel} theme`}
      title={`Switch to ${nextLabel} theme`}
    >
      <span aria-hidden="true">{theme === "light" ? "☀" : "☾"}</span>
      <span className="hidden sm:inline">{theme === "light" ? "Light" : "Dark"}</span>
    </button>
  );
}
