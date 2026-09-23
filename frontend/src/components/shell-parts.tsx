"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import type { ReactNode } from "react";

/** Curated stroke icons — one per section, drawn to match the mockup rail. */
export function SideIcon({ d, filled }: { d: string; filled?: boolean }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill={filled ? "currentColor" : "none"}
      stroke="currentColor"
      strokeWidth={filled ? 0 : 1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={d} />
    </svg>
  );
}

export const NAV_ICONS: { href: string; label: string; icon: string; filled?: boolean }[] = [
  { href: "/dashboard", label: "Dashboard", icon: "M3 11.5 12 4l9 7.5M5.5 10.5V20h13v-9.5" },
  { href: "/search", label: "Search", icon: "M11 5a6 6 0 1 0 0 12 6 6 0 0 0 0-12Zm10 16-4.5-4.5" },
  { href: "/lab", label: "Intelligence Lab", icon: "M9 4h6v4l4 12a1.5 1.5 0 0 1-1.5 2h-11A1.5 1.5 0 0 1 5 20L9 8V4ZM7.5 14h9" },
  { href: "/agent", label: "Agent", icon: "M12 3l7 3v5c0 5-3.5 8.5-7 10-3.5-1.5-7-5-7-10V6l7-3Zm0 7a2 2 0 1 0 0 4 2 2 0 0 0 0-4Z" },
  { href: "/minerals", label: "Minerals", icon: "M12 3 5 20h14L12 3Zm0 6v4", filled: true },
  { href: "/technologies", label: "Technologies", icon: "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Zm4-5h3v3M20 3l-5 5M7 3H4v3M4 3l5 5" },
  { href: "/patents", label: "Patents", icon: "M7 4h7l4 4v12H7V4Zm7 0v4h4M10 12h5m-5 4h5" },
  { href: "/papers", label: "Research Papers", icon: "M5 4h11l3 3v13H5V4Zm14 3h-4V4M8 12h7m-7 4h7" },
  { href: "/projects", label: "R&D Projects", icon: "M9 4h6v4l4 12a1.5 1.5 0 0 1-1.5 2h-11A1.5 1.5 0 0 1 5 20L9 8V4ZM7.5 14h9" },
  { href: "/organisations", label: "Organisations", icon: "M8 20v-7a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v7M4 20h16M6 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm12 0a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z" },
  { href: "/trends", label: "Trends & Analytics", icon: "M4 20V10m5.5 10V4M15 20v-8m5 8V7" },
  { href: "/gaps", label: "Gap & Overlap Analysis", icon: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Zm-4-9 3 3 5-6" },
  { href: "/alerts", label: "Alerts (Beta)", icon: "M6 16v-5a6 6 0 0 1 12 0v5l1.5 2.5h-15L6 16ZM10 21a2 2 0 0 0 4 0" },
  { href: "/about", label: "About", icon: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Zm0-13v1m0 3v6" },
];

export function LeafMark() {
  return (
    <svg viewBox="0 0 24 24" width="30" height="30" aria-hidden="true">
      <path
        d="M12 21C7 17 5 12 6 5c7-1 12 1 13 8 0 5-3 8-7 8Z"
        fill="none"
        stroke="var(--green)"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M12 21c1-6 4-10 8-12"
        fill="none"
        stroke="var(--green)"
        strokeWidth="2"
        strokeLinecap="round"
      />
    </svg>
  );
}

export function BrandMark({ compact }: { compact?: boolean }) {
  return (
    <Link
      href="/dashboard"
      className={`flex items-center gap-2.5 ${compact ? "" : "px-5 pb-4 pt-5"}`}
    >
      <span
        className="flex h-8 w-8 items-center justify-center rounded-lg bg-[var(--accent)] text-[15px] font-extrabold text-white"
        aria-hidden="true"
      >
        M
      </span>
      <span className="leading-tight">
        <span className="block text-[17px] font-extrabold tracking-tight text-[var(--ink-strong)]">
          Mineral<span style={{ color: "var(--green)" }}>Intel</span>
        </span>
        {!compact && (
          <span className="block text-[9.5px] font-medium muted">
            Indian Critical Mineral R&amp;D Intelligence
          </span>
        )}
      </span>
    </Link>
  );
}

export function SidebarNav() {
  const pathname = usePathname();
  const [showAdmin, setShowAdmin] = useState(false);
  useEffect(() => {
    try {
      setShowAdmin(localStorage.getItem("mi-role") === "admin");
    } catch {
      setShowAdmin(false);
    }
  }, [pathname]);
  const isActive = (href: string) =>
    pathname === href || pathname.startsWith(`${href}/`);
  const items = showAdmin
    ? [
        ...NAV_ICONS,
        {
          href: "/admin",
          label: "Admin",
          icon: "M12 3l7 3v5c0 5-3.5 8.5-7 10-3.5-1.5-7-5-7-10V6l7-3Z",
        },
      ]
    : NAV_ICONS;
  return (
    <nav className="flex flex-1 flex-col gap-0.5 overflow-y-auto px-3 pb-3" aria-label="Sections">
      {items.map((item) => (
        <Link
          key={item.href}
          href={item.href}
          className={`snav ${isActive(item.href) ? "active" : ""}`}
          aria-current={isActive(item.href) ? "page" : undefined}
        >
          <SideIcon d={item.icon} filled={item.filled} />
          {item.label}
        </Link>
      ))}
    </nav>
  );
}

export function SidebarTagline() {
  return (
    <div className="p-4 pt-2">
      <div className="card-soft flex items-start gap-2.5 p-3.5">
        <LeafMark />
        <p className="text-[11px] font-semibold leading-snug">
          Connecting Knowledge for Critical Minerals
          <span className="mt-0.5 block font-medium muted">A Stronger India</span>
        </p>
      </div>
    </div>
  );
}
