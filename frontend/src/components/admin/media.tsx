"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { API_BASE } from "@/lib/api-client";

interface MediaItem {
  key: string;
  url: string;
  kind: "video" | "image";
  object_path?: string;
  bytes?: number;
  updated_at?: string;
}

interface Slot {
  key: string;
  label: string;
  kind: "video" | "image";
}

/** Well-known landing assets the admin can replace (upload-only, no URLs). */
const LANDING_SLOTS: Slot[] = [
  { key: "main.mp4", label: "Landing hero video", kind: "video" },
  { key: "instagram-1-svgrepo-com.svg", label: "Instagram logo", kind: "image" },
  { key: "1 im.png", label: "Showcase image 1", kind: "image" },
  { key: "evidence-cover.jpg", label: "Story cover image", kind: "image" },
  { key: "2im.png", label: "Showcase image 2", kind: "image" },
  { key: "3im.png", label: "Showcase image 3", kind: "image" },
  { key: "google-gmail-svgrepo-com.svg", label: "Gmail logo", kind: "image" },
  { key: "google-gsuite-svgrepo-com.svg", label: "G Suite logo", kind: "image" },
  { key: "google-calendar-svgrepo-com.svg", label: "Calendar logo", kind: "image" },
  { key: "google-360suite-svgrepo-com.svg", label: "360 Suite logo", kind: "image" },
  { key: "google-color-svgrepo-com.svg", label: "Google logo", kind: "image" },
  { key: "google-cloud-svgrepo-com.svg", label: "Cloud logo", kind: "image" },
  { key: "google-keep-svgrepo-com.svg", label: "Keep logo", kind: "image" },
  { key: "google-meet-svgrepo-com.svg", label: "Meet logo", kind: "image" },
  { key: "google-home-svgrepo-com.svg", label: "Home logo", kind: "image" },
  { key: "google-tag-manager-svgrepo-com.svg", label: "Tag Manager logo", kind: "image" },
  { key: "google-pay-icon-svgrepo-com.svg", label: "Pay logo", kind: "image" },
  { key: "google-analytics-3-logo-svgrepo-com.svg", label: "Analytics logo", kind: "image" },
  { key: "google-authenticator-2-logo-svgrepo-com.svg", label: "Authenticator logo", kind: "image" },
  { key: "google-hangouts-svgrepo-com.svg", label: "Hangouts logo", kind: "image" },
  { key: "microsoft-svgrepo-com.svg", label: "Microsoft logo", kind: "image" },
  { key: "microsoft-powerpoint-2013-logo-svgrepo-com.svg", label: "PowerPoint logo", kind: "image" },
  { key: "adobe-svgrepo-com.svg", label: "Adobe logo", kind: "image" },
  { key: "adobe-creative-cloud-svgrepo-com.svg", label: "Creative Cloud logo", kind: "image" },
  { key: "drive-color-svgrepo-com.svg", label: "Drive logo", kind: "image" },
  { key: "hubspot-svgrepo-com.svg", label: "HubSpot logo", kind: "image" },
  { key: "telegram-communication-chat-interaction-network-connection-svgrepo-com.svg", label: "Telegram logo", kind: "image" },
  { key: "linkedin-icon-svgrepo-com.svg", label: "LinkedIn logo", kind: "image" },
  { key: "twitter-svgrepo-com.svg", label: "X (Twitter) logo", kind: "image" },
  { key: "youtube-svgrepo-com.svg", label: "YouTube logo", kind: "image" },
  { key: "facebook-svgrepo-com.svg", label: "Facebook logo", kind: "image" },
];

async function api(path: string, init?: RequestInit) {
  const res = await fetch(`${API_BASE}${path}`, { cache: "no-store", ...init });
  const body = (await res.json().catch(() => null)) as {
    items?: MediaItem[];
    key?: string;
    url?: string;
    kind?: string;
    deleted?: string;
    detail?: string;
  } | null;
  if (!res.ok) throw new Error(body?.detail ?? `HTTP ${res.status}`);
  return body;
}

function Preview({ slot, version }: { slot: Slot; version?: string }) {
  const src = `/landing/${encodeURIComponent(slot.key)}${version ? `?v=${encodeURIComponent(version)}` : ""}`;
  if (slot.kind === "video") {
    return (
      <div className="h-24 w-full overflow-hidden rounded-lg bg-black">
        <video
          src={src}
          muted
          loop
          playsInline
          preload="metadata"
          className="h-full w-full object-cover"
        />
      </div>
    );
  }
  return (
    <div
      className="grid h-24 w-full place-items-center overflow-hidden rounded-lg bg-white p-2"
      style={{ borderColor: "var(--line-soft)", borderWidth: 1 }}
    >
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={src}
        alt={slot.label}
        className="h-full w-full object-contain"
        loading="lazy"
      />
    </div>
  );
}

/** Media Library — upload/replace/delete logos + videos on Supabase Storage. */
export function AdminMedia() {
  const [items, setItems] = useState<MediaItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [backendDown, setBackendDown] = useState(false);
  const fileRefs = useRef<Record<string, HTMLInputElement | null>>({});

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const body = await api("/api/v1/media");
      setItems(body?.items ?? []);
      setBackendDown(false);
    } catch (cause) {
      setBackendDown(true);
      setError(cause instanceof Error ? cause.message : "Could not load media.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const overridden = new Map(items.map((i) => [i.key, i]));

  const upload = async (slotKey: string | null, file: File | undefined) => {
    if (!file) return;
    setError(null);
    setNotice(null);
    setBusy(slotKey ?? "custom");
    try {
      const form = new FormData();
      if (slotKey) form.append("slot", slotKey);
      form.append("file", file);
      const res = await fetch(`${API_BASE}/api/v1/media`, {
        method: "POST",
        body: form,
        cache: "no-store",
      });
      const body = (await res.json().catch(() => null)) as {
        key?: string;
        detail?: string;
      } | null;
      if (!res.ok) throw new Error(body?.detail ?? `HTTP ${res.status}`);
      setNotice(
        slotKey ? `Replaced ${slotKey} — live on the landing page.` : `Uploaded ${body?.key}.`,
      );
      await refresh();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Upload failed.");
    } finally {
      setBusy(null);
    }
  };

  const remove = async (key: string) => {
    if (!window.confirm(`Delete the Supabase upload for "${key}"? The original file returns.`)) return;
    setError(null);
    setNotice(null);
    setBusy(key);
    try {
      await api(`/api/v1/media/${encodeURIComponent(key)}`, { method: "DELETE" });
      setNotice(`Deleted ${key} — original file is live again.`);
      await refresh();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Delete failed.");
    } finally {
      setBusy(null);
    }
  };

  const customs = items.filter((i) => !LANDING_SLOTS.some((s) => s.key === i.key));

  return (
    <section className="card-soft p-5">
      <h2 className="text-[16px] font-semibold">Media Library</h2>
      <p className="muted mt-1 text-[13px]">
        Upload logos and videos — files are stored on Supabase Storage, and
        replacing a landing asset swaps it live. Deleting restores the original.
      </p>

      {error && (
        <p className="mt-3 text-[13px] font-medium" style={{ color: "var(--red)" }}>
          {error}
        </p>
      )}
      {notice && (
        <p className="mt-3 text-[13px] font-medium" style={{ color: "var(--green)" }}>
          {notice}
        </p>
      )}

      {loading ? (
        <p className="muted mt-4 text-[13px]">Loading media…</p>
      ) : backendDown ? (
        <p className="muted mt-4 text-[13px]">
          Backend unreachable — start it to manage media.
        </p>
      ) : (
        <>
          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {LANDING_SLOTS.map((slot) => {
              const active = overridden.get(slot.key);
              return (
                <div
                  key={slot.key}
                  className="flex min-w-0 flex-col rounded-xl border p-3"
                  style={{ borderColor: "var(--line-soft)" }}
                >
                  <Preview slot={slot} version={active?.updated_at} />
                  <p className="mt-2 truncate text-[13px] font-semibold" title={slot.label}>
                    {slot.label}
                  </p>
                  <p className="truncate text-[11.5px]" style={{ color: "var(--green)" }}>
                    {active ? "● Replaced (Supabase)" : ""}
                  </p>
                  <p className="muted truncate text-[11px]" title={slot.key}>
                    {slot.key}
                  </p>
                  <div className="mt-2 flex flex-wrap gap-2 pt-1">
                    <input
                      ref={(el) => {
                        fileRefs.current[slot.key] = el;
                      }}
                      type="file"
                      accept={slot.kind === "video" ? "video/mp4,video/webm" : "image/*,.svg"}
                      className="hidden"
                      onChange={(e) => {
                        void upload(slot.key, e.target.files?.[0]);
                        e.target.value = "";
                      }}
                    />
                    <button
                      type="button"
                      className="btn-ghost"
                      disabled={busy !== null}
                      onClick={() => fileRefs.current[slot.key]?.click()}
                    >
                      {busy === slot.key ? "Uploading…" : active ? "Replace" : "Upload"}
                    </button>
                    {active && (
                      <button
                        type="button"
                        className="btn-ghost"
                        disabled={busy !== null}
                        onClick={() => void remove(slot.key)}
                      >
                        Restore
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>

          <h3 className="mt-6 text-[14px] font-semibold">Standalone uploads</h3>
          <p className="muted mt-1 text-[12.5px]">
            Extra files on Supabase (not tied to the landing page).
          </p>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <input
              ref={(el) => {
                fileRefs.current["__custom"] = el;
              }}
              type="file"
              accept="image/*,.svg,video/mp4,video/webm"
              className="hidden"
              onChange={(e) => {
                void upload(null, e.target.files?.[0]);
                e.target.value = "";
              }}
            />
            <button
              type="button"
              className="btn-primary"
              disabled={busy !== null}
              onClick={() => fileRefs.current["__custom"]?.click()}
            >
              {busy === "custom" ? "Uploading…" : "Upload file"}
            </button>
          </div>
          {customs.length > 0 && (
            <ul className="mt-3 grid gap-2">
              {customs.map((item) => (
                <li
                  key={item.key}
                  className="flex min-w-0 flex-wrap items-center gap-3 rounded-xl border px-3 py-2 text-[13px]"
                  style={{ borderColor: "var(--line-soft)" }}
                >
                  <span className="min-w-0 flex-1 truncate font-medium" title={item.key}>
                    {item.key}
                  </span>
                  <span className="muted text-[12px]">
                    {item.kind}
                    {typeof item.bytes === "number" && ` · ${(item.bytes / 1024).toFixed(0)} KB`}
                  </span>
                  <a
                    href={item.url}
                    target="_blank"
                    rel="noreferrer"
                    className="text-[13px] font-medium"
                    style={{ color: "var(--accent)" }}
                  >
                    Open
                  </a>
                  <button
                    type="button"
                    className="btn-ghost ml-auto"
                    disabled={busy !== null}
                    onClick={() => void remove(item.key)}
                  >
                    Delete
                  </button>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </section>
  );
}
