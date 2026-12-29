import type { Metadata } from "next";
import { Inter, Playfair_Display } from "next/font/google";

import { AppShell } from "@/components/AppShell";
import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });
const playfair = Playfair_Display({
  subsets: ["latin"],
  variable: "--font-display",
});

export const metadata: Metadata = {
  title: "MineralIntel — Critical Minerals Intelligence",
  description:
    "Evidence-backed intelligence for India's critical-minerals ecosystem. Search ingested patents, papers and reports with full provenance.",
};

// Applied before first paint so the theme never flashes the wrong way.
const themeBoot = `(function(){try{var t=localStorage.getItem("mi-theme");document.documentElement.setAttribute("data-theme",t==="dark"?"dark":"light");}catch(e){document.documentElement.setAttribute("data-theme","light");}})();`;

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      data-theme="light"
      suppressHydrationWarning
      className={`${inter.variable} ${playfair.variable}`}
    >
      <body>
        <script dangerouslySetInnerHTML={{ __html: themeBoot }} />
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}
