"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { apiGet } from "@/lib/api-client";
import type {
  EntitiesResponse,
  EntityDocumentsResponse,
  EntityRow,
} from "@/lib/types";

type Loadable<T> =
  | { state: "loading" }
  | { state: "loaded"; value: T }
  | { state: "error"; message: string };

const TYPES = ["mineral", "technology", "institution", "project", "location"];

const TYPE_LABELS: Record<string, string> = {
  mineral: "Minerals",
  technology: "Technologies",
  institution: "Institutions",
  project: "Projects",
  location: "Locations",
};

export default function EntitiesPage() {
  const [entities, setEntities] = useState<Loadable<EntitiesResponse>>({
    state: "loading",
  });
  const [selected, setSelected] = useState<EntityRow | null>(null);
  const [docs, setDocs] = useState<Loadable<EntityDocumentsResponse>>({
    state: "loading",
  });
  const [entityType, setEntityType] = useState("");

  const loadEntities = useCallback(async (type: string) => {
    setEntities({ state: "loading" });
    const params = new URLSearchParams({ limit: "50" });
    if (type) params.set("entity_type", type);
    const response = await apiGet<EntitiesResponse>(
      `/api/v1/entities?${params.toString()}`,
    );
    if (response.ok && response.data) {
      setEntities({ state: "loaded", value: response.data });
    } else {
      setEntities({ state: "error", message: response.error ?? "Failed to load entities" });
    }
  }, []);

  useEffect(() => {
    void loadEntities(entityType);
  }, [entityType, loadEntities]);

  const openEntity = useCallback(async (entity: EntityRow) => {
    setSelected(entity);
    setDocs({ state: "loading" });
    const response = await apiGet<EntityDocumentsResponse>(
      `/api/v1/entities/${entity.id}/documents?limit=10`,
    );
    if (response.ok && response.data) {
      setDocs({ state: "loaded", value: response.data });
    } else {
      setDocs({ state: "error", message: response.error ?? "Failed to load documents" });
    }
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <span className="section-label">KNOWLEDGE GRAPH</span>
        <h1 className="display-xl mt-4">Entities</h1>
        <p className="mt-2 max-w-2xl text-[14px] muted">
          Canonical minerals, technologies and organisations matched in the
          corpus by dictionary extraction. Every mention below carries the
          verbatim text that justifies it — a match is evidence of mention,
          never evidence of a fact.
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        <button
          className={entityType === "" ? "btn-primary" : "btn-secondary"}
          onClick={() => setEntityType("")}
        >
          All types
        </button>
        {TYPES.map((type) => (
          <button
            key={type}
            className={entityType === type ? "btn-primary" : "btn-secondary"}
            onClick={() => setEntityType(type)}
          >
            {TYPE_LABELS[type] ?? type}
          </button>
        ))}
      </div>

      {entities.state === "loading" && <div className="card p-5 muted">Loading entities…</div>}
      {entities.state === "error" && (
        <div className="card p-5">
          <h2 className="text-sm font-bold">Could not load entities</h2>
          <p className="mt-1 text-[13px] muted">{entities.message}</p>
        </div>
      )}
      {entities.state === "loaded" && entities.value.items.length === 0 && (
        <div className="card p-5 muted">
          No entities yet. Run <code>.\run.ps1 extract</code> to seed the
          gazetteer and sweep pending documents.
        </div>
      )}
      {entities.state === "loaded" && entities.value.items.length > 0 && (
        <div className="grid gap-6 lg:grid-cols-[1fr_1.2fr]">
          <div className="space-y-2">
            {entities.value.items.map((entity) => (
              <button
                key={entity.id}
                onClick={() => void openEntity(entity)}
                className={`card flex w-full items-center justify-between p-4 text-left transition-colors ${
                  selected?.id === entity.id ? "ring-1 ring-[var(--accent)]" : ""
                }`}
              >
                <span>
                  <span className="text-[15px] font-semibold">{entity.canonical_name}</span>
                  <span className="ml-2 text-xs uppercase tracking-wide muted">
                    {entity.entity_type}
                  </span>
                </span>
                <span className="pill pill-blue">{entity.mention_count} mentions</span>
              </button>
            ))}
          </div>

          <div className="space-y-3">
            {!selected && (
              <div className="card p-5 muted">
                Select an entity to see the documents that mention it, with the
                exact evidence span for every link.
              </div>
            )}
            {selected && docs.state === "loading" && (
              <div className="card p-5 muted">
                Loading documents for {selected.canonical_name}…
              </div>
            )}
            {selected && docs.state === "error" && (
              <div className="card p-5">
                <h2 className="text-sm font-bold">Could not load documents</h2>
                <p className="mt-1 text-[13px] muted">{docs.message}</p>
              </div>
            )}
            {selected && docs.state === "loaded" && (
              <>
                <div className="card p-5">
                  <h2 className="text-lg font-bold">{selected.canonical_name}</h2>
                  <p className="mt-1 text-[13px] muted">
                    {docs.value.total} document{docs.value.total === 1 ? "" : "s"} mention this
                    entity
                    {selected.aliases.length > 0 && <> · also matches: {selected.aliases.join(", ")}</>}
                  </p>
                </div>
                {docs.value.items.map((link) => (
                  <div key={`${link.document_id}-${link.evidence_location}`} className="card p-4">
                    <Link
                      href={`/documents/${link.document_id}`}
                      className="text-[14px] font-semibold hover:underline"
                    >
                      {link.title}
                    </Link>
                    <p className="mt-1 text-xs muted">
                      {link.publication_date ?? "no date"} · {link.mention_type} ·{" "}
                      {link.extraction_method} · confidence {link.confidence ?? "—"} ·{" "}
                      {link.evidence_location}
                    </p>
                    {link.evidence_text && (
                      <p className="mt-2 border-l-2 border-[var(--amber)] bg-[var(--accent-soft)] px-3 py-1.5 text-[13px] italic">
                        “{link.evidence_text}”
                      </p>
                    )}
                  </div>
                ))}
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}