"use client";

import { slotValue, uploadForSlot } from "@/components/admin/logic";
import { Section, type SiteContentSlot } from "@/components/admin/logic";
import type { Draft } from "@/components/admin/logic";

interface EditorsProps {
  a: {
    data: import("@/lib/site-content").SiteContentMap | null;
    drafts: Draft;
    loading: boolean;
    error: string | null;
    uploading: string | null;
    setUploading: (v: string | null) => void;
    setNotice: (v: string | null) => void;
    setError: (v: string | null) => void;
    active: { label: string };
  };
  setDraft: (slot: SiteContentSlot, value: string) => void;
  slots: SiteContentSlot[];
}

/** Type-aware slot editors: text/html/json/image + upload. */
export function AdminEditors({ a, setDraft, slots }: EditorsProps) {
  if (a.loading || a.error || !a.data) return null;
  const dirtyCount = Object.keys(a.drafts).length;
  return (
    <Section title={a.active.label} hint={`${slots.length} slot(s)${dirtyCount > 0 ? ` · ${dirtyCount} unsaved` : ""}`}>
      <div className="flex flex-col gap-4">
        {slots.map((slot) => {
          const id = `${slot.section}|||${slot.key}`;
          const value = slotValue(slot, a.drafts);
          return (
            <div key={id} className="card-soft p-4">
              <div className="flex flex-wrap items-baseline gap-2">
                <p className="text-[13px] font-bold">
                  {slot.section} <span className="muted2">/ {slot.key}</span>
                </p>
                <span className="pill pill-gray ml-auto">{slot.value_type}</span>
                {id in a.drafts && <span className="pill pill-amber">unsaved</span>}
              </div>
              {slot.value_type === "json" || slot.value_type === "html" ? (
                <textarea
                  className="input mt-2 min-h-[90px] font-mono !text-[12px]"
                  value={value}
                  onChange={(e) => setDraft(slot, e.target.value)}
                  spellCheck={false}
                />
              ) : slot.value_type === "image" ? (
                <div className="mt-2 flex flex-wrap items-center gap-3">
                  {value && (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={value} alt={slot.key} className="h-14 w-auto rounded-lg border object-contain" />
                  )}
                  <input
                    className="input min-w-[220px] flex-1"
                    value={value}
                    onChange={(e) => setDraft(slot, e.target.value)}
                    placeholder="/brand/… or /static/uploads/…"
                  />
                  <label className="btn-ghost cursor-pointer">
                    {a.uploading === id ? "Uploading…" : "Upload"}
                    <input
                      type="file"
                      accept=".png,.jpg,.jpeg,.webp,.svg"
                      className="hidden"
                      onChange={(e) => {
                        const f = e.target.files?.[0];
                        if (f) void uploadForSlot(slot, f, a.setUploading, a.setNotice, a.setError, setDraft);
                      }}
                    />
                  </label>
                </div>
              ) : (
                <input
                  className="input mt-2"
                  value={value}
                  onChange={(e) => setDraft(slot, e.target.value)}
                />
              )}
            </div>
          );
        })}
        {slots.length === 0 && (
          <p className="text-[12.5px] muted">No slots in this group yet.</p>
        )}
      </div>
    </Section>
  );
}
