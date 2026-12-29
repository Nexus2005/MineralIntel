"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { ADMIN_TABS, slotValue, useAdminContent } from "@/components/admin/logic";
import { AdminEditors } from "@/components/admin/editors";
import { AdminHeader } from "@/components/admin/header";
import { AdminMedia } from "@/components/admin/media";
import { AdminUsers } from "@/components/admin/users";
import { isAdminSession } from "@/lib/auth";

/** MineralIntel admin — site content + users & access (admins only). */
export default function AdminPage() {
  const router = useRouter();
  const [allowed, setAllowed] = useState<boolean | null>(null);
  const a = useAdminContent();

  useEffect(() => {
    if (isAdminSession()) {
      setAllowed(true);
    } else {
      router.replace("/dashboard");
    }
  }, [router]);

  const setDraft = (slot: { section: string; key: string }, value: string) => {
    a.setDrafts((d) => ({ ...d, [`${slot.section}|||${slot.key}`]: value }));
    a.setNotice(null);
  };
  const slots = a.data
    ? a.active.sections.flatMap((s) =>
        Object.values(a.data?.[s] ?? {}).sort((x, y) => x.key.localeCompare(y.key)),
      )
    : [];

  if (allowed === null) {
    return <p className="muted text-[13px]">Checking access…</p>;
  }

  return (
    <div className="flex flex-col gap-5">
      <AdminUsers />
      <AdminMedia />
      <AdminHeader a={a} setDraft={setDraft} slots={slots} />
      <div className="flex flex-wrap gap-2" role="tablist" aria-label="Content groups">
        {ADMIN_TABS.map((t) => (
          <button
            key={t.key}
            role="tab"
            aria-selected={a.tab === t.key}
            className={`pill ${a.tab === t.key ? "pill-blue" : "pill-gray"}`}
            onClick={() => a.setTab(t.key)}
          >
            {t.label}
          </button>
        ))}
      </div>
      <AdminEditors a={a} setDraft={setDraft} slots={slots} />
    </div>
  );
}
