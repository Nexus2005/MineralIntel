import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import React from "react";

import AgentOverviewPage from "@/app/agent/page";
import AgentPatternsPage from "@/app/agent/patterns/page";
import AgentPatternDetailPage from "@/app/agent/patterns/[id]/page";
import AgentCyclesPage from "@/app/agent/cycles/page";

vi.mock("next/navigation", () => ({
  useParams: () => ({ id: "aa79fee9-9a1a-44d4-8233-39f59c2d9b07" }),
  usePathname: () => "/agent",
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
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

describe("Agent pages", () => {
  beforeEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("overview renders the unreachable state when the health call fails", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        jsonResponse(503, {
          error: {
            code: "intelligent_layer_unreachable",
            message: "Intelligent Layer is unreachable",
            detail: "ConnectError: connection refused",
          },
        }),
      ),
    );

    render(React.createElement(AgentOverviewPage));

    await waitFor(() => {
      expect(screen.getByTestId("agent-unreachable")).toBeTruthy();
    });
    expect(screen.getByText("Agent service unreachable")).toBeTruthy();
    expect(screen.getByTestId("agent-unreachable-detail").textContent).toContain(
      "connection refused",
    );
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

    vi.stubGlobal(
      "fetch",
      vi.fn(async () => jsonResponse(200, fixture)),
    );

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
