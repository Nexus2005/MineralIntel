import { NextRequest, NextResponse } from "next/server";
import { promises as fs } from "node:fs";
import path from "node:path";

export const runtime = "nodejs";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
const LANDING_DIR = path.join(process.cwd(), "public", "landing");

const CONTENT_TYPES: Record<string, string> = {
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".webp": "image/webp",
  ".svg": "image/svg+xml",
  ".gif": "image/gif",
  ".mp4": "video/mp4",
  ".webm": "video/webm",
};

/** Supabase override for a landing asset, or null for the local file. */
async function overrideFor(key: string): Promise<{ url: string; updated?: string } | null> {
  try {
    const res = await fetch(`${API_BASE}/api/v1/media`, { cache: "no-store" });
    if (!res.ok) return null;
    const data = (await res.json()) as {
      items?: { key: string; url: string; updated_at?: string }[];
    };
    const item = data.items?.find((i) => i.key === key);
    return item ? { url: item.url, updated: item.updated_at } : null;
  } catch {
    return null;
  }
}

export async function GET(
  req: NextRequest,
  ctx: { params: Promise<{ path: string[] }> },
) {
  const { path: segs } = await ctx.params;
  if (
    !segs ||
    segs.length === 0 ||
    segs.some((s) => s === "" || s === "." || s === ".." || s.includes("\\"))
  ) {
    return new NextResponse("Not found", { status: 404 });
  }
  const key = segs.join("/");

  const override = await overrideFor(key);
  if (override) {
    // Versioned target so browsers never show a stale replaced asset.
    const target = override.updated
      ? `${override.url}${override.url.includes("?") ? "&" : "?"}v=${encodeURIComponent(override.updated)}`
      : override.url;
    return NextResponse.redirect(target, {
      status: 302,
      headers: { "cache-control": "no-store" },
    });
  }

  const file = path.join(LANDING_DIR, ...segs);
  if (path.relative(LANDING_DIR, file).startsWith("..")) {
    return new NextResponse("Not found", { status: 404 });
  }
  let stat;
  try {
    stat = await fs.stat(file);
    if (!stat.isFile()) throw new Error("not a file");
  } catch {
    return new NextResponse("Not found", { status: 404 });
  }

  const contentType =
    CONTENT_TYPES[path.extname(file).toLowerCase()] ?? "application/octet-stream";
  // Revalidate every time so a newly uploaded Supabase override (or its
  // removal) takes effect immediately instead of serving a stale cache.
  const etag = `"${stat.size.toString(16)}-${stat.mtimeMs.toString(16)}"`;
  if (req.headers.get("if-none-match") === etag) {
    return new NextResponse(null, {
      status: 304,
      headers: { etag, "cache-control": "public, max-age=0, must-revalidate" },
    });
  }

  const range = req.headers.get("range");
  if (range) {
    const match = /bytes=(\d*)-(\d*)/.exec(range);
    if (match) {
      const size = stat.size;
      const start = match[1] === "" ? Math.max(0, size - parseInt(match[2] || "0", 10)) : parseInt(match[1], 10);
      const end = match[2] === "" ? size - 1 : Math.min(parseInt(match[2], 10), size - 1);
      if (!Number.isNaN(start) && !Number.isNaN(end) && start <= end && start < size) {
        const handle = await fs.open(file, "r");
        try {
          const buf = Buffer.alloc(end - start + 1);
          await handle.read(buf, 0, buf.length, start);
          return new NextResponse(new Uint8Array(buf), {
            status: 206,
            headers: {
              "content-type": contentType,
              "content-length": String(buf.length),
              "content-range": `bytes ${start}-${end}/${size}`,
              "accept-ranges": "bytes",
              etag,
              "cache-control": "public, max-age=0, must-revalidate",
            },
          });
        } finally {
          await handle.close();
        }
      }
    }
  }

  const data = await fs.readFile(file);
  return new NextResponse(new Uint8Array(data), {
    headers: {
      "content-type": contentType,
      "content-length": String(stat.size),
      "accept-ranges": "bytes",
      etag,
      "cache-control": "public, max-age=0, must-revalidate",
    },
  });
}
