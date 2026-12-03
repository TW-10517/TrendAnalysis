import { useMemo, useState } from "react"
import { Outlet, useLocation } from "react-router-dom"
import { Sidebar } from "./Sidebar"
import { Header } from "./Header"
import { FilterBar, type FilterState } from "./FilterBar"
import { NAV } from "../lib/nav"

const DEFAULT_FILTERS: FilterState = {
  month: "2026-11",
  ai: "",
  group: "",
  comparableOnly: false,
}

// Screens where the top filter bar does not apply.
const NO_FILTER_PATHS = new Set(["/ask", "/run", "/questions", "/settings", "/reports"])

export function Layout() {
  const location = useLocation()
  const [filters, setFilters] = useState<FilterState>(DEFAULT_FILTERS)

  const current = useMemo(() => {
    for (const g of NAV) {
      for (const i of g.items) {
        if (i.to === location.pathname) return i
      }
    }
    return { label: "Overview", info: "" }
  }, [location.pathname])

  const showFilters = !NO_FILTER_PATHS.has(location.pathname)

  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      <Sidebar
        nextRun={{ month: "December 2026", due: "due 2026-12-20", status: "Scheduled" }}
      />
      <div className="min-w-0 flex-1">
        <Header title={current.label} subtitle={filters.month} info={current.info} />
        {showFilters && <FilterBar value={filters} onChange={setFilters} />}
        <main className="p-6">
          <Outlet context={{ filters }} />
        </main>
      </div>
    </div>
  )
}
