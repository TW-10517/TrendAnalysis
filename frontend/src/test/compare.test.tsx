import { afterEach, describe, expect, test, vi } from "vitest"
import { render, screen, fireEvent, waitFor, cleanup, within } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { Layout } from "../components/Layout"
import { Compare } from "../pages/Compare"

const RATE = (k: number, n: number, value: number, low: number, high: number) =>
  ({ k, n, value, low, high })

const EMPTY_KPIS = {
  n_collected: 0,
  mention_rate: RATE(0, 0, 0, 0, 0),
  own_group_mention_rate: RATE(0, 0, 0, 0, 0),
  first_place_rate: RATE(0, 0, 0, 0, 0),
  average_score: 0,
  gpu_reading_rate: RATE(0, 0, 0, 0, 0),
  mention_rate_when_gpu: RATE(0, 0, 0, 0, 0),
  own_domain_citation_rate: RATE(0, 0, 0, 0, 0),
  cited_not_named: 0,
  ai_overview_display_rate: RATE(0, 0, 0, 0, 0),
  share_of_voice: [],
}

const CMP = {
  base: { months: ["2026-12"], kpis: EMPTY_KPIS, n: 50 },
  compare: { months: ["2026-11"], kpis: EMPTY_KPIS, n: 48 },
  diff: {
    mention_rate: { base: RATE(30, 50, 0.6, 0.46, 0.73), compare: RATE(18, 48, 0.375, 0.24, 0.52),
                    change: 0.225, p: 0.023, notable: true },
    first_place_rate: { base: RATE(10, 50, 0.2, 0.1, 0.33), compare: RATE(9, 48, 0.188, 0.09, 0.32),
                        change: 0.013, p: 0.9, notable: false },
  },
}

const BREAK_BASE = {
  by: "ai_id",
  breakdown: {
    A1: { ...EMPTY_KPIS, mention_rate: RATE(20, 30, 0.667, 0.48, 0.81) },
    A3: { ...EMPTY_KPIS, mention_rate: RATE(10, 20, 0.5, 0.29, 0.71) },
  },
}

const BREAK_CMP = {
  by: "ai_id",
  breakdown: {
    A1: { ...EMPTY_KPIS, mention_rate: RATE(12, 28, 0.429, 0.26, 0.61) },
    A4: { ...EMPTY_KPIS, mention_rate: RATE(6, 20, 0.3, 0.14, 0.52) },
  },
}

const RUNS = [
  { id: 1, month: "2026-11", collector_modes: { A1: "assisted", A3: "automatic" } },
  { id: 2, month: "2026-12", collector_modes: { A1: "assisted", A3: "assisted" } },
]

const DIFF = {
  month: "2026-12", compare_month: "2026-11",
  new: [{ url_canonical: "https://new.example/x", domain: "new.example", count: 4 }],
  dropped: [{ url_canonical: "https://old.example/y", domain: "old.example", count: 2 }],
}

function mock(impl: (url: string) => Promise<Response>) {
  globalThis.fetch = vi.fn(async (input) => impl(String(input))) as typeof fetch
}

function defaultMock() {
  mock(async (url) => {
    if (url.includes("/api/kpis/compare")) return new Response(JSON.stringify(CMP), { status: 200 })
    if (url.includes("/api/kpis/breakdown") && url.includes("2026-12"))
      return new Response(JSON.stringify(BREAK_BASE), { status: 200 })
    if (url.includes("/api/kpis/breakdown") && url.includes("2026-11"))
      return new Response(JSON.stringify(BREAK_CMP), { status: 200 })
    if (url.includes("/api/citations/diff")) return new Response(JSON.stringify(DIFF), { status: 200 })
    if (url.includes("/api/runs")) return new Response(JSON.stringify(RUNS), { status: 200 })
    return new Response("{}", { status: 200 })
  })
}

function renderAt() {
  return render(
    <MemoryRouter initialEntries={["/compare"]}>
      <Routes>
        <Route element={<Layout />}>
          <Route path="compare" element={<Compare />} />
        </Route>
      </Routes>
    </MemoryRouter>,
  )
}

function setFilterMonth(value: string) {
  // The FilterBar month select is inside a <label> whose text is "Month".
  const bar = screen.getByTestId("filter-bar")
  const sel = bar.querySelectorAll("select")[0] as HTMLSelectElement
  // Add the option if it isn't in the hard-coded list.
  if (!Array.from(sel.options).some((o) => o.value === value)) {
    const option = document.createElement("option")
    option.value = value
    option.textContent = value
    sel.appendChild(option)
  }
  fireEvent.change(sel, { target: { value } })
}

describe("Compare months screen", () => {
  const originalFetch = globalThis.fetch
  afterEach(() => { cleanup(); globalThis.fetch = originalFetch })

  test("asks for two months before fetching", async () => {
    const urls: string[] = []
    mock(async (url) => { urls.push(url); return new Response("[]", { status: 200 }) })
    renderAt()
    await screen.findByTestId("compare-month")
    expect(urls.some((u) => u.includes("/api/kpis/compare"))).toBe(false)
    expect(screen.getByText(/Set both months/)).toBeTruthy()
  })

  test("with both months, renders the KPI diff table and marks notable rows", async () => {
    defaultMock()
    renderAt()
    setFilterMonth("2026-12")
    fireEvent.change(screen.getByTestId("compare-month"), { target: { value: "2026-11" } })
    await waitFor(() => expect(screen.getByTestId("kpi-diff")).toBeTruthy())
    const row = screen.getByTestId("row-mention_rate")
    expect(within(row).getByText("60.0%")).toBeTruthy()
    expect(within(row).getByText("37.5%")).toBeTruthy()
    expect(screen.getByTestId("notable-mention_rate")).toBeTruthy()
    // first_place_rate is not notable (p > 0.05)
    expect(screen.queryByTestId("notable-first_place_rate")).toBeNull()
  })

  test("method-change banner appears when collector_modes differ between months", async () => {
    defaultMock()
    renderAt()
    setFilterMonth("2026-12")
    fireEvent.change(screen.getByTestId("compare-month"), { target: { value: "2026-11" } })
    await waitFor(() => expect(screen.getByTestId("method-change")).toBeTruthy())
    expect(screen.getByTestId("method-change").textContent).toContain("A3")
    expect(screen.getByTestId("method-change").textContent).toContain("automatic")
  })

  test("missing-AI markers list AIs that only appear in one month", async () => {
    defaultMock()
    renderAt()
    setFilterMonth("2026-12")
    fireEvent.change(screen.getByTestId("compare-month"), { target: { value: "2026-11" } })
    await waitFor(() => expect(screen.getByTestId("missing-ais")).toBeTruthy())
    const txt = screen.getByTestId("missing-ais").textContent ?? ""
    expect(txt).toContain("A3")  // in base only
    expect(txt).toContain("A4")  // in compare only
  })

  test("AI movers table sorts by absolute change", async () => {
    defaultMock()
    renderAt()
    setFilterMonth("2026-12")
    fireEvent.change(screen.getByTestId("compare-month"), { target: { value: "2026-11" } })
    await waitFor(() => expect(screen.getByTestId("ai-movers")).toBeTruthy())
    // A1 has a change (0.429 - 0.667 = -0.238); A3 only in base (no change); A4 only in compare (no change)
    const first = screen.getByTestId("ai-movers").querySelectorAll("tbody tr")[0]
    expect(first.textContent).toContain("A1")
  })

  test("URL diff lists new + dropped", async () => {
    defaultMock()
    renderAt()
    setFilterMonth("2026-12")
    fireEvent.change(screen.getByTestId("compare-month"), { target: { value: "2026-11" } })
    await waitFor(() => expect(screen.getByTestId("url-diff")).toBeTruthy())
    expect(within(screen.getByTestId("urls-new")).getByText("https://new.example/x")).toBeTruthy()
    expect(within(screen.getByTestId("urls-dropped")).getByText("https://old.example/y")).toBeTruthy()
  })
})
