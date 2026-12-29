"use client";

import { useCallback, useEffect, useState } from "react";

import {
  ErrorBox,
  Loading,
  NoteLines,
  PageHeader,
  RecordRow,
  Section,
  type Loadable,
} from "@/components/common";
import { apiDelete, apiGet, apiPatch, apiPost } from "@/lib/api-client";
import type { AlertRow, AlertsResponse, FacetsResponse } from "@/lib/types";

/**
 * Alerts (Beta).
 *
 * The page refuses to imply a monitor: there is no schedule control, no
 * auto-refresh, and the only way a match count changes is the explicit
 * "Check now" button, which is the same request the backend documents as the
 * sole code path that writes last_checked_at.
 */

const NEW_ALERT = {
  name: "",
  alert_type: "query" as const,
  query: "",
  entity_id: "",
  document_types: [] as string[],
};

export default function AlertsPage() {
  const [result, setResult] = useState<Loadable<AlertsResponse>>({ state: "loading" });
  const [facets, setFacets] = useState<FacetsResponse | null>(null);
  const [form, setForm] = useState({ ...NEW_ALERT });
  const [formError, setFormError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setResult({ state: "loading" });
    const response = await apiGet<AlertsResponse>("/api/v1/alerts");
    if (response.ok && response.data) {
      setResult({ state: "loaded", value: response.data });
    } else {
      setResult({ state: "error", message: response.error ?? "the backend returned no body" });
    }
  }, []);

  useEffect(() => {
    void load();
    void (async () => {
      const response = await apiGet<FacetsResponse>("/api/v1/facets");
      if (response.ok && response.data) setFacets(response.data);
    })();
  }, [load]);

  const create = async () => {
    setFormError(null);
    const payload: Record<string, unknown> = {
      name: form.name.trim(),
      alert_type: form.alert_type,
    };
    if (form.alert_type === "query") {
      payload.query = form.query.trim();
      if (!form.query.trim()) {
        setFormError("A query alert needs the query text to watch.");
        return;
      }
    } else {
      if (!form.entity_id) {
        setFormError("An entity alert needs an entity to watch.");
        return;
      }
      payload.entity_id = form.entity_id;
    }
    if (form.document_types.length > 0) payload.document_types = form.document_types;

    const response = await apiPost<AlertRow>("/api/v1/alerts", payload);
    if (response.ok && response.data) {
      setForm({ ...NEW_ALERT });
      void load();
    } else {
      setFormError(response.error ?? "the backend returned no body");
    }
  };

  const check = async (alert: AlertRow) => {
    setBusyId(alert.id);
    const response = await apiPost<AlertRow>(`/api/v1/alerts/${alert.id}/check`, {});
    if (response.ok && response.data && result.state === "loaded") {
      setResult({
        state: "loaded",
        value: { ...result.value, items: swap(result.value, response.data) },
      });
    }
    setBusyId(null);
  };

  const toggle = async (alert: AlertRow) => {
    setBusyId(alert.id);
    const response = await apiPatch<AlertRow>(`/api/v1/alerts/${alert.id}`, {
      enabled: !alert.enabled,
    });
    if (response.ok && response.data && result.state === "loaded") {
      setResult({
        state: "loaded",
        value: { ...result.value, items: swap(result.value, response.data) },
      });
    }
    setBusyId(null);
  };

  const remove = async (alert: AlertRow) => {
    setBusyId(alert.id);
    await apiDelete(`/api/v1/alerts/${alert.id}`);
    setBusyId(null);
    void load();
  };

  return (
    <div className="flex flex-col gap-5">
      <PageHeader
        eyebrow="Alerts"
        title="Saved questions you can check, not feeds that watch you back"
        lead="An alert is a stored query or entity. Nothing runs on a schedule: the match count you see was measured when the list loaded, and 'Check now' is the only thing that re-measures it."
      />

      <Section title="New alert" hint="Must watch something: a query, or an entity">
        <div className="flex flex-col gap-3">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <label className="flex flex-col gap-1">
              <span className="text-[11px] font-semibold uppercase tracking-wider muted2">
                Name
              </span>
              <input
                className="input"
                placeholder="e.g. Lithium recycling watch"
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="text-[11px] font-semibold uppercase tracking-wider muted2">
                Kind
              </span>
              <select
                className="input"
                value={form.alert_type}
                onChange={(e) =>
                  setForm({
                    ...form,
                    alert_type: e.target.value as typeof form.alert_type,
                  })
                }
              >
                <option value="query">Query</option>
                <option value="mineral">Mineral entity</option>
                <option value="technology">Technology entity</option>
                <option value="organisation">Organisation entity</option>
              </select>
            </label>
            {form.alert_type === "query" ? (
              <label className="flex flex-col gap-1 sm:col-span-2">
                <span className="text-[11px] font-semibold uppercase tracking-wider muted2">
                  Query text
                </span>
                <input
                  className="input"
                  placeholder="e.g. direct lithium extraction"
                  value={form.query}
                  onChange={(e) => setForm({ ...form, query: e.target.value })}
                />
              </label>
            ) : (
              <label className="flex flex-col gap-1 sm:col-span-2">
                <span className="text-[11px] font-semibold uppercase tracking-wider muted2">
                  Entity to watch
                </span>
                <select
                  className="input"
                  value={form.entity_id}
                  onChange={(e) => setForm({ ...form, entity_id: e.target.value })}
                >
                  <option value="">Choose an entity</option>
                  {(form.alert_type === "mineral"
                    ? facets?.minerals ?? []
                    : form.alert_type === "technology"
                      ? facets?.technologies ?? []
                      : facets?.organisations ?? []
                  ).map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </select>
              </label>
            )}
          </div>
          <div>
            <button
              className="btn-primary"
              disabled={!form.name.trim()}
              onClick={() => void create()}
            >
              Save alert
            </button>
          </div>
          {formError && <ErrorBox message={formError} />}
        </div>
      </Section>

      {result.state === "loading" && <Loading label="Measuring saved alerts..." />}
      {result.state === "error" && <ErrorBox message={result.message} />}

      {result.state === "loaded" && (
        <>
          {result.value.items.length === 0 ? (
            <Section title="Saved alerts">
              <p className="text-[12.5px] muted">
                No alerts saved yet. Create one above — it will be evaluated only when you
                ask.
              </p>
            </Section>
          ) : (
            result.value.items.map((alert) => (
              <Section
                key={alert.id}
                title={alert.name}
                hint={
                  alert.last_checked_at
                    ? `Last checked ${new Date(alert.last_checked_at).toLocaleString()}`
                    : "Never checked — counts below were measured when this page loaded"
                }
              >
                <div className="flex flex-col gap-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="pill pill-blue">{alert.alert_type}</span>
                    {alert.query && <span className="pill pill-gray">query: {alert.query}</span>}
                    {alert.entity_name && (
                      <span className="pill pill-gray">entity: {alert.entity_name}</span>
                    )}
                    {alert.document_types.map((type) => (
                      <span key={type} className="pill pill-gray">
                        {type}
                      </span>
                    ))}
                    <span className={alert.enabled ? "pill pill-green" : "pill pill-amber"}>
                      {alert.enabled ? "enabled" : "disabled"}
                    </span>
                  </div>

                  <div className="flex flex-wrap items-baseline gap-6">
                    <div>
                      <p className="text-[11px] font-semibold uppercase tracking-wider muted2">
                        Matches now
                      </p>
                      <p className="text-[26px] font-extrabold leading-none tabular-nums">
                        {alert.match_count.toLocaleString()}
                      </p>
                    </div>
                    <div>
                      <p className="text-[11px] font-semibold uppercase tracking-wider muted2">
                        New since last check
                      </p>
                      <p className="text-[26px] font-extrabold leading-none tabular-nums">
                        {alert.new_since_last_check.toLocaleString()}
                      </p>
                    </div>
                    <div className="ml-auto flex gap-2">
                      <button
                        className="btn-primary"
                        disabled={!alert.enabled || busyId === alert.id}
                        onClick={() => void check(alert)}
                      >
                        {busyId === alert.id ? "Working…" : "Check now"}
                      </button>
                      <button
                        className="btn-ghost"
                        disabled={busyId === alert.id}
                        onClick={() => void toggle(alert)}
                      >
                        {alert.enabled ? "Disable" : "Enable"}
                      </button>
                      <button
                        className="btn-ghost"
                        style={{ color: "var(--red)" }}
                        disabled={busyId === alert.id}
                        onClick={() => void remove(alert)}
                      >
                        Delete
                      </button>
                    </div>
                  </div>

                  {alert.note && (
                    <p className="text-[11.5px] leading-relaxed muted2">{alert.note}</p>
                  )}

                  {alert.preview.length > 0 && (
                    <div>
                      <p className="text-[11px] font-semibold uppercase tracking-wider muted2">
                        Preview of matches
                      </p>
                      <div className="mt-2 flex flex-col gap-2.5">
                        {alert.preview.map((match) => (
                          <div key={match.record.id}>
                            <RecordRow record={match.record} />
                            <p className="mt-0.5 px-1 text-[10.5px] muted2">
                              {match.reason}
                              {match.matched_term ? ` — matched “${match.matched_term}”` : ""}
                            </p>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </Section>
            ))
          )}

          <div className="card-soft p-4">
            <NoteLines notes={result.value.notes} />
          </div>
        </>
      )}
    </div>
  );
}

function swap(current: AlertsResponse, updated: AlertRow): AlertRow[] {
  return current.items.map((item) => (item.id === updated.id ? updated : item));
}
