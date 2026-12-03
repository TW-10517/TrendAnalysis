import { describe, expect, test } from "vitest"
import { render, screen, fireEvent, within } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { Layout } from "../components/Layout"
import { Placeholder } from "../pages/Placeholder"
import { KpiCard } from "../components/cards/KpiCard"
import { TableCard } from "../components/cards/TableCard"
import { ChartCard } from "../components/cards/ChartCard"

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Placeholder name="Overview" task="T-019" />} />
          <Route path="run" element={<Placeholder name="Run survey" task="T-020" />} />
          <Route path="citations" element={<Placeholder name="Citations" task="T-024" />} />
        </Route>
      </Routes>
    </MemoryRouter>,
  )
}

describe("Shell", () => {
  test("sidebar shows ANALYZE and OPERATE groups and the Next run card", () => {
    renderAt("/")
    const sidebar = screen.getByTestId("sidebar")
    expect(within(sidebar).getByText("ANALYZE")).toBeTruthy()
    expect(within(sidebar).getByText("OPERATE")).toBeTruthy()
    expect(within(sidebar).getByText("NEXT RUN")).toBeTruthy()
    expect(within(sidebar).getByText("Scheduled")).toBeTruthy()
  })

  test("sidebar links include every screen", () => {
    renderAt("/")
    const sidebar = screen.getByTestId("sidebar")
    for (const label of [
      "Overview", "Heatmap", "Responses", "Citations", "Site to-do",
      "Compare months", "Run survey", "Questions",
      "Reports", "Settings",
    ]) {
      expect(within(sidebar).getByText(label)).toBeTruthy()
    }
  })

  test("header reflects the active route", () => {
    renderAt("/citations")
    const h1 = screen.getByRole("heading", { level: 1 })
    expect(h1.textContent).toBe("Citations")
  })

  test("filter bar shows on analysis screens and hides on OPERATE screens", () => {
    const { unmount } = renderAt("/citations")
    expect(screen.queryByTestId("filter-bar")).not.toBeNull()
    unmount()
    renderAt("/run")
    expect(screen.queryByTestId("filter-bar")).toBeNull()
  })

  test("comparable-only toggle updates filter state", () => {
    renderAt("/")
    const checkbox = screen.getByLabelText("Comparable only") as HTMLInputElement
    expect(checkbox.checked).toBe(false)
    fireEvent.click(checkbox)
    expect(checkbox.checked).toBe(true)
  })

  test("page-info button reveals the 'What this page is for' blurb", () => {
    renderAt("/citations")
    expect(screen.queryByTestId("page-info-panel")).toBeNull()
    const btn = screen.getByTestId("page-info-toggle")
    fireEvent.click(btn)
    const panel = screen.getByTestId("page-info-panel")
    expect(panel.textContent).toContain("What this page is for")
    expect(panel.textContent?.toLowerCase()).toContain("cited")
    fireEvent.click(btn)
    expect(screen.queryByTestId("page-info-panel")).toBeNull()
  })
})

describe("Cards", () => {
  test("KpiCard renders value, change, range, n and notable flag", () => {
    render(
      <KpiCard
        label="GALLERIA mention rate"
        value="46.2%"
        change="+5.2 pp"
        changeDirection="up"
        range="[40.1, 52.4]"
        n={240}
        notable
      />,
    )
    expect(screen.getByText("GALLERIA mention rate")).toBeTruthy()
    expect(screen.getByText("46.2%")).toBeTruthy()
    expect(screen.getByText("+5.2 pp")).toBeTruthy()
    expect(screen.getByText("[40.1, 52.4]")).toBeTruthy()
    expect(screen.getByText("n=240")).toBeTruthy()
    expect(screen.getByText("notable")).toBeTruthy()
  })

  test("TableCard renders an Export button when exportHref is given", () => {
    render(
      <TableCard title="Top URLs" exportHref="/api/export/citations.csv">
        <table />
      </TableCard>,
    )
    const btn = screen.getByTestId("export-button") as HTMLAnchorElement
    expect(btn.getAttribute("href")).toBe("/api/export/citations.csv")
  })

  test("TableCard omits the Export button without a href", () => {
    render(
      <TableCard title="Top URLs">
        <table />
      </TableCard>,
    )
    expect(screen.queryByTestId("export-button")).toBeNull()
  })

  test("ChartCard wraps children under a titled header", () => {
    render(
      <ChartCard title="Mention rate by AI">
        <div data-testid="chart-body">chart</div>
      </ChartCard>,
    )
    expect(screen.getByText("Mention rate by AI")).toBeTruthy()
    expect(screen.getByTestId("chart-body")).toBeTruthy()
  })
})
