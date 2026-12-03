import { useEffect, useState } from "react"
import { Card, CardHeader } from "../components/cards/Card"
import { useFilters } from "../hooks/useFilters"
import { getJSON } from "../lib/api"

type SiteRow = {
  url_canonical: string
  domain: string
  operator: string
  site_category: string
  affiliate_networks: string[]
  galleria_listed: boolean | null
  galleria_position: number | null
  competitors_listed: string[]
  contribution: string
  next_action: string
  priority: number
  consecutive_months: number
  citation_count: number
  fetch_status: string
}

type ListResult = { total: number; items: SiteRow[] }
type Override = { target: string; natural_key: string; field: string; value: unknown }

export function Sites() {
  const filters = useFilters()
  const [rows, setRows] = useState<SiteRow[] | null>(null)
  const [reviewed, setReviewed] = useState<Set<string>>(new Set())
  const [onlyUnreviewed, setOnlyUnreviewed] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState<string | null>(null)

  const reload = () => {
    setError(null)
    Promise.all([
      getJSON<ListResult>("/sites?limit=200", filters),
      getJSON<Override[]>("/overrides"),
    ])
      .then(([r, overs]) => {
        setRows(r.items)
        setReviewed(new Set(
          overs.filter((o) => o.target === "site_observation" && o.field === "reviewed" && o.value)
               .map((o) => o.natural_key.replace(/^url:/, "")),
        ))
      })
      .catch((e) => setError(String(e)))
  }
  useEffect(reload, [filters.month, filters.ai, filters.group])

  const markReviewed = async (url: string, value: boolean) => {
    setBusy(url)
    const r = await fetch("/api/overrides", {
      method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({
        target: "site_observation", natural_key: `url:${url}`,
        field: "reviewed", value, author: "dashboard",
      }),
    })
    setBusy(null)
    if (r.ok) reload()
    else setError(`${r.status} ${(await r.text()).slice(0, 200)}`)
  }

  const visible = (rows ?? []).filter((r) => !onlyUnreviewed || !reviewed.has(r.url_canonical))

  return (
    <div className="space-y-4">
      <Card className="p-3">
        <div className="flex flex-wrap items-center gap-3">
          <label className="flex items-center gap-2 text-[12px] text-[var(--color-ink-3)]">
            <input type="checkbox" data-testid="only-unreviewed"
              checked={onlyUnreviewed} onChange={(e) => setOnlyUnreviewed(e.target.checked)} />
            Only unreviewed
          </label>
          <span className="tabular ml-auto text-[11px] text-[var(--color-faint)]">
            {rows ? `${visible.length} / ${rows.length}` : "…"}
          </span>
        </div>
      </Card>

      {error && <Card className="p-3 text-[12px] text-[var(--color-alert)]">{error}</Card>}

      <Card>
        <CardHeader title="Cited-site action list" />
        <table className="w-full text-[12px]" data-testid="sites-table">
          <thead>
            <tr className="text-left text-[var(--color-faint)]">
              <th className="px-3 py-1 w-10">Pr.</th>
              <th>URL · operator</th>
              <th>Category</th>
              <th>Contribution</th>
              <th>Next action</th>
              <th>Reviewed</th>
            </tr>
          </thead>
          <tbody>
            {visible.map((r) => {
              const isReviewed = reviewed.has(r.url_canonical)
              return (
                <tr key={r.url_canonical} data-testid={`site-row-${r.url_canonical}`}
                  className={`border-t border-[var(--color-line)] ${isReviewed ? "opacity-60" : ""}`}>
                  <td className="tabular px-3 py-1.5 text-center font-semibold text-[var(--color-ink)]">{r.priority}</td>
                  <td>
                    <a href={r.url_canonical} target="_blank" rel="noreferrer"
                      className="truncate text-[var(--color-accent)] hover:underline">
                      {r.url_canonical}
                    </a>
                    {r.operator && (
                      <div className="text-[10px] text-[var(--color-faint)]">{r.operator}</div>
                    )}
                  </td>
                  <td className="text-[var(--color-ink-3)]">{r.site_category}</td>
                  <td>
                    <span className={`rounded-full px-2 py-0.5 text-[11px] ${
                      r.contribution === "strong"
                        ? "bg-[var(--color-alert-tint)] text-[var(--color-alert)]"
                        : r.contribution === "medium"
                        ? "bg-[var(--color-warn-tint)] text-[var(--color-warn)]"
                        : "bg-[var(--color-line)] text-[var(--color-ink-3)]"
                    }`}>
                      {r.contribution}
                    </span>
                  </td>
                  <td className="text-[var(--color-ink-2)]">{r.next_action}</td>
                  <td>
                    <button type="button" data-testid={`review-${r.url_canonical}`}
                      disabled={busy === r.url_canonical}
                      onClick={() => markReviewed(r.url_canonical, !isReviewed)}
                      className={`rounded-md border px-2 py-0.5 text-[11px] ${
                        isReviewed
                          ? "border-[var(--color-accent)] bg-[var(--color-accent-tint)] text-[var(--color-accent)]"
                          : "border-[var(--color-line)] text-[var(--color-ink-3)] hover:bg-[var(--color-page)]"
                      }`}>
                      {isReviewed ? "✓ reviewed" : "Mark reviewed"}
                    </button>
                  </td>
                </tr>
              )
            })}
            {visible.length === 0 && (
              <tr><td colSpan={6} className="px-3 py-6 text-center text-[var(--color-faint)]">
                {rows ? "No sites to review." : "Loading…"}
              </td></tr>
            )}
          </tbody>
        </table>
      </Card>
    </div>
  )
}
