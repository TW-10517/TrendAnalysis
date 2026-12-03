import { afterEach, describe, expect, test, vi } from "vitest"
import { render, screen, fireEvent, waitFor, cleanup, within } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { Layout } from "../components/Layout"
import { Responses } from "../pages/Responses"

const ITEMS = [
  { id: 1, run_id: 1, ai_id: "A1", question_id: "Q01", question_group: "A",
    question_text: "ゲーミングPC おすすめ", attempt: 1, status: "ok",
    collector_mode: "assisted", collected_at: "2026-12-02T10:30:00" },
  { id: 2, run_id: 1, ai_id: "A3", question_id: "Q02", question_group: "B",
    question_text: "動画編集向けPC", attempt: 1, status: "not_shown",
    collector_mode: "automatic", collected_at: "2026-12-02T10:31:00" },
]

const DETAIL = {
  ...ITEMS[0],
  text: "GALLERIA XA7C-R47 is a strong gaming PC.",
  citations: [{ position: 1, url_canonical: "https://www.dospara.co.jp/x",
                url_raw: "https://www.dospara.co.jp/x", domain: "dospara.co.jp",
                title: "", placement: "body", citation_type: "own" }],
  label: { interpretation: "gpu", galleria_score: 2, own_group_score: 2,
           galleria_rank: 1, own_domain_cited: true, sentiment: "neutral", needs_review: false },
  brands: [{ brand: "GALLERIA", rank: 1, recommended: true, score: 3, products: [] }],
}

function mock(impl: (url: string, init?: RequestInit) => Promise<Response>) {
  globalThis.fetch = vi.fn(async (input, init) => impl(String(input), init)) as typeof fetch
}

function defaultMock(onPost?: (url: string, body: string) => void) {
  mock(async (url, init) => {
    if (init?.method === "POST") {
      onPost?.(url, String(init.body))
      return new Response("{}", { status: 201 })
    }
    if (url.includes("/api/responses/1")) return new Response(JSON.stringify(DETAIL), { status: 200 })
    if (url.includes("/api/responses")) {
      const filteredItems = url.includes("status=not_shown") ? [ITEMS[1]]
        : url.includes("needs_review=true") ? [] : ITEMS
      return new Response(JSON.stringify({ total: filteredItems.length, limit: 50, offset: 0, items: filteredItems }), { status: 200 })
    }
    return new Response("{}", { status: 200 })
  })
}

function renderAt() {
  return render(
    <MemoryRouter initialEntries={["/responses"]}>
      <Routes>
        <Route element={<Layout />}>
          <Route path="responses" element={<Responses />} />
        </Route>
      </Routes>
    </MemoryRouter>,
  )
}

describe("Response explorer screen", () => {
  const originalFetch = globalThis.fetch
  afterEach(() => { cleanup(); globalThis.fetch = originalFetch })

  test("lists responses and auto-selects the first for detail", async () => {
    defaultMock()
    renderAt()
    await waitFor(() => expect(screen.getByTestId("response-row-1")).toBeTruthy())
    await waitFor(() => expect(screen.getByTestId("response-detail")).toBeTruthy())
    expect(screen.getByTestId("detail-text").textContent).toContain("GALLERIA")
    expect(within(screen.getByTestId("detail-brands")).getByText("GALLERIA")).toBeTruthy()
  })

  test("queue tab 'Not shown' adds status=not_shown to the query", async () => {
    const urls: string[] = []
    const detail2 = { ...DETAIL, id: 2, ai_id: "A3", question_id: "Q02",
                       text: "", citations: [], label: null, brands: [] }
    mock(async (url) => {
      urls.push(url)
      if (url.match(/\/api\/responses\/1(\?|$)/)) return new Response(JSON.stringify(DETAIL), { status: 200 })
      if (url.match(/\/api\/responses\/2(\?|$)/)) return new Response(JSON.stringify(detail2), { status: 200 })
      if (url.includes("status=not_shown"))
        return new Response(JSON.stringify({ total: 1, limit: 50, offset: 0, items: [ITEMS[1]] }), { status: 200 })
      return new Response(JSON.stringify({ total: 2, limit: 50, offset: 0, items: ITEMS }), { status: 200 })
    })
    renderAt()
    await waitFor(() => expect(screen.getByTestId("response-row-1")).toBeTruthy())
    fireEvent.click(screen.getByTestId("queue-not_shown"))
    await waitFor(() => expect(urls.some((u) => u.includes("status=not_shown"))).toBe(true))
    await waitFor(() => expect(screen.getByTestId("response-row-2")).toBeTruthy())
  })

  test("queue tab 'Needs review' adds needs_review=true", async () => {
    const urls: string[] = []
    mock(async (url) => {
      urls.push(url)
      if (url.includes("/api/responses/1")) return new Response(JSON.stringify(DETAIL), { status: 200 })
      if (url.includes("needs_review=true"))
        return new Response(JSON.stringify({ total: 0, limit: 50, offset: 0, items: [] }), { status: 200 })
      return new Response(JSON.stringify({ total: 2, limit: 50, offset: 0, items: ITEMS }), { status: 200 })
    })
    renderAt()
    await waitFor(() => expect(screen.getByTestId("response-row-1")).toBeTruthy())
    fireEvent.click(screen.getByTestId("queue-needs_review"))
    await waitFor(() => expect(urls.some((u) => u.includes("needs_review=true"))).toBe(true))
  })

  test("editing interpretation + Save posts to /api/overrides with response natural_key", async () => {
    let body = ""
    defaultMock((url, b) => { if (url.endsWith("/api/overrides")) body = b })
    renderAt()
    await waitFor(() => expect(screen.getByTestId("label-editor")).toBeTruthy())
    const select = screen.getByTestId("edit-interpretation") as HTMLSelectElement
    fireEvent.change(select, { target: { value: "npu" } })
    fireEvent.click(screen.getByTestId("save-interpretation"))
    await waitFor(() => expect(body).toContain("\"natural_key\":\"response:1\""))
    const parsed = JSON.parse(body)
    expect(parsed.field).toBe("interpretation")
    expect(parsed.value).toBe("npu")
    expect(parsed.target).toBe("response_label")
  })

  test("editing galleria_score Save button enables only when changed", async () => {
    defaultMock()
    renderAt()
    await waitFor(() => expect(screen.getByTestId("label-editor")).toBeTruthy())
    const save = screen.getByTestId("save-galleria-score") as HTMLButtonElement
    expect(save.disabled).toBe(true)
    fireEvent.change(screen.getByTestId("edit-galleria-score"), { target: { value: "3" } })
    expect(save.disabled).toBe(false)
  })

  test("detail panel shows screenshot via /api/responses/{id}/screenshot", async () => {
    defaultMock()
    renderAt()
    const img = await waitFor(() => screen.getByTestId("detail-screenshot") as HTMLImageElement)
    expect(img.getAttribute("src")).toBe("/api/responses/1/screenshot")
  })

  test("raw HTML is not used — the answer renders through the text node, not dangerouslySetInnerHTML", async () => {
    const htmlDetail = { ...DETAIL, text: "<script>alert(1)</script> normal text with GALLERIA" }
    mock(async (url) => {
      if (url.includes("/api/responses/1")) return new Response(JSON.stringify(htmlDetail), { status: 200 })
      return new Response(JSON.stringify({ total: 1, limit: 50, offset: 0, items: [ITEMS[0]] }), { status: 200 })
    })
    renderAt()
    const box = await waitFor(() => screen.getByTestId("detail-text"))
    expect(box.innerHTML).not.toContain("<script>")
    expect(box.querySelector("script")).toBeNull()
    expect(box.textContent).toContain("<script>")  // the text is visible as literal text
  })
})
