"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { apiGet, apiPatch, apiPost } from "@/lib/api-client";
import type {
  EntitiesResponse,
  EntityRow,
  GraphRelationshipDetail,
  GraphRelationshipsResponse,
  GraphNeighborhoodResponse,
} from "@/lib/types";

type Loadable<T> =
  | { state: "loading" }
  | { state: "loaded"; value: T }
  | { state: "error"; message: string };

const PREDICATES = [
  "used_in",
  "produces",
  "processed_by",
  "located_in",
  "developed_by",
  "collaborates_with",
  "supplies",
  "funded_by",
];

const STATUS_STYLES: Record<string, string> = {
  active: "pill pill-green",
  pending: "pill pill-blue",
  rejected: "pill pill-red",
};

const EDGE_STROKE: Record<string, string> = {
  active: "var(--green)",
  pending: "var(--amber)",
  rejected: "var(--red)",
};

export default function GraphPage() {
  const [rels, setRels] = useState<Loadable<GraphRelationshipsResponse>>({
    state: "loading",
  });
  const [entities, setEntities] = useState<Loadable<EntitiesResponse>>({
    state: "loading",
  });
  const [detail, setDetail] = useState<Loadable<GraphRelationshipDetail>>({
    state: "loaded",
    value: null as unknown as GraphRelationshipDetail,
  });
  const [hood, setHood] = useState<Loadable<GraphNeighborhoodResponse>>({
    state: "loaded",
    value: null as unknown as GraphNeighborhoodResponse,
  });
  const [statusFilter, setStatusFilter] = useState("");
  const [subjId, setSubjId] = useState("");
  const [predicate, setPredicate] = useState("used_in");
  const [objId, setObjId] = useState("");
  const [evidenceText, setEvidenceText] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [formNote, setFormNote] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const loadRels = useCallback(async (status: string) => {
    setRels({ state: "loading" });
    const params = new URLSearchParams({ limit: "50" });
    if (status) params.set("status", status);
    const response = await apiGet<GraphRelationshipsResponse>(
      `/api/v1/graph/relationships?${params.toString()}`,
    );
    if (response.ok && response.data) {
      setRels({ state: "loaded", value: response.data });
    } else {
      setRels({ state: "error", message: response.error ?? "Failed to load graph" });
    }
  }, []);

  const loadEntities = useCallback(async () => {
    const response = await apiGet<EntitiesResponse>("/api/v1/entities?limit=200");
    if (response.ok && response.data) {
      setEntities({ state: "loaded", value: response.data });
    } else {
      setEntities({ state: "error", message: response.error ?? "Failed to load entities" });
    }
  }, []);

  useEffect(() => {
    void loadRels(statusFilter);
  }, [statusFilter, loadRels]);

  useEffect(() => {
    void loadEntities();
  }, [loadEntities]);

  const openDetail = useCallback(async (id: string) => {
    setDetail({ state: "loading" });
    const response = await apiGet<GraphRelationshipDetail>(
      `/api/v1/graph/relationships/${id}`,
    );
    if (response.ok && response.data) {
      setDetail({ state: "loaded", value: response.data });
    } else {
      setDetail({ state: "error", message: response.error ?? "Failed to load relationship" });
    }
  }, []);

  const openNeighborhood = useCallback(async (entityId: string) => {
    setHood({ state: "loading" });
    const response = await apiGet<GraphNeighborhoodResponse>(
      `/api/v1/graph/entities/${entityId}/neighborhood?depth=1&max_nodes=60`,
    );
    if (response.ok && response.data) {
      setHood({ state: "loaded", value: response.data });
    } else {
      setHood({ state: "error", message: response.error ?? "Failed to load neighborhood" });
    }
  }, []);

  const review = useCallback(
    async (id: string, status: "active" | "rejected") => {
      setBusy(true);
      const response = await apiPatch<GraphRelationshipDetail>(
        `/api/v1/graph/relationships/${id}/status`,
        { status },
      );
      setBusy(false);
      if (response.ok) {
        await loadRels(statusFilter);
        if (detail.state === "loaded" && detail.value?.id === id) {
          await openDetail(id);
        }
      } else {
        setFormError(response.error ?? "Review failed");
      }
    },
    [detail, loadRels, openDetail, statusFilter],
  );

  const submitRelationship = useCallback(async () => {
    setFormError(null);
    setFormNote(null);
    if (!subjId || !objId || !evidenceText.trim()) {
      setFormError("Subject, object and verbatim evidence text are all required.");
      return;
    }
    if (subjId === objId) {
      setFormError("Subject and object must be different entities.");
      return;
    }
    setBusy(true);
    const response = await apiPost<GraphRelationshipDetail>(
      "/api/v1/graph/relationships",
      {
        subject_entity_id: subjId,
        predicate,
        object_entity_id: objId,
        relationship_type: "inferred",
        evidence: [
          {
            evidence_text: evidenceText.trim(),
            extraction_method: "manual",
          },
        ],
      },
    );
    setBusy(false);
    if (response.ok) {
      setEvidenceText("");
      setFormNote(
        "Relationship created as pending — it is not a verified fact until reviewed.",
      );
      await loadRels(statusFilter);
    } else {
      setFormError(response.error ?? "Could not create relationship");
    }
  }, [evidenceText, loadRels, objId, predicate, statusFilter, subjId]);

  return (
    <div className="space-y-6">
      <div>
        <span className="section-label">KNOWLEDGE GRAPH</span>
        <h1 className="display-xl mt-4">Evidence graph</h1>
        <p className="mt-2 max-w-2xl text-[14px] muted">
          Typed relationships between entities. No edge exists because two
          things were mentioned together — every edge carries a predicate,
          verbatim evidence, and a review status until a human has judged it.
        </p>
      </div>

      {formError && (
        <div className="card border-[var(--red)] p-4 text-[13px]">{formError}</div>
      )}
      {formNote && (
        <div className="card border-[var(--amber)] p-4 text-[13px]">{formNote}</div>
      )}

      <div className="grid gap-6 lg:grid-cols-[1.2fr_1fr]">
        <div className="space-y-3">
          <div className="flex flex-wrap gap-2">
            {["", "pending", "active", "rejected"].map((s) => (
              <button
                key={s || "all"}
                className={statusFilter === s ? "btn-primary" : "btn-secondary"}
                onClick={() => setStatusFilter(s)}
              >
                {s === "" ? "All statuses" : s}
              </button>
            ))}
          </div>

          {rels.state === "loading" && (
            <div className="card p-5 muted">Loading relationships…</div>
          )}
          {rels.state === "error" && (
            <div className="card p-5">
              <h2 className="text-sm font-bold">Could not load graph</h2>
              <p className="mt-1 text-[13px] muted">{rels.message}</p>
            </div>
          )}
          {rels.state === "loaded" && rels.value.items.length === 0 && (
            <div className="card p-5 muted">
              No relationships yet. Edges are never generated automatically — add
              one with evidence using the form on the right.
            </div>
          )}
          {rels.state === "loaded" &&
            rels.value.items.map((rel) => (
              <div
                key={rel.id}
                className={`card cursor-pointer p-4 transition-colors ${
                  detail.state === "loaded" && detail.value?.id === rel.id
                    ? "ring-1 ring-[var(--accent)]"
                    : ""
                }`}
                onClick={() => void openDetail(rel.id)}
              >
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[14px] font-semibold">
                    {rel.subject.canonical_name}
                  </span>
                  <span className="pill pill-blue">{rel.predicate}</span>
                  <span className="text-[14px] font-semibold">
                    {rel.object.canonical_name}
                  </span>
                  <span className={`ml-auto ${STATUS_STYLES[rel.status] ?? "pill"}`}>
                    {rel.status}
                  </span>
                </div>
                <p className="mt-1 text-xs muted">
                  {rel.relationship_type} · confidence {rel.confidence ?? "—"} ·{" "}
                  {new Date(rel.created_at).toLocaleDateString()}
                </p>
              </div>
            ))}
        </div>

        <div className="space-y-4">
          <div className="card p-5">
            <h2 className="text-sm font-bold uppercase tracking-wide muted2">
              Add relationship
            </h2>
            {entities.state === "loading" && (
              <p className="mt-2 muted">Loading entities…</p>
            )}
            {entities.state === "loaded" && entities.value.items.length < 2 && (
              <p className="mt-2 muted">
                Run <code>.{"\\"}run.ps1 extract</code> first — at least two
                entities must exist before an edge can be added.
              </p>
            )}
            {entities.state === "loaded" && entities.value.items.length >= 2 && (
              <div className="mt-3 space-y-2">
                <select
                  className="input w-full"
                  value={subjId}
                  onChange={(e) => setSubjId(e.target.value)}
                >
                  <option value="">Subject entity…</option>
                  {entities.value.items.map((e: EntityRow) => (
                    <option key={e.id} value={e.id}>
                      {e.canonical_name} ({e.entity_type})
                    </option>
                  ))}
                </select>
                <select
                  className="input w-full"
                  value={predicate}
                  onChange={(e) => setPredicate(e.target.value)}
                >
                  {PREDICATES.map((p) => (
                    <option key={p} value={p}>
                      {p}
                    </option>
                  ))}
                </select>
                <select
                  className="input w-full"
                  value={objId}
                  onChange={(e) => setObjId(e.target.value)}
                >
                  <option value="">Object entity…</option>
                  {entities.value.items.map((e: EntityRow) => (
                    <option key={e.id} value={e.id}>
                      {e.canonical_name} ({e.entity_type})
                    </option>
                  ))}
                </select>
                <textarea
                  className="input w-full"
                  rows={3}
                  placeholder="Verbatim evidence — the exact sentence that supports this relationship"
                  value={evidenceText}
                  onChange={(e) => setEvidenceText(e.target.value)}
                />
                <button
                  className="btn-primary w-full"
                  disabled={busy}
                  onClick={() => void submitRelationship()}
                >
                  {busy ? "Saving…" : "Create pending relationship"}
                </button>
                <p className="text-[11.5px] muted">
                  Created edges start <strong>pending</strong> with{" "}
                  <strong>needs_review</strong> evidence. Nothing here becomes a
                  fact automatically.
                </p>
              </div>
            )}
          </div>

          {detail.state === "loading" && (
            <div className="card p-5 muted">Loading…</div>
          )}
          {detail.state === "error" && (
            <div className="card p-5 text-[13px]">{detail.message}</div>
          )}
          {detail.state === "loaded" && detail.value && (
            <div className="card p-5">
              <h2 className="text-sm font-bold">
                {detail.value.subject.canonical_name} — {detail.value.predicate} —{" "}
                {detail.value.object.canonical_name}
              </h2>
              <div className="mt-2 flex items-center gap-2">
                <span className={STATUS_STYLES[detail.value.status] ?? "pill"}>
                  {detail.value.status}
                </span>
                <button
                  className="btn-secondary"
                  disabled={busy}
                  onClick={() => void review(detail.value.id, "active")}
                >
                  Verify
                </button>
                <button
                  className="btn-secondary"
                  disabled={busy}
                  onClick={() => void review(detail.value.id, "rejected")}
                >
                  Reject
                </button>
              </div>
              <button
                className="btn-secondary mt-3"
                onClick={() => void openNeighborhood(detail.value.subject.id)}
              >
                Show neighbourhood of {detail.value.subject.canonical_name}
              </button>
              <h3 className="mt-4 text-xs font-bold uppercase tracking-wider muted2">
                Evidence
              </h3>
              {detail.value.evidence.map((ev) => (
                <div key={ev.id} className="mt-2">
                  <p className="border-l-2 border-[var(--amber)] bg-[var(--accent-soft)] px-3 py-1.5 text-[13px] italic">
                    “{ev.evidence_text}”
                  </p>
                  <p className="mt-1 text-xs muted">
                    {ev.extraction_method} · {ev.review_status}
                    {ev.document_id && (
                      <>
                        {" · "}
                        <Link
                          href={`/documents/${ev.document_id}`}
                          className="hover:underline"
                        >
                          source document
                        </Link>
                      </>
                    )}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* NEIGHBOURHOOD */}
      {hood.state === "loaded" && hood.value && (
        <div className="card p-5">
          <h2 className="text-sm font-bold">
            Neighbourhood of {hood.value.root.canonical_name}
          </h2>
          <p className="mt-1 text-xs muted">
            {hood.value.nodes.length} nodes · {hood.value.edges.length} edges ·
            depth capped at {hood.value.depth}
          </p>
          <svg
            className="mt-3 w-full"
            viewBox="0 0 600 220"
            role="img"
            aria-label="Entity neighbourhood diagram"
          >
            {hood.value.edges.map((edge, index) => {
              const object = hood.value.nodes.find((n) => n.id === edge.object_id);
              if (!object) return null;
              const angle =
                (index / Math.max(hood.value.edges.length, 1)) * 2 * Math.PI;
              const x1 = 300 + Math.cos(angle) * 180;
              const y1 = 110 + Math.sin(angle) * 70;
              return (
                <g key={edge.id}>
                  <line
                    x1={300}
                    y1={110}
                    x2={x1}
                    y2={y1}
                    stroke={EDGE_STROKE[edge.status] ?? "var(--mut2)"}
                    strokeWidth={2}
                  />
                  <text
                    x={(300 + x1) / 2}
                    y={(110 + y1) / 2 - 4}
                    textAnchor="middle"
                    fontSize={9}
                    fill="var(--mut2)"
                  >
                    {edge.predicate}
                  </text>
                  <circle cx={x1} cy={y1} r={6} fill="var(--accent)" />
                  <text x={x1} y={y1 - 10} textAnchor="middle" fontSize={10}>
                    {object.canonical_name}
                  </text>
                </g>
              );
            })}
            <circle cx={300} cy={110} r={9} fill="var(--blue)" />
            <text x={300} y={135} textAnchor="middle" fontSize={11} fontWeight="bold">
              {hood.value.root.canonical_name}
            </text>
          </svg>
          <p className="mt-2 text-[11.5px] muted">
            Static layout of the API response, not an interactive editor — every
            edge shown carries its verbatim evidence in the list above.
          </p>
        </div>
      )}
    </div>
  );
}
