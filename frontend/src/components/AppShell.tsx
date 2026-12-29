"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

import { ThemeToggle } from "./ThemeToggle";
import { BrandMark, NAV_ICONS, SidebarNav, SidebarTagline } from "./shell-parts";

/**
 * Application shell — left sidebar + top search bar, exactly the mockup frame.
 * The public landing (/) and login (/login) render without the frame.
 */

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [query, setQuery] = useState("");

  useEffect(() => {
    if (pathname !== "/" && pathname !== "/login") {
      let authed = false;
      let role = "user";
      try {
        authed = localStorage.getItem("mi-auth") === "analyst";
        role = localStorage.getItem("mi-role") ?? "user";
      } catch {
        authed = false;
      }
      if (!authed) {
        router.replace("/login");
      } else if (pathname.startsWith("/admin") && role !== "admin") {
        router.replace("/dashboard");
      }
    }
  }, [pathname, router]);

  // Landing + login render without the shell frame.
  if (pathname === "/" || pathname === "/login") return <>{children}</>;

  const isActive = (href: string) =>
    pathname === href || pathname.startsWith(`${href}/`);

  const submitSearch = (event: React.FormEvent) => {
    event.preventDefault();
    const q = query.trim();
    router.push(q ? `/search?q=${encodeURIComponent(q)}` : "/search");
  };

  const logout = () => {
    try {
        localStorage.removeItem("mi-auth");
        localStorage.removeItem("mi-user");
        localStorage.removeItem("mi-role");
      } catch {
      /* storage unavailable — still route to login */
    }
    router.push("/login");
  };

  return (
    <div className="flex min-h-screen">
      <aside
        className="sticky top-0 hidden h-screen w-[228px] shrink-0 flex-col border-r md:flex"
        style={{ background: "var(--sidebar-bg)", borderColor: "var(--line-soft)" }}
      >
        <BrandMark />
        <SidebarNav />
        <SidebarTagline />
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header
          className="sticky top-0 z-30 border-b"
          style={{ background: "var(--topbar-bg)", borderColor: "var(--line-soft)" }}
        >
          <div className="mx-auto flex max-w-[1400px] items-center gap-3 px-4 py-3 lg:px-8">
            <span className="md:hidden">
              <BrandMark compact />
            </span>
            <form onSubmit={submitSearch} className="flex min-w-0 flex-1 items-center gap-2">
              <div className="relative min-w-0 max-w-[640px] flex-1">
                <svg
                  viewBox="0 0 24 24"
                  className="pointer-events-none absolute left-3.5 top-1/2 h-[16px] w-[16px] -translate-y-1/2 muted2"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  aria-hidden="true"
                >
                  <circle cx="11" cy="11" r="6" />
                  <path d="m20 20-3.8-3.8" />
                </svg>
                <input
                  className="input !rounded-full !pl-10"
                  placeholder="Search minerals, technologies, patents, papers, organisations, projects..."
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  aria-label="Global search"
                />
              </div>
              <button type="submit" className="btn-primary hidden sm:block">
                Search
              </button>
            </form>

            <div className="ml-auto flex shrink-0 items-center gap-1.5 sm:gap-3">
              <Link
                href="/about"
                className="hidden items-center gap-1.5 text-[13px] font-medium muted lg:flex"
              >
                <svg viewBox="0 0 24 24" className="h-[17px] w-[17px]" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true">
                  <circle cx="12" cy="12" r="9" />
                  <path d="M9.5 9.3a2.5 2.5 0 1 1 3.4 2.4c-.8.3-.9 1-.9 1.8m0 2.7v.1" />
                </svg>
                Help
              </Link>
              <Link
                href="/alerts"
                className="relative rounded-full p-2 muted hover:bg-[var(--accent-soft)]"
                aria-label="Notifications"
              >
                <svg viewBox="0 0 24 24" className="h-[19px] w-[19px]" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true">
                  <path d="M6 16v-5a6 6 0 0 1 12 0v5l1.5 2.5h-15L6 16ZM10 21a2 2 0 0 0 4 0" />
                </svg>
                <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-[var(--red)]" />
              </Link>
              <ThemeToggle />
              <button
                type="button"
                onClick={logout}
                className="flex items-center gap-1.5 rounded-full py-1 pl-1 pr-1.5 text-[13px] font-semibold sm:pr-2.5"
                title="Sign out"
              >
                <span className="flex h-8 w-8 items-center justify-center rounded-full bg-[var(--green)] text-[13px] font-bold text-white">
                  A
                </span>
                <span className="hidden sm:block">Account</span>
                <svg viewBox="0 0 24 24" className="hidden h-[14px] w-[14px] muted sm:block" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
                  <path d="m6 9 6 6 6-6" />
                </svg>
              </button>
            </div>
          </div>
          <nav className="flex gap-1 overflow-x-auto border-t px-3 py-2 md:hidden" style={{ borderColor: "var(--line-soft)" }} aria-label="Sections">
            {NAV_ICONS.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className={`chip ${isActive(item.href) ? "active" : ""}`}
              >
                {item.label}
              </Link>
            ))}
          </nav>
        </header>

        <main className="mx-auto w-full max-w-[1400px] flex-1 px-4 py-6 lg:px-8">
          {children}
        </main>
      </div>
    </div>
  );
}
