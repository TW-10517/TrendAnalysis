import { afterEach, describe, expect, test, vi } from "vitest"
import { render, screen, fireEvent, waitFor, cleanup, within } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { Layout } from "../components/Layout"
import { Settings } from "../pages/Settings"

const BRANDS = [
  { name: "GALLERIA", aliases: ["GALLERIA", "ガレリア"], group: "own", approved: true, context_rule: "", color: "#0D9488" },
  { name: "FRONTIER", aliases: ["FRONTIER"], group: "competitor_pc", approved: true, context_rule: "needs_pc_context", color: "" },
  { name: "Mystery", aliases: ["Mystery"], group: "other", approved: false, context_rule: "", color: "" },
]
const AI_TARGETS = [
  { id: "A1", name: "ChatGPT", kind: "consumer_page", allowed_modes: ["assisted"], display_order: 1 },
  { id: "A4", name: "Perplexity", kind: "consumer_page", allowed_modes: ["assisted", "automatic"], display_order: 4 },
]
const DOMAINS = [{ domain: "www.dospara.co.jp", citation_type: "own", site_category: "own", operator: "Dospara" }]

function mock(impl: (url: string, init?: RequestInit) => Promise<Response>) {
  globalThis.fetch = vi.fn(async (input, init) => impl(String(input), init)) as typeof fetch
}

function defaultMock() {
  mock(async (url, init) => {
    if (url.endsWith("/api/settings/brands") && (!init || init.method === "GET"))
      return new Response(JSON.stringify(BRANDS), { status: 200 })
    if (url.endsWith("/api/settings/ai-targets"))
      return new Response(JSON.stringify(AI_TARGETS), { status: 200 })
    if (url.endsWith("/api/settings/domains"))
      return new Response(JSON.stringify(DOMAINS), { status: 200 })
    if (url.endsWith("/api/settings/"))
      return new Response(JSON.stringify({ "llm.model": { name: "qwen2.5:7b" } }), { status: 200 })
    return new Response(JSON.stringify({}), { status: 200 })
  })
}

function renderAt() {
  return render(
    <MemoryRouter initialEntries={["/settings"]}>
      <Routes>
        <Route element={<Layout />}>
          <Route path="settings" element={<Settings />} />
        </Route>
      </Routes>
    </MemoryRouter>,
  )
}

describe("Settings screen", () => {
  const originalFetch = globalThis.fetch
  afterEach(() => { cleanup(); globalThis.fetch = originalFetch })

  test("Brands tab shows the dictionary and lists unapproved brands first", async () => {
    defaultMock()
    renderAt()
    await waitFor(() => expect(screen.getByTestId("brand-row-GALLERIA")).toBeTruthy())
    expect(screen.getByTestId("brand-row-FRONTIER")).toBeTruthy()
    expect(screen.getByTestId("brands-review")).toBeTruthy()
    expect(screen.getByTestId("approve-Mystery")).toBeTruthy()
  })

  test("Approve PATCHes the brand", async () => {
    const seen: string[] = []
    mock(async (url, init) => {
      if (init?.method === "PATCH") { seen.push(url); return new Response("{}", { status: 200 }) }
      if (url.endsWith("/api/settings/brands")) return new Response(JSON.stringify(BRANDS), { status: 200 })
      return new Response("[]", { status: 200 })
    })
    renderAt()
    await waitFor(() => expect(screen.getByTestId("approve-Mystery")).toBeTruthy())
    fireEvent.click(screen.getByTestId("approve-Mystery"))
    await waitFor(() => expect(seen.some((u) => u.endsWith("/api/settings/brands/Mystery"))).toBe(true))
  })

  test("Edit aliases enables Save; Save PATCHes with the new list", async () => {
    let patchedBody = ""
    mock(async (url, init) => {
      if (init?.method === "PATCH") { patchedBody = String(init.body); return new Response("{}", { status: 200 }) }
      if (url.endsWith("/api/settings/brands")) return new Response(JSON.stringify(BRANDS), { status: 200 })
      return new Response("[]", { status: 200 })
    })
    renderAt()
    await waitFor(() => expect(screen.getByTestId("brand-row-GALLERIA")).toBeTruthy())
    const row = screen.getByTestId("brand-row-GALLERIA")
    const input = within(row).getByTestId("brand-aliases-GALLERIA") as HTMLInputElement
    const save = within(row).getByTestId("brand-save-GALLERIA") as HTMLButtonElement
    expect(save.disabled).toBe(true)
    fireEvent.change(input, { target: { value: "GALLERIA, ガレリア, Galleria" } })
    expect(save.disabled).toBe(false)
    fireEvent.click(save)
    await waitFor(() => expect(patchedBody).toContain("Galleria"))
    expect(JSON.parse(patchedBody).aliases).toEqual(["GALLERIA", "ガレリア", "Galleria"])
  })

  test("AI targets tab toggles allowed modes with a PATCH", async () => {
    let patched = ""
    mock(async (url, init) => {
      if (init?.method === "PATCH") { patched = `${url} ${String(init.body)}`; return new Response("{}", { status: 200 }) }
      if (url.endsWith("/api/settings/ai-targets")) return new Response(JSON.stringify(AI_TARGETS), { status: 200 })
      if (url.endsWith("/api/settings/brands")) return new Response(JSON.stringify(BRANDS), { status: 200 })
      return new Response("[]", { status: 200 })
    })
    renderAt()
    fireEvent.click(screen.getByTestId("settings-tab-AI targets"))
    await waitFor(() => expect(screen.getByTestId("ai-row-A1")).toBeTruthy())
    fireEvent.click(screen.getByTestId("ai-A1-automatic"))
    await waitFor(() => expect(patched).toContain("/api/settings/ai-targets/A1"))
    expect(JSON.parse(patched.split(" ", 2)[1]).allowed_modes).toContain("automatic")
  })

  test("Domains tab shows seeded rows", async () => {
    defaultMock()
    renderAt()
    fireEvent.click(screen.getByTestId("settings-tab-Domains"))
    await waitFor(() => expect(screen.getByTestId("domain-row-www.dospara.co.jp")).toBeTruthy())
  })

  test("Local model tab saves the Ollama tag", async () => {
    let put = ""
    mock(async (url, init) => {
      if (init?.method === "PUT") { put = String(init.body); return new Response("{}", { status: 200 }) }
      if (url.endsWith("/api/settings/")) return new Response(JSON.stringify({ "llm.model": { name: "qwen2.5:7b" } }), { status: 200 })
      return new Response("[]", { status: 200 })
    })
    renderAt()
    fireEvent.click(screen.getByTestId("settings-tab-Local model"))
    const input = await waitFor(() => screen.getByTestId("llm-model") as HTMLInputElement)
    await waitFor(() => expect(input.value).toBe("qwen2.5:7b"))
    fireEvent.change(input, { target: { value: "qwen2.5:3b" } })
    fireEvent.click(screen.getByTestId("llm-save"))
    await waitFor(() => expect(put).toContain("qwen2.5:3b"))
  })
})
