import { afterEach, describe, expect, test, vi } from "vitest"
import { render, screen, fireEvent, waitFor, cleanup, within } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { Layout } from "../components/Layout"
import { Heatmap } from "../pages/Heatmap"

const QUESTIONS = [
  { id: "Q01", group: "A", display_order: 1, text: "ゲーミングPCのおすすめ", active: true, tags: [], version: 1, versions: 1 },
  { id: "Q02", group: "A", display_order: 2, text: "動画編集PC", active: true, tags: [], version: 1, versions: 1 },
  { id: "Q99", group: "C", display_order: 99, text: "retired", active: false, tags: [], version: 1, versions: 1 },
]

const emptyRate = { k: 0, n: 0, value: 0, low: 0, high: 0 }
const K = (k: number, n: number) => ({ k, n, value: n ? k / n : 0, low: 0, high: 1 })
const KPIS_SHELL = (overrides: Record<string, unknown> = {}) => ({
  n_collected: 10,
  mention_rate: emptyRate, own_group_mention_rate: emptyRate, first_place_rate: emptyRate,
  average_score: 0, gpu_reading_rate: emptyRate, mention_rate_when_gpu: emptyRate,
  own_domain_citation_rate: emptyRate, cited_not_named: 0, ai_overview_display_rate: emptyRate,
  share_of_voice: [] as { brand: string; answers: number; share: number }[],
  ...overrides,
})

function mock(impl: (url: string) => Promise<Response>) {
  globalThis.fetch = vi.fn(async (input) => impl(String(input))) as typeof fetch
}

function renderAt(path: "heatmap") {
  return render(
    <MemoryRouter initialEntries={[`/${path}`]}>
      <Routes>
        <Route element={<Layout />}>
          <Route path="heatmap" element={<Heatmap />} />
        </Route>
      </Routes>
    </MemoryRouter>,
  )
}

describe("Heatmap screen", () => {
  const originalFetch = globalThis.fetch
  afterEach(() => { cleanup(); globalThis.fetch = originalFetch })

  test("fans one breakdown call per AI and renders active questions only", async () => {
    const urls: string[] = []
    mock(async (url) => {
      urls.push(url)
      if (url.includes("/api/questions")) return new Response(JSON.stringify(QUESTIONS), { status: 200 })
      if (url.includes("/api/kpis/breakdown")) {
        const params = new URL(url, "http://x").searchParams
        const ai = params.get("ai")
        const brkdown: Record<string, ReturnType<typeof KPIS_SHELL>> = {
          Q01: KPIS_SHELL({ mention_rate: K(ai === "A1" ? 8 : 3, 10) }),
          Q02: KPIS_SHELL({ mention_rate: K(1, 10) }),
        }
        return new Response(JSON.stringify({ by: "question_id", breakdown: brkdown }), { status: 200 })
      }
      return new Response("[]", { status: 200 })
    })
    renderAt("heatmap")
    await waitFor(() => expect(screen.getByTestId("row-Q01")).toBeTruthy())
    const ais = new Set(urls
      .filter((u) => u.includes("/api/kpis/breakdown"))
      .map((u) => new URL(u, "http://x").searchParams.get("ai"))
      .filter((x): x is string => !!x))
    expect(ais).toEqual(new Set(["A1", "A3", "A3b", "A4"]))
    // retired question not rendered
    expect(screen.queryByTestId("row-Q99")).toBeNull()
    // A1 cell for Q01 shows 80%
    const q01 = screen.getByTestId("row-Q01")
    expect(within(q01).getByText(/80%/)).toBeTruthy()
  })

  test("metric switch changes rendered rate", async () => {
    mock(async (url) => {
      if (url.includes("/api/questions")) return new Response(JSON.stringify(QUESTIONS), { status: 200 })
      const brkdown: Record<string, ReturnType<typeof KPIS_SHELL>> = {
        Q01: KPIS_SHELL({ mention_rate: K(8, 10), first_place_rate: K(2, 10) }),
        Q02: KPIS_SHELL({ mention_rate: K(0, 10), first_place_rate: K(0, 10) }),
      }
      return new Response(JSON.stringify({ by: "question_id", breakdown: brkdown }), { status: 200 })
    })
    renderAt("heatmap")
    await waitFor(() => expect(screen.getByTestId("row-Q01")).toBeTruthy())
    expect(within(screen.getByTestId("row-Q01")).getAllByText(/80%/).length).toBeGreaterThan(0)
    fireEvent.change(screen.getByTestId("metric-select"), { target: { value: "first_place_rate" } })
    await waitFor(() => {
      expect(within(screen.getByTestId("row-Q01")).getAllByText(/20%/).length).toBeGreaterThan(0)
    })
  })
})

