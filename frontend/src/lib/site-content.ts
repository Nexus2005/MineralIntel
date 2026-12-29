/**
 * Site-content CMS client.
 *
 * Reads grouped content via GET /api/v1/site-content?section= and writes via
 * PUT /site-content/bulk; images upload via POST /site-content/image.
 * Every read falls back to null when the backend is unreachable, so pages
 * render their compiled verbatim defaults instead.
 */

import { API_BASE, apiGet } from "./api-client";

export interface SiteContentSlot {
  id: string | null;
  section: string;
  key: string;
  value_type: "text" | "html" | "image" | "json";
  text_value: string | null;
  json_value: Record<string, unknown> | null;
  image_url: string | null;
  sort_order: number;
  is_active: boolean;
}

export type SiteContentMap = Record<string, Record<string, SiteContentSlot>>;

export async function fetchSections(
  sections: string[],
): Promise<SiteContentMap | null> {
  try {
    const out: SiteContentMap = {};
    for (const section of sections) {
      const res = await apiGet<{ sections: SiteContentMap }>(
        `/api/v1/site-content?section=${encodeURIComponent(section)}`,
      );
      if (res.ok && res.data) {
        const got = res.data.sections[section];
        if (got) out[section] = got;
      }
    }
    return Object.keys(out).length > 0 ? out : null;
  } catch {
    return null;
  }
}

export function textOf(
  map: SiteContentMap | null,
  section: string,
  key: string,
  fallback: string,
): string {
  const slot = map?.[section]?.[key];
  if (slot && slot.is_active && typeof slot.text_value === "string") {
    return slot.text_value;
  }
  return fallback;
}

export function imageOf(
  map: SiteContentMap | null,
  section: string,
  key: string,
  fallback: string,
): string {
  const slot = map?.[section]?.[key];
  if (slot && slot.is_active && typeof slot.image_url === "string" && slot.image_url) {
    return slot.image_url;
  }
  return fallback;
}

/** Resolve a CMS image URL against the API host when it is root-relative. */
export function resolveImage(url: string): string {
  if (url.startsWith("/static/")) return `${API_BASE}${url}`;
  return url;
}

export async function saveBulk(
  items: {
    section: string;
    key: string;
    value_type?: string;
    text_value?: string | null;
    json_value?: Record<string, unknown> | null;
    image_url?: string | null;
    sort_order?: number;
    is_active?: boolean;
  }[],
): Promise<{ ok: boolean; error: string | null }> {
  try {
    const res = await fetch(`${API_BASE}/api/v1/site-content/bulk`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ items }),
      cache: "no-store",
    });
    if (!res.ok) return { ok: false, error: `HTTP ${res.status}` };
    return { ok: true, error: null };
  } catch (cause) {
    return {
      ok: false,
      error: cause instanceof Error ? cause.message : "Save failed",
    };
  }
}

export async function uploadImage(
  file: File,
): Promise<{ ok: boolean; url: string | null; error: string | null }> {
  try {
    const form = new FormData();
    form.append("file", file);
    const res = await fetch(`${API_BASE}/api/v1/site-content/image`, {
      method: "POST",
      body: form,
      cache: "no-store",
    });
    const body = (await res.json().catch(() => null)) as {
      url?: string;
      detail?: string;
    } | null;
    if (!res.ok || !body?.url) {
      return { ok: false, url: null, error: body?.detail ?? `HTTP ${res.status}` };
    }
    return { ok: true, url: body.url, error: null };
  } catch (cause) {
    return {
      ok: false,
      url: null,
      error: cause instanceof Error ? cause.message : "Upload failed",
    };
  }
}
