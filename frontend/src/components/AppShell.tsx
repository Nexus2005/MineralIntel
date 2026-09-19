"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

const NAV = [
  { href: "/", label: "Dashboard", hint: "Overview and health" },
  { href: "/search", label: "Search records", hint: "Full-text across sources" },
  { href: "/assistant", label: "AI assistant", hint: "Grounded Q&A with citations" },
  { href: "/sources", label: "Data sources", hint: "Connectors and ingestion jobs" },
];

/**
 * Application shell: fixed sidebar + content column.
 * Visual language follows the user's builder.html reference:
 * white sidebar card, soft dot-grid canvas, blue active state, Inter type.
 */
export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const isActive = (href: string) =>
    href === "/" ? pathname === "/" : pathname.startsWith(href);

  return (
    <div className="dotgrid flex min-h-screen">
      <aside className="sticky top-0 hidden h-screen w-[264px] shrink-0 flex-col p-5 lg:flex">
        <div className="card flex h-full flex-col p-4">
          <Link href="/" className="mb-6 flex items-center gap-3 px-2 pt-2">
            <span
              className="flex h-9 w-9 items-center justify-center rounded-xl text-[15px] font-bold text-white"
              style={{
                background:
                  "linear-gradient(135deg, var(--deep) 0%, var(--blue) 100%)",
              }}
            >
              M
            </span>
            <span>
              <span className="block text-[15px] font-bold leading-tight">
                MineralIntel
              </span>
              <span className="block text-[11px] font-medium muted2">
                Critical minerals intelligence
              </span>
            </span>
          </Link>

          <nav className="flex flex-col gap-1">
            {NAV.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className={`snav ${isActive(item.href) ? "active" : ""}`}
              >
                <span className="flex flex-col">
                  <span>{item.label}</span>
                  <span className="text-[11px] font-normal muted2">
                    {item.hint}
                  </span>
                </span>
              </Link>
            ))}
          </nav>

          <div className="mt-auto rounded-xl border border-[#eef1f4] bg-[#fafcfe] p-3">
            <p className="text-[11px] font-semibold uppercase tracking-wider muted2">
              Evidence policy
            </p>
            <p className="mt-1 text-[11.5px] leading-relaxed muted">
              Every record links to its original source. AI answers cite only
              retrieved records — similarity is never treated as a proven
              relationship.
            </p>
          </div>
        </div>
      </aside>

      <main className="min-w-0 flex-1 p-5 lg:p-8">
        <div className="mx-auto max-w-6xl">
          {/* Compact top bar for small screens */}
          <div className="card mb-5 flex items-center gap-2 overflow-x-auto p-2 lg:hidden">
            {NAV.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className={`snav shrink-0 ${isActive(item.href) ? "active" : ""}`}
              >
                {item.label}
              </Link>
            ))}
          </div>
          {children}
        </div>
      </main>
    </div>
  );
}
