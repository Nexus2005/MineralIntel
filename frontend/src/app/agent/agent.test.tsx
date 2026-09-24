import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import React from "react";

import AgentWizardPage from "@/app/agent/page";
import AgentRunResultPage from "@/app/agent/runs/[id]/page";
import AgentPatternsPage from "@/app/agent/patterns/page";
import AgentPatternDetailPage from "@/app/agent/patterns/[id]/page";
import AgentCyclesPage from "@/app/agent/cycles/page";

const push = vi.fn();

vi.mock("next/navigation", () => ({
  useParams: () => ({ id: "aa79fee9-9a1a-44d4-8233-39f59c2d9b07" }),
  usePathname: () => "/agent",
  useRouter: () => ({ push, replace: vi.fn() }),
}));

vi.mock("next/link", () => ({
  default: ({
    href,
    children,
    ...rest
  }: React.PropsWithChildren<{ href: string } & Record<string, unknown>>) =>
    React.createElement("a", { href, ...rest }, children),
}));

type FetchResult = { ok: boolean; status: number; json: () => Promise<unknown> };

function jsonResponse(status: number, body: unknown): FetchResult {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  };
}

const HEALTH_OK = {
  status: "up",
  reachable: true,
  _via: "intelligent_layer",
};

const WIZARD_CONFIG = {
  sources: [
    { key: "paper", label: "Research Papers", enabled: true, document_count: 439, reason: null },
    { key: "patent", label: "Indian Patents", enabled: true, document_count: 73, reason: null },
    { key: "project", label: "R&D Projects", enabled: true, document_count: 22, reason: null },
    { key: "report", label: "Government Reports", enabled: true, document_count: 134, reason: null },
    {
      key: "historical",
      label: "Historical Records",
      enabled: false,
      document_count: 0,
      reason: "See Agent > Patterns for historical evidence.",
    },
  ],
  no_synthesis_notice: "What this result does NOT show: …",
  _via: "main_platform",
};

const RUNS_EMPTY = { items: [], total: 0, _via: "main_platform" };

function mockFetch(routes: Record<string, unknown>) {
  return vi.fn(async (input: RequestInfo | URL) => {
    const url = typeof input === "string" ? input : input.toString();
    const path = url.replace(/^https?:\/\/[^/]+/, "");
    if (path in routes) {
      return jsonResponse(200, routes[path]);
    }
    if (path.includes("/runs/") && path.endsWith("/grouping")) {
      return jsonResponse(200, routes["__grouping__"] ?? {});
    }
    if (path.includes("/runs/") && path.endsWith("/export")) {
      return jsonResponse(200, routes["__export__"] ?? {});
    }
    if (path.includes("/runs/")) {
      return jsonResponse(200, routes["__run__"] ?? {});
    }
    if (path.includes("/health")) {
      return jsonResponse(200, routes["__health__"] ?? HEALTH_OK);
    }
    if (path.includes("/wizard-config")) {
      return jsonResponse(200, routes["__config__"] ?? WIZARD_CONFIG);
    }
    if (path.includes("/runs?") || path.endsWith("/runs")) {
      return jsonResponse(200, routes["__runs__"] ?? RUNS_EMPTY);
    }
    return jsonResponse(404, { detail: `no mock for ${path}` });
  });
}

describe("Agent wizard page", () => {
  beforeEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    push.mockClear();
  });
  afterEach(() => {
    cleanup();
  });

  it("renders wizard controls (query, chips, sources, settings, run button)", async () => {
    vi.stubGlobal("fetch", mockFetch({}));

    render(React.createElement(AgentWizardPage));

    await waitFor(() => {
      expect(screen.getByTestId("agent-query")).toBeTruthy();
    });
    expect(screen.getByTestId("example-chips")).toBeTruthy();
    expect(screen.getByTestId("source-checkboxes")).toBeTruthy();
    expect(screen.getByTestId("depth-select")).toBeTruthy();
    expect(screen.getByTestId("time-range-select")).toBeTruthy();
    expect(screen.getByTestId("max-documents")).toBeTruthy();
    expect(screen.getByTestId("run-agent-button")).toBeTruthy();
    expect(screen.getByTestId("stepper")).toBeTruthy();
  });

  it("example chips fill the query textarea", async () => {
    vi.stubGlobal("fetch", mockFetch({}));

    render(React.createElement(AgentWizardPage));
    await waitFor(() => {
      expect(screen.getByTestId("agent-query")).toBeTruthy();
    });

    const chip = screen.getByRole("button", { name: "Lithium extraction techniques" });
    fireEvent.click(chip);
    expect((screen.getByTestId("agent-query") as HTMLTextAreaElement).value).toBe(
      "Lithium extraction techniques",
    );
  });

  it("run button is disabled while the query is empty", async () => {
    vi.stubGlobal("fetch", mockFetch({}));

    render(React.createElement(AgentWizardPage));
    await waitFor(() => {
      expect(screen.getByTestId("run-agent-button")).toBeTruthy();
    });

    expect((screen.getByTestId("run-agent-button") as HTMLButtonElement).disabled).toBe(true);
  });

  it("run button is disabled in flight while retrieve is pending", async () => {
    let resolveRetrieve: ((value: FetchResult) => void) | undefined;
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.includes("/retrieve") && init?.method === "POST") {
        return new Promise<FetchResult>((resolve) => {
          resolveRetrieve = resolve;
        }) as unknown as ReturnType<typeof fetch>;
      }
      if (url.includes("/health")) return jsonResponse(200, HEALTH_OK);
      if (url.includes("/wizard-config")) return jsonResponse(200, WIZARD_CONFIG);
      if (url.includes("/runs")) return jsonResponse(200, RUNS_EMPTY);
      return jsonResponse(404, {});
    });
    vi.stubGlobal("fetch", fetchMock);

    render(React.createElement(AgentWizardPage));
    await waitFor(() => {
      expect(screen.getByTestId("agent-query")).toBeTruthy();
    });

    fireEvent.change(screen.getByTestId("agent-query"), {
      target: { value: "lithium" },
    });
    const button = screen.getByTestId("run-agent-button") as HTMLButtonElement;
    expect(button.disabled).toBe(false);
    fireEvent.click(button);

    await waitFor(() => {
      expect(screen.getByTestId("run-agent-button")).toBeTruthy();
    });
    const inFlight = screen.getByTestId("run-agent-button") as HTMLButtonElement;
    expect(inFlight.disabled).toBe(true);
    expect(inFlight.textContent).toContain("Running");

    const finish = resolveRetrieve;
    expect(finish).toBeTypeOf("function");
    finish?.(jsonResponse(200, { run_id: "abc", query: "lithium", total_retrieved: 1 }));
    await waitFor(() => {
      expect(push).toHaveBeenCalledWith("/agent/runs/abc");
    });
  });

  it("stepper marks steps 3-5 as coming in a later phase", async () => {
    vi.stubGlobal("fetch", mockFetch({}));
    render(React.createElement(AgentWizardPage));
    await waitFor(() => {
      expect(screen.getByTestId("stepper")).toBeTruthy();
    });
    expect(screen.getByTestId("step-3").textContent).toContain("Coming in a later phase.");
    expect(screen.getByTestId("step-4").textContent).toContain("Coming in a later phase.");
    expect(screen.getByTestId("step-5").textContent).toContain("Coming in a later phase.");
  });
});

describe("Agent run result page", () => {
  beforeEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    push.mockClear();
  });
  afterEach(() => {
    cleanup();
  });

  it("shows the verbatim What this result does NOT show notice", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch({
        __run__: {
          run_id: "aa79fee9-9a1a-44d4-8233-39f59c2d9b07",
          query: "Lithium extraction techniques",
          sources: ["paper"],
          depth: "standard",
          time_range: "10y",
          max_documents: 100,
          include_visualizations: true,
          created_at: "2026-09-24T10:00:00+00:00",
          status: "succeeded",
          document_count: 1,
          documents: [
            {
              id: "d1",
              title: "Lithium extraction",
              document_type: "paper",
              source: "openalex",
              publication_date: "2025-01-01",
              source_url: null,
            },
          ],
          filters_applied: {},
          _via: "main_platform",
        },
        __grouping__: {
          by_document_type: { paper: 1 },
          by_year: { "2025": 1 },
          by_source: { openalex: 1 },
          by_mineral: [{ name: "lithium", document_count: 1 }],
          by_technologies: [],
          document_count: 1,
          grouping_method: "postgres_group_by",
          _via: "main_platform",
        },
      }),
    );

    render(React.createElement(AgentRunResultPage));

    await waitFor(() => {
      expect(screen.getByTestId("no-synthesis-notice")).toBeTruthy();
    });
    const notice = screen.getByTestId("no-synthesis-notice").textContent ?? "";
    expect(notice).toContain("What this result does NOT show");
    expect(notice).toContain("does not contain synthesized");
  });

  it("does not render any Download PDF control", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch({
        __run__: {
          run_id: "aa79fee9-9a1a-44d4-8233-39f59c2d9b07",
          query: "q",
          sources: [],
          depth: "standard",
          time_range: "10y",
          max_documents: 100,
          include_visualizations: false,
          created_at: "2026-09-24T10:00:00+00:00",
          status: "succeeded",
          document_count: 0,
          documents: [],
          filters_applied: {},
          _via: "main_platform",
        },
        __grouping__: {
          by_document_type: {},
          by_year: {},
          by_source: {},
          by_mineral: [],
          by_technologies: [],
          document_count: 0,
          grouping_method: "postgres_group_by",
          _via: "main_platform",
        },
      }),
    );

    const { container } = render(React.createElement(AgentRunResultPage));
    await waitFor(() => {
      expect(screen.getByTestId("no-synthesis-notice")).toBeTruthy();
    });
    const text = container.textContent ?? "";
    expect(text.toLowerCase()).not.toContain("download pdf");
    expect(text.toLowerCase()).not.toContain("download report");
    expect(screen.queryByTestId("export-json")).toBeTruthy();
    expect(screen.queryByTestId("rerun-button")).toBeTruthy();
  });
});

describe("Agent sub-pages (retained)", () => {
  beforeEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });
  afterEach(() => {
    cleanup();
  });

  it("patterns list renders the empty state when items == []", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        jsonResponse(200, {
          status_filter: "pending",
          count: 0,
          total: 0,
          items: [],
          _via: "intelligent_layer",
        }),
      ),
    );

    render(React.createElement(AgentPatternsPage));

    await waitFor(() => {
      expect(screen.getByTestId("patterns-empty")).toBeTruthy();
    });
    expect(screen.getByTestId("patterns-empty").textContent).toContain("Pending");
  });

  it("patterns detail renders the confidence breakdown from a fixture response", async () => {
    const fixture = {
      id: "aa79fee9-9a1a-44d4-8233-39f59c2d9b07",
      mineral_name: "Mica",
      place_name: "Hazaribagh",
      confidence_score: 0.7692,
      status: "pending",
      source_count: 2,
      correlation_method: "place_and_mineral_join",
      confidence_breakdown: {
        source_reliability: 0.775,
        extraction_confidence: 0.9,
        cross_source_agreement: 0.6667,
        n_sources: 2,
        weights: {
          source_reliability: 0.3,
          extraction_confidence: 0.3,
          cross_source_agreement: 0.4,
        },
      },
      supporting_documents: [],
      contradicting_documents: [],
      _via: "intelligent_layer",
    };

    vi.stubGlobal("fetch", vi.fn(async () => jsonResponse(200, fixture)));

    render(React.createElement(AgentPatternDetailPage));

    await waitFor(() => {
      expect(screen.getByTestId("confidence-breakdown")).toBeTruthy();
    });
    const table = screen.getByTestId("confidence-breakdown");
    expect(table.textContent).toContain("Source reliability");
    expect(table.textContent).toContain("0.775");
    expect(table.textContent).toContain("Cross-source agreement");
    expect(table.textContent).toContain("0.6667");
    expect(table.textContent).toContain("0.3");
  });

  it("cycles page renders the manual-trigger disclaimer verbatim", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        jsonResponse(200, { count: 0, items: [], _via: "intelligent_layer" }),
      ),
    );

    render(React.createElement(AgentCyclesPage));

    await waitFor(() => {
      expect(screen.getByTestId("manual-trigger-disclaimer")).toBeTruthy();
    });
    expect(screen.getByTestId("manual-trigger-disclaimer").textContent).toBe(
      "Manual cycle trigger. Continuous operation is a later phase.",
    );
  });
});
