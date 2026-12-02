import { afterEach, describe, expect, test, vi } from "vitest"
import { render, screen, fireEvent, waitFor, cleanup, within } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { Layout } from "../components/Layout"
import { RunSurvey } from "../pages/RunSurvey"

const RUNS = [
  { id: 7, month: "2026-12", label: "december", status: "collecting",
    collector_modes: { A1: "assisted", A4: "automatic" },
    started_at: "2026-12-01T00:00:00Z", ended_at: null, responses: 10, ok: 8 },
]
const AIS = [
  { id: "A1", name: "ChatGPT", kind: "consumer_page", allowed_modes: ["assisted"], display_order: 1 },
  { id: "A4", name: "Perplexity", kind: "consumer_page", allowed_modes: ["assisted", "automatic"], display_order: 4 },
]
const QUESTIONS = [
  { id: "Q01", group: "A", text: "ゲーミングPCのおすすめは?", active: true, display_order: 1 },
]
const PROGRESS = {
  run_id: 7, status: "collecting",
  responses_by_ai: { A1: 5 }, ok_by_ai: { A1: 4 },
  per_ai: { A1: { total: 21, done: 5, failed: 1 }, A4: { total: 21, done: 0, failed: 0 } },
  running: true, current: { ai_id: "A1", key: "A1-Q01-1", mode: "automatic" },
}

function mock(impl: (url: string, init?: RequestInit) => Promise<Response>) {
  globalThis.fetch = vi.fn(async (input, init) => impl(String(input), init)) as typeof fetch
}

function defaultMock() {
  mock(async (url) => {
    if (url.endsWith("/api/runs")) return new Response(JSON.stringify(RUNS), { status: 200 })
    if (url.endsWith("/api/settings/ai-targets")) return new Response(JSON.stringify(AIS), { status: 200 })
    if (url.endsWith("/api/questions")) return new Response(JSON.stringify(QUESTIONS), { status: 200 })
    if (url.endsWith("/api/runs/7/progress")) return new Response(JSON.stringify(PROGRESS), { status: 200 })
    return new Response("{}", { status: 200 })
  })
}

function renderAt() {
  return render(
    <MemoryRouter initialEntries={["/run"]}>
      <Routes>
        <Route element={<Layout />}>
          <Route path="run" element={<RunSurvey />} />
        </Route>
      </Routes>
    </MemoryRouter>,
  )
}

describe("Run survey screen", () => {
  const originalFetch = globalThis.fetch
  afterEach(() => { cleanup(); globalThis.fetch = originalFetch })

  test("lists runs and auto-selects the first", async () => {
    defaultMock()
    renderAt()
    await waitFor(() => expect(screen.getByTestId("run-row-7")).toBeTruthy())
    expect(screen.getByTestId("run-detail")).toBeTruthy()
    await waitFor(() => {
      const row = screen.getByTestId("progress-A1")
      expect(within(row).getByText("5/21")).toBeTruthy()
    })
  })

  test("shows current-item banner from progress", async () => {
    defaultMock()
    renderAt()
    await waitFor(() => expect(screen.getByTestId("current-item")).toBeTruthy())
    expect(screen.getByTestId("current-item").textContent).toContain("A1-Q01-1")
  })

  test("Start posts to /api/runs/{id}/start", async () => {
    const seen: string[] = []
    mock(async (url, init) => {
      if (init?.method === "POST") { seen.push(url); return new Response("{\"ok\":true}", { status: 200 }) }
      if (url.endsWith("/api/runs")) return new Response(JSON.stringify(RUNS), { status: 200 })
      if (url.endsWith("/api/runs/7/progress")) return new Response(JSON.stringify(PROGRESS), { status: 200 })
      return new Response("[]", { status: 200 })
    })
    renderAt()
    await waitFor(() => expect(screen.getByTestId("run-start")).toBeTruthy())
    fireEvent.click(screen.getByTestId("run-start"))
    await waitFor(() => expect(seen.some((u) => u.endsWith("/api/runs/7/start"))).toBe(true))
  })

  test("Capture now POSTs to assisted/capture with the selected AI", async () => {
    let body = ""
    mock(async (url, init) => {
      if (init?.method === "POST" && url.endsWith("/api/runs/7/assisted/capture")) {
        body = String(init.body); return new Response("{}", { status: 200 })
      }
      if (url.endsWith("/api/runs")) return new Response(JSON.stringify(RUNS), { status: 200 })
      if (url.endsWith("/api/runs/7/progress")) return new Response(JSON.stringify(PROGRESS), { status: 200 })
      if (url.endsWith("/api/settings/ai-targets")) return new Response(JSON.stringify(AIS), { status: 200 })
      return new Response("[]", { status: 200 })
    })
    renderAt()
    await waitFor(() => expect(screen.getByTestId("assisted-panel")).toBeTruthy())
    fireEvent.click(screen.getByTestId("assisted-capture"))
    await waitFor(() => expect(body).toContain("\"ai_id\":\"A1\""))
  })

  test("New run dialog posts /api/runs with month, modes and question_ids", async () => {
    let body = ""
    mock(async (url, init) => {
      if (init?.method === "POST" && url.endsWith("/api/runs")) {
        body = String(init.body); return new Response(JSON.stringify({ id: 99 }), { status: 201 })
      }
      if (url.endsWith("/api/runs")) return new Response(JSON.stringify(RUNS), { status: 200 })
      if (url.endsWith("/api/settings/ai-targets")) return new Response(JSON.stringify(AIS), { status: 200 })
      if (url.endsWith("/api/questions")) return new Response(JSON.stringify(QUESTIONS), { status: 200 })
      if (url.endsWith("/api/runs/7/progress")) return new Response(JSON.stringify(PROGRESS), { status: 200 })
      return new Response("[]", { status: 200 })
    })
    renderAt()
    await waitFor(() => expect(screen.getByTestId("run-row-7")).toBeTruthy())
    fireEvent.click(screen.getByTestId("run-new"))
    await waitFor(() => expect(screen.getByTestId("create-run")).toBeTruthy())
    fireEvent.change(screen.getByTestId("new-month"), { target: { value: "2027-01" } })
    fireEvent.click(screen.getByTestId("create-submit"))
    await waitFor(() => expect(body).toContain("2027-01"))
    const parsed = JSON.parse(body)
    expect(parsed.question_ids).toContain("Q01")
    expect(parsed.modes.A1).toBe("assisted")
  })

  test("Agent import dialog sends the folder path", async () => {
    let body = ""
    mock(async (url, init) => {
      if (init?.method === "POST" && url.endsWith("/api/runs/7/import-agent")) {
        body = String(init.body); return new Response("{}", { status: 200 })
      }
      if (url.endsWith("/api/runs")) return new Response(JSON.stringify(RUNS), { status: 200 })
      if (url.endsWith("/api/runs/7/progress")) return new Response(JSON.stringify(PROGRESS), { status: 200 })
      return new Response("[]", { status: 200 })
    })
    renderAt()
    await waitFor(() => expect(screen.getByTestId("run-import-agent")).toBeTruthy())
    fireEvent.click(screen.getByTestId("run-import-agent"))
    const input = await waitFor(() => screen.getByTestId("import-folder") as HTMLInputElement)
    fireEvent.change(input, { target: { value: "C:/data/agent-run" } })
    fireEvent.click(screen.getByTestId("import-submit"))
    await waitFor(() => expect(body).toContain("C:/data/agent-run"))
  })
})
