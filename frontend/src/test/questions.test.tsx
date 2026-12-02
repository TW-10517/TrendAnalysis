import { afterEach, describe, expect, test, vi } from "vitest"
import { render, screen, fireEvent, waitFor, cleanup, within } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { Layout } from "../components/Layout"
import { Questions } from "../pages/Questions"
import { Ask } from "../pages/Ask"

const SAMPLE = [
  { id: "Q01", group: "A", tags: ["gpu"], active: true, display_order: 10, text: "ゲーミングPCおすすめ", version: 1, versions: 1 },
  { id: "Q02", group: "A", tags: [], active: true, display_order: 20, text: "best gaming PC", version: 1, versions: 1 },
  { id: "Q10", group: "B", tags: [], active: false, display_order: 100, text: "retired question", version: 2, versions: 2 },
]

function fetchMock(impl: (url: string, init?: RequestInit) => Promise<Response>) {
  globalThis.fetch = vi.fn(async (input, init) => impl(String(input), init)) as typeof fetch
}

function renderAt(path = "/questions") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route element={<Layout />}>
          <Route path="questions" element={<Questions />} />
          <Route path="ask" element={<Ask />} />
        </Route>
      </Routes>
    </MemoryRouter>,
  )
}

describe("Questions screen", () => {
  const originalFetch = globalThis.fetch
  afterEach(() => { cleanup(); globalThis.fetch = originalFetch })

  test("lists active questions by default and hides retired ones", async () => {
    fetchMock(async () => new Response(JSON.stringify(SAMPLE), { status: 200 }))
    renderAt()
    await waitFor(() => expect(screen.getByTestId("q-row-Q01")).toBeTruthy())
    expect(screen.getByTestId("q-row-Q02")).toBeTruthy()
    expect(screen.queryByTestId("q-row-Q10")).toBeNull()
    fireEvent.click(screen.getByTestId("q-show-retired"))
    expect(screen.getByTestId("q-row-Q10")).toBeTruthy()
  })

  test("group filter is sent in the query string", async () => {
    const seen: string[] = []
    fetchMock(async (url) => {
      seen.push(url)
      return new Response(JSON.stringify(SAMPLE), { status: 200 })
    })
    renderAt()
    await waitFor(() => expect(seen.length).toBeGreaterThan(0))
    fireEvent.change(screen.getByTestId("q-group"), { target: { value: "B" } })
    await waitFor(() => expect(seen.at(-1)).toMatch(/group=B/))
  })

  test("'Ask' button navigates to /ask with the question prefilled", async () => {
    fetchMock(async (url) =>
      url.includes("/api/questions")
        ? new Response(JSON.stringify(SAMPLE), { status: 200 })
        : new Response("", { status: 404 }),
    )
    renderAt()
    await waitFor(() => expect(screen.getByTestId("q-ask-Q01")).toBeTruthy())
    fireEvent.click(screen.getByTestId("q-ask-Q01"))
    await waitFor(() => expect(screen.getByTestId("ask-question")).toBeTruthy())
    expect((screen.getByTestId("ask-question") as HTMLTextAreaElement).value)
      .toBe("ゲーミングPCおすすめ")
  })

  test("editing text requires a change reason unless 'minor fix' is ticked", async () => {
    fetchMock(async (url, init) => {
      if (url.endsWith("/api/questions") || url.includes("?group=")) {
        return new Response(JSON.stringify(SAMPLE), { status: 200 })
      }
      if (init?.method === "PATCH") {
        const body = JSON.parse(String(init.body))
        if (body.text && !body.minor && !body.change_reason) {
          return new Response(JSON.stringify({ detail: "change_reason is required for a new version" }), { status: 422 })
        }
        return new Response(JSON.stringify({ ...SAMPLE[0], text: body.text ?? SAMPLE[0].text, version: body.minor ? 1 : 2 }), { status: 200 })
      }
      return new Response("", { status: 404 })
    })

    renderAt()
    await waitFor(() => expect(screen.getByTestId("q-row-Q01")).toBeTruthy())
    fireEvent.click(screen.getByTestId("q-edit-Q01"))
    const dialog = await waitFor(() => screen.getByTestId("q-edit-dialog"))
    const textarea = within(dialog).getByTestId("q-edit-text") as HTMLTextAreaElement
    fireEvent.change(textarea, { target: { value: "rewritten text" } })

    const save = within(dialog).getByTestId("q-dialog-save") as HTMLButtonElement
    expect(save.disabled).toBe(true)  // reason required

    fireEvent.click(within(dialog).getByTestId("q-edit-minor"))
    expect(save.disabled).toBe(false)
  })

  test("creates a new question through the dialog", async () => {
    let postedBody = ""
    fetchMock(async (_url, init) => {
      if (init?.method === "POST") {
        postedBody = String(init.body)
        return new Response(JSON.stringify({ ...SAMPLE[0], id: "Q99", text: "新しい" }), { status: 201 })
      }
      return new Response(JSON.stringify(SAMPLE), { status: 200 })
    })
    renderAt()
    await waitFor(() => expect(screen.getByTestId("q-new")).toBeTruthy())
    fireEvent.click(screen.getByTestId("q-new"))
    const dialog = await waitFor(() => screen.getByTestId("q-new-dialog"))
    fireEvent.change(within(dialog).getByTestId("q-new-id"), { target: { value: "Q99" } })
    fireEvent.change(within(dialog).getByTestId("q-new-text"), { target: { value: "新しい" } })
    fireEvent.click(within(dialog).getByTestId("q-dialog-save"))
    await waitFor(() => expect(postedBody).toContain("Q99"))
    const payload = JSON.parse(postedBody)
    expect(payload).toMatchObject({ id: "Q99", group: "A", text: "新しい" })
  })
})
