import { afterEach, describe, expect, test, vi } from "vitest"
import { render, screen, fireEvent, waitFor, cleanup } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { Layout } from "../components/Layout"
import { Ask } from "../pages/Ask"

function renderAsk() {
  return render(
    <MemoryRouter initialEntries={["/ask"]}>
      <Routes>
        <Route element={<Layout />}>
          <Route path="ask" element={<Ask />} />
        </Route>
      </Routes>
    </MemoryRouter>,
  )
}

describe("Ask now", () => {
  const originalFetch = globalThis.fetch
  afterEach(() => {
    cleanup()
    globalThis.fetch = originalFetch
  })

  test("renders the question textarea, AI checkboxes and the Check button", () => {
    renderAsk()
    expect(screen.getByTestId("ask-question")).toBeTruthy()
    for (const id of ["A1", "A3", "A3b", "A4"]) {
      expect(screen.getByTestId(`ask-ai-${id}`)).toBeTruthy()
    }
    expect(screen.getByTestId("ask-check")).toBeTruthy()
  })

  test("Check fires POST /api/ask and renders brands + citations from the response", async () => {
    let seenBody: string | undefined
    globalThis.fetch = vi.fn(async (_input, init) => {
      seenBody = typeof init?.body === "string" ? init.body : undefined
      return new Response(
        JSON.stringify({
          question: "best gaming PC",
          results: [
            {
              ai_id: "A1",
              ai_name: "ChatGPT",
              status: "ok",
              status_reason: "",
              text: "GALLERIA XA7C is a strong choice. FRONTIER also competes.",
              model_name: "gpt-4o",
              web_search: "yes",
              citations: [
                { position: 1, url: "https://www.dospara.co.jp/x", site_name: "", title: "", placement: "body" },
              ],
              brands: [
                { brand: "GALLERIA", group: "own", rank: 1, recommended: true, top_pick: false, negative: false, score: 3, products: ["XA7C"] },
                { brand: "FRONTIER", group: "competitor", rank: 2, recommended: true, top_pick: false, negative: false, score: 2, products: [] },
              ],
              interpretation: "gpu",
              galleria_score: 3,
              galleria_rank: 1,
              own_group_score: 3,
              sentiment: "positive",
              own_domain_cited: true,
            },
          ],
        }),
        { status: 200, headers: { "content-type": "application/json" } },
      )
    }) as typeof fetch

    renderAsk()
    fireEvent.click(screen.getByTestId("ask-check"))
    await waitFor(() => expect(screen.getByTestId("ask-result-A1")).toBeTruthy())
    const card = screen.getByTestId("ask-result-A1")
    expect(card.textContent).toMatch(/ChatGPT/)
    expect(card.textContent).toMatch(/GALLERIA/)
    expect(card.textContent).toMatch(/FRONTIER/)
    expect(card.textContent).toMatch(/dospara\.co\.jp/)
    expect(seenBody && JSON.parse(seenBody)).toEqual({
      question: "ゲーミングPCのおすすめは?",
      ais: ["A1"],
    })
  })

  test("toggles AIs and sends them all in the payload", async () => {
    let seenBody = ""
    globalThis.fetch = vi.fn(async (_i, init) => {
      seenBody = String(init?.body ?? "")
      return new Response(JSON.stringify({ question: "q", results: [] }), { status: 200 })
    }) as typeof fetch
    renderAsk()
    fireEvent.click(screen.getByTestId("ask-ai-A3"))
    fireEvent.click(screen.getByTestId("ask-ai-A4"))
    fireEvent.click(screen.getByTestId("ask-check"))
    await waitFor(() => expect(seenBody).toContain("A3"))
    const payload = JSON.parse(seenBody)
    expect(new Set(payload.ais)).toEqual(new Set(["A1", "A3", "A4"]))
  })

  test("shows the status_reason when an AI returns blocked_captcha", async () => {
    globalThis.fetch = vi.fn(async () =>
      new Response(
        JSON.stringify({
          question: "q",
          results: [{ ai_id: "A4", ai_name: "Perplexity", status: "blocked_captcha", status_reason: "bot check detected" }],
        }),
        { status: 200 },
      ),
    ) as typeof fetch
    renderAsk()
    fireEvent.click(screen.getByTestId("ask-check"))
    await waitFor(() => expect(screen.getByTestId("ask-result-A4")).toBeTruthy())
    expect(screen.getByTestId("ask-result-A4").textContent).toMatch(/bot check detected/)
  })

  test("shows the error card when the backend 500s", async () => {
    globalThis.fetch = vi.fn(async () =>
      new Response("boom", { status: 500, statusText: "Internal Server Error" }),
    ) as typeof fetch
    renderAsk()
    fireEvent.click(screen.getByTestId("ask-check"))
    await waitFor(() => expect(screen.getByTestId("ask-error")).toBeTruthy())
  })

  test("Check is disabled when no AI is selected", () => {
    renderAsk()
    fireEvent.click(screen.getByTestId("ask-ai-A1")) // untick the default
    expect((screen.getByTestId("ask-check") as HTMLButtonElement).disabled).toBe(true)
  })
})
