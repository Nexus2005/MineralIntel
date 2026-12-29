"use client";

import { saveAllDrafts, type Draft } from "@/components/admin/logic";
import { ErrorBox, Loading, PageHeader, type SiteContentSlot } from "@/components/admin/logic";

interface HeaderProps {
  a: {
    data: import("@/lib/site-content").SiteContentMap | null;
    drafts: Draft;
    loading: boolean;
    error: string | null;
    saving: boolean;
    notice: string | null;
    setError: (v: string | null) => void;
    setNotice: (v: string | null) => void;
    setSaving: (v: boolean) => void;
    load: () => Promise<void>;
  };
  setDraft: (slot: SiteContentSlot, value: string) => void;
  slots: SiteContentSlot[];
}

/** Admin header: title + Reload/Export/Save actions + status banners. */
export function AdminHeader({ a, slots }: HeaderProps) {
  const dirtyCount = Object.keys(a.drafts).length;
  void slots;
  const exportJson = () => {
    const blob = new Blob([JSON.stringify(a.data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const el = document.createElement("a");
    el.href = url;
    el.download = "site-content.json";
    el.click();
    URL.revokeObjectURL(url);
  };
  return (
    <>
      <PageHeader
        eyebrow="Admin"
        title="Site Content (Admin)"
        lead="Edit every landing, login and about text + image. Changes publish live on Save."
        actions={
          <>
            <button className="btn-ghost" onClick={() => void a.load()}>Reload</button>
            <button className="btn-ghost" onClick={exportJson} disabled={!a.data}>Export JSON</button>
            <button
              className="btn-primary"
              disabled={a.saving || dirtyCount === 0}
              onClick={() => void saveAllDrafts(a.data!, a.drafts, a.setSaving, a.setNotice, a.setError, a.load)}
            >
              {a.saving ? "Saving…" : `Save all${dirtyCount > 0 ? ` (${dirtyCount})` : ""}`}
            </button>
          </>
        }
      />
      {a.loading && <Loading label="Loading site content…" />}
      {a.error && <ErrorBox message={a.error} />}
      {a.notice && (
        <div className="card-soft border-[var(--green)] p-4" style={{ background: "var(--green-soft)" }}>
          <p className="text-[12.5px] font-medium" style={{ color: "var(--green)" }}>{a.notice}</p>
        </div>
      )}
    </>
  );
}
