import { afterEach, beforeEach, describe, expect, test, vi } from "vitest"
import { render, screen, waitFor, cleanup, within } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { Layout } from "../components/Layout"
import { Overview } from "../pages/Overview"

type Rate = { k: number; n: number; value: number | null; low: number | null; high: number | null }
const rate = (v: number, k = 10, n = 20): Rate => ({ k, n, value: v, low: v - 0.05, high: v + 0.05 })

const KPIS = {
  n_rows: 25,
  n_collected: 20,
  kpis: {
    n_collected: 20,
    mention_rate: rate(0.462),
    own_group_mention_rate: rate(0.52),
    first_place_rate: rate(0.21),
    average_score: 1.8,
    gpu_reading_rate: rate(0.6),
    mention_rate_when_gpu: rate(0.58),
    own_domain_citation_rate: rate(0.34),
    cited_not_named: 3,
    ai_overview_display_rate: rate(0.9),
    share_of_voice: [
      { brand: "GALLERIA", answers: 12, share: 0.4 },
      { brand: "FRONTIER", answers: 6, share: 0.2 },
      { brand: "mouse", answers: 3, share: 0.1 },
    ],
  },
}

const BY_AI = {
  by: "ai_id",
  breakdown: {
    A1: KPIS.kpis,
    A3: { ...KPIS.kpis, mention_rate: rate(0.5), first_place_rate: rate(0.3) },
  },
}

const TOP = [
  { url_canonical: "https://www.dospara.co.jp/x", domain: "www.dospara.co.jp", count: 5 },
  { url_canonical: "https://example.com/a", domain: "example.com", count: 3 },
]

function mockFetch(responses: Record<string, unknown>) {
  return vi.fn(async (input: string | URL | Request) => {
    const url = String(input)
    for (const [path, body] of Object.entries(responses)) {
      if (url.includes(path)) {
        return new Response(JSON.stringify(body), { status: 200, headers: { "content-type": "application/json" } })
      }
    }
    return new Response("not found", { status: 404 })
  })
}

function renderOverview() {
  return render(
    <MemoryRouter initialEntries={["/"]}>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Overview />} />
        </Route>
      </Routes>
    </MemoryRouter>,
  )
}

describe("Overview", () => {
  const originalFetch = globalThis.fetch
  afterEach(() => {
    cleanup()
    globalThis.fetch = originalFetch
  })

  describe("with data", () => {
    beforeEach(() => {
      globalThis.fetch = mockFetch({
        "/kpis/breakdown": BY_AI,
        "/kpis": KPIS,
        "/citations/top": TOP,
      }) as typeof fetch
    })

    test("renders 5 KPI cards with values from the API", async () => {
      renderOverview()
      await waitFor(() => expect(screen.getByTestId("kpi-row")).toBeTruthy())
      const row = screen.getByTestId("kpi-row")
      expect(row.querySelectorAll("[data-testid='kpi-card']").length).toBe(5)
      expect(within(row).getAllByText("46.2%").length).toBeGreaterThan(0)
      expect(screen.getByText(/n = 20 answers collected/)).toBeTruthy()
    })

    test("renders the by-AI breakdown and brand share", async () => {
      renderOverview()
      await waitFor(() => expect(screen.getByTestId("by-ai")).toBeTruthy())
      const byAi = screen.getByTestId("by-ai")
      expect(within(byAi).getByText("ChatGPT")).toBeTruthy()
      expect(within(byAi).getByText("AI Overview")).toBeTruthy()
      const share = screen.getByTestId("brand-share")
      expect(share.textContent).toMatch(/GALLERIA/)
      expect(share.textContent).toMatch(/FRONTIER/)
    })

    test("brand share hide-own filter drops GALLERIA from the bars", async () => {
      const { fireEvent } = await import("@testing-library/react")
      renderOverview()
      await waitFor(() => expect(screen.getByTestId("brand-share")).toBeTruthy())
      // GALLERIA bar is a div with title="GALLERIA"; the checkbox label also mentions
      // GALLERIA, so match on the bar anchor, not on card textContent.
      expect(screen.getByTestId("brand-share").querySelector('[title="GALLERIA"]')).not.toBeNull()
      fireEvent.click(screen.getByTestId("hide-own"))
      expect(screen.getByTestId("brand-share").querySelector('[title="GALLERIA"]')).toBeNull()
      expect(screen.getByTestId("brand-share").querySelector('[title="FRONTIER"]')).not.toBeNull()
    })

    test("per-AI matrix button expands a brand × AI table", async () => {
      const { fireEvent } = await import("@testing-library/react")
      renderOverview()
      await waitFor(() => expect(screen.getByTestId("brand-share")).toBeTruthy())
      expect(screen.queryByTestId("per-ai-matrix")).toBeNull()
      fireEvent.click(screen.getByTestId("toggle-matrix"))
      await waitFor(() => expect(screen.getByTestId("per-ai-matrix")).toBeTruthy())
    })

    test("picks up Dospara citations and shows the top URLs table", async () => {
      renderOverview()
      await waitFor(() => expect(screen.getByTestId("dospara-cites")).toBeTruthy())
      expect(screen.getByTestId("dospara-cites").textContent).toMatch(/dospara\.co\.jp/)
      expect(screen.getByText("Top cited URLs")).toBeTruthy()
    })

    test("warns in Risk alerts when AIs are missing or n is low", async () => {
      renderOverview()
      await waitFor(() => expect(screen.getByTestId("risk-alerts")).toBeTruthy())
      const alerts = screen.getByTestId("risk-alerts").textContent ?? ""
      expect(alerts).toMatch(/Only 20 answers/)
      expect(alerts).toMatch(/AI Mode|Perplexity/)
      expect(alerts).toMatch(/cited but GALLERIA not named/)
    })
  })

  test("shows the no-data alert when the backend returns zero rows", async () => {
    globalThis.fetch = mockFetch({
      "/kpis/breakdown": { by: "ai_id", breakdown: {} },
      "/kpis": { n_rows: 0, n_collected: 0, kpis: { ...KPIS.kpis, n_collected: 0, share_of_voice: [] } },
      "/citations/top": [],
    }) as typeof fetch
    renderOverview()
    await waitFor(() => expect(screen.getByTestId("risk-alerts")).toBeTruthy())
    expect(screen.getByTestId("risk-alerts").textContent).toMatch(/No collected answers/)
  })

  test("renders an error box when the backend 500s", async () => {
    globalThis.fetch = vi.fn(async () =>
      new Response("boom", { status: 500, statusText: "Internal Server Error" }),
    ) as typeof fetch
    renderOverview()
    await waitFor(() => expect(screen.getByTestId("error")).toBeTruthy())
  })
})
