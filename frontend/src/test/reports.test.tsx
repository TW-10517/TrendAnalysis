import { afterEach, describe, expect, test, vi } from "vitest"
import { render, screen, fireEvent, waitFor, cleanup, within } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { Layout } from "../components/Layout"
import { Reports } from "../pages/Reports"

const RUNS = [
  { id: 7, month: "2026-12", label: "december", status: "done" },
  { id: 6, month: "2026-11", label: "november", status: "done" },
]

const BUNDLE = {
  run_id: 7, month: "2026-12", generated_at: "2026-12-03T00:00:00Z",
  analyser: "rules v1 · dictionary v1 · model rules · prompt v1",
  summary: "Initial summary text.",
  items: {
    cover: { month: "2026-12", run_id: 7, collector_modes: { A1: "assisted" } },
    headline_kpis: {
      n: 50,
      galleria_mention_rate: { k: 30, n: 50, value: 0.6 },
      galleria_first_place_rate: { k: 10, n: 50, value: 0.2 },
      own_group_mention_rate: { k: 35, n: 50, value: 0.7 },
      own_group_first_place_rate: { k: 12, n: 50, value: 0.24 },
    },
    top_urls: [{ url_canonical: "https://a.example/x", domain: "a.example", count: 5 }],
    citation_types: { own: 2, third_party: 8 },
    brand_share: [
      { brand: "GALLERIA", n: 30, rate: 0.6 },
      { brand: "FRONTIER", n: 10, rate: 0.2 },
    ],
    risks: ["Low n for A3b", "Dospara citations below average"],
    methodology: { analyser: "rules v1", notes: "Wilson 95% range used." },
  },
}

const PUBLISHED = [
  { id: 42, run_id: 7, analysis_run_id: 1, compare_run_id: null,
    published_at: "2026-12-03T10:00:00", published_by: "qa",
    payload: { month: "2026-12", n: 50 } },
]

function mock(impl: (url: string, init?: RequestInit) => Promise<Response>) {
  globalThis.fetch = vi.fn(async (input, init) => impl(String(input), init)) as typeof fetch
}

function defaultMock(onCall?: (url: string, body: string | null) => void) {
  mock(async (url, init) => {
    onCall?.(url, init?.body ? String(init.body) : null)
    if (url.endsWith("/api/runs")) return new Response(JSON.stringify(RUNS), { status: 200 })
    if (url.includes("/api/runs/7/published")) return new Response(JSON.stringify(PUBLISHED), { status: 200 })
    if (url.includes("/api/runs/7/publish") && init?.method === "POST")
      return new Response(JSON.stringify({ id: 43 }), { status: 201 })
    if (url.includes("/api/reports/7/summary/draft") && init?.method === "POST")
      return new Response(JSON.stringify({ text: "AUTO-DRAFTED summary." }), { status: 200 })
    if (url.includes("/api/reports/7/summary") && init?.method === "PUT")
      return new Response(JSON.stringify({ text: "x" }), { status: 200 })
    if (url.includes("/api/reports/7")) return new Response(JSON.stringify(BUNDLE), { status: 200 })
    return new Response("{}", { status: 200 })
  })
}

function renderAt() {
  return render(
    <MemoryRouter initialEntries={["/reports"]}>
      <Routes>
        <Route element={<Layout />}>
          <Route path="reports" element={<Reports />} />
        </Route>
      </Routes>
    </MemoryRouter>,
  )
}

describe("Reports screen", () => {
  const originalFetch = globalThis.fetch
  afterEach(() => { cleanup(); globalThis.fetch = originalFetch })

  test("auto-selects the first run and renders headline KPIs + brand share + risks", async () => {
    defaultMock()
    renderAt()
    await waitFor(() => expect(screen.getByTestId("headline")).toBeTruthy())
    expect(within(screen.getByTestId("headline")).getByText("60.0%")).toBeTruthy()
    expect(within(screen.getByTestId("brand-share")).getByText("GALLERIA")).toBeTruthy()
    expect(within(screen.getByTestId("risks")).getByText(/Low n for A3b/)).toBeTruthy()
  })

  test("summary editor loads bundle.summary, draft button replaces it, Save PUTs", async () => {
    let putBody = ""
    defaultMock((url, body) => { if (url.includes("/summary") && !url.includes("draft")) putBody = body ?? "" })
    renderAt()
    const area = await waitFor(() => screen.getByTestId("summary-text") as HTMLTextAreaElement)
    await waitFor(() => expect(area.value).toBe("Initial summary text."))
    fireEvent.click(screen.getByTestId("draft"))
    await waitFor(() => expect(area.value).toBe("AUTO-DRAFTED summary."))
    fireEvent.click(screen.getByTestId("save-summary"))
    await waitFor(() => expect(putBody).toContain("AUTO-DRAFTED summary."))
  })

  test("PDF and PPTX links point at the backend endpoints", async () => {
    defaultMock()
    renderAt()
    const pdf = await waitFor(() => screen.getByTestId("dl-pdf") as HTMLAnchorElement)
    expect(pdf.getAttribute("href")).toBe("/api/reports/7/pdf")
    expect((screen.getByTestId("dl-pptx") as HTMLAnchorElement).getAttribute("href")).toBe("/api/reports/7/pptx")
  })

  test("Publish POSTs to /api/runs/{id}/publish with published_by", async () => {
    let publishBody = ""
    defaultMock((url, body) => { if (url.endsWith("/publish")) publishBody = body ?? "" })
    renderAt()
    await waitFor(() => expect(screen.getByTestId("headline")).toBeTruthy())
    fireEvent.click(screen.getByTestId("publish"))
    await waitFor(() => expect(publishBody).toContain("\"published_by\":\"dashboard\""))
  })

  test("published-history lists existing snapshots", async () => {
    defaultMock()
    renderAt()
    const hist = await waitFor(() => screen.getByTestId("published-history"))
    expect(hist.textContent).toContain("#42")
    expect(hist.textContent).toContain("qa")
  })
})
