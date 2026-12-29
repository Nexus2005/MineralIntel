"use client";

import { useCallback, useEffect, useState } from "react";

import { ErrorBox, Loading, PageHeader, Section } from "@/components/common";
import {
  fetchSections,
  saveBulk,
  uploadImage,
  type SiteContentMap,
  type SiteContentSlot,
} from "@/lib/site-content";

export const ADMIN_TABS: { key: string; label: string; sections: string[] }[] = [
  { key: "nav-hero", label: "Nav + Hero", sections: ["landing.nav", "landing.hero"] },
  { key: "sections", label: "Showcase + Solutions", sections: ["landing.showcase", "landing.solutions"] },
  { key: "social", label: "Marquee + Logos", sections: ["landing.marquee", "landing.logos", "landing.integrations"] },
  { key: "closing", label: "Testimonials + Pricing + FAQ", sections: ["landing.testimonials", "landing.pricing", "landing.faq"] },
  { key: "footer", label: "CTA + Footer", sections: ["landing.cta", "landing.footer"] },
  { key: "login", label: "Login", sections: ["login.water", "login.form"] },
  { key: "about", label: "About", sections: ["about"] },
];

export const ALL_SECTIONS = [
  "landing.nav", "landing.hero", "landing.marquee", "landing.showcase",
  "landing.solutions", "landing.logos", "landing.integrations",
  "landing.testimonials", "landing.pricing", "landing.faq",
  "landing.cta", "landing.footer", "login.water", "login.form", "about",
];

export type Draft = Record<string, string>;

export function useAdminContent() {
  const [tab, setTab] = useState(ADMIN_TABS[0].key);
  const [data, setData] = useState<SiteContentMap | null>(null);
  const [drafts, setDrafts] = useState<Draft>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [uploading, setUploading] = useState<string | null>(null);

  const active = ADMIN_TABS.find((t) => t.key === tab) ?? ADMIN_TABS[0];

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    const got = await fetchSections(ALL_SECTIONS);
    if (got) {
      setData(got);
      setDrafts({});
    } else {
      setError("Backend unreachable — start the API (run.ps1) to edit content.");
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return {
    tab, setTab, active, data, drafts, setDrafts,
    loading, error, setError, saving, setSaving,
    notice, setNotice, uploading, setUploading, load,
  };
}

export function slotValue(slot: SiteContentSlot, drafts: Draft): string {
  const id = `${slot.section}|||${slot.key}`;
  if (id in drafts) return drafts[id];
  if (slot.value_type === "json") return JSON.stringify(slot.json_value ?? {}, null, 2);
  if (slot.value_type === "image") return slot.image_url ?? "";
  return slot.text_value ?? "";
}

export async function saveAllDrafts(
  data: SiteContentMap, drafts: Draft,
  setSaving: (v: boolean) => void, setNotice: (v: string | null) => void,
  setError: (v: string | null) => void, load: () => Promise<void>,
) {
  const items: {
    section: string; key: string; value_type: string;
    text_value?: string | null; json_value?: Record<string, unknown> | null;
    image_url?: string | null;
  }[] = [];
  for (const [id, value] of Object.entries(drafts)) {
    const [section, key] = id.split("|||");
    const slot = data[section]?.[key];
    if (!slot) continue;
    if (slot.value_type === "json") {
      try {
        items.push({ section, key, value_type: "json", json_value: JSON.parse(value) });
      } catch {
        setError(`Invalid JSON in ${section} / ${key} — fix it before saving.`);
        return;
      }
    } else if (slot.value_type === "image") {
      items.push({ section, key, value_type: "image", image_url: value || null });
    } else {
      items.push({ section, key, value_type: slot.value_type, text_value: value });
    }
  }
  if (items.length === 0) return;
  setSaving(true);
  const res = await saveBulk(items);
  setSaving(false);
  if (res.ok) {
    setNotice(`Saved ${items.length} slot(s) — site updates live.`);
    await load();
  } else {
    setError(res.error ?? "Save failed.");
  }
}

export async function uploadForSlot(
  slot: SiteContentSlot, file: File,
  setUploading: (v: string | null) => void,
  setNotice: (v: string | null) => void, setError: (v: string | null) => void,
  setDraft: (slot: SiteContentSlot, value: string) => void,
) {
  const id = `${slot.section}|||${slot.key}`;
  setUploading(id);
  const res = await uploadImage(file);
  setUploading(null);
  if (res.ok && res.url) {
    setDraft(slot, res.url);
    setNotice(`Uploaded — press Save all to publish ${slot.section} / ${slot.key}.`);
  } else {
    setError(res.error ?? "Upload failed.");
  }
}

export { ErrorBox, Loading, PageHeader, Section };
export type { SiteContentMap, SiteContentSlot } from "@/lib/site-content";
