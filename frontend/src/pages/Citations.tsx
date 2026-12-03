import { useEffect, useState } from "react"
import { Card, CardHeader } from "../components/cards/Card"
import { useFilters } from "../hooks/useFilters"
import { getJSON, type Kpis, type KpisResponse, type TopUrl } from "../lib/api"

type Diff = { month: string; compare_month: string; new: TopUrl[]; dropped: TopUrl[] }

export function Citations() {
  const filters = useFilters()
  const [top, setTop] = useState<TopUrl[] | null>(null)
  const [types, setTypes] = useState<Record<string, number> | null>(null)
  const [kpis, setKpis] = useState<Kpis | null>(null)
  const [diff, setDiff] = useState<Diff | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [compare, setCompare] = useState("")

  useEffect(() => {
    setError(null)
    Promise.all([
      getJSON<TopUrl[]>("/citations/top?limit=25", filters),
      getJSON<Record<string, number>>("/citations/types", filters),
      getJSON<KpisResponse>("/kpis", filters).then((r) => r.kpis).catch(() => null),
    ])
      .then(([t, ty, k]) => { setTop(t); setTypes(ty); setKpis(k) })
      .catch((e) => setError(String(e)))
  }, [filters.month, filters.ai, filters.group])

  useEffect(() => {
    if (!filters.month || !compare || filters.month === compare) { setDiff(null); return }
    getJSON<Diff>(`/citations/diff?month=${filters.month}&compare_month=${compare}`)
      .then(setDiff).catch(() => setDiff(null))
  }, [filters.month, compare])

  const totalTypes = types ? Object.values(types).reduce((a, b) => a + b, 0) : 0

  return (
    <div className="space-y-4">
      {error && <Card className="p-3 text-[12px] text-[var(--color-alert)]">{error}</Card>}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card data-testid="cited-not-named">
          <CardHeader title="Cited-but-not-named" />
          <div className="p-4">
            <div className="tabular text-[22px] font-semibold text-[var(--color-ink)]">
              {kpis ? kpis.cited_not_named : "…"}
            </div>
            <div className="mt-1 text-[11px] text-[var(--color-faint)]">
              Answers that cite a URL but never mention a brand.
            </div>
          </div>
        </Card>

        <Card data-testid="citation-types" className="lg:col-span-2">
          <CardHeader title="Citation types" />
          <div className="space-y-2 p-4 text-[12px]">
            {types && Object.keys(types).length > 0 ? (
              Object.entries(types).sort((a, b) => b[1] - a[1]).map(([t, n]) => {
                const pct = totalTypes ? Math.round((n / totalTypes) * 100) : 0
                return (
                  <div key={t} className="flex items-center gap-3" data-testid={`type-${t}`}>
                    <div className="w-24 text-[var(--color-ink-3)]">{t}</div>
                    <div className="h-2 flex-1 rounded bg-[var(--color-line)]">
                      <div className="h-2 rounded bg-[var(--color-accent)]" style={{ width: `${pct}%` }} />
                    </div>
                    <div className="tabular w-16 text-right text-[var(--color-faint)]">{n} · {pct}%</div>
                  </div>
                )
              })
            ) : (
              <div className="text-[var(--color-faint)]">No citations in the current filter.</div>
            )}
          </div>
        </Card>
      </div>

      <Card data-testid="top-urls">
        <CardHeader
          title="Top cited URLs"
          action={
            <a href={`/api/export/citations.csv${queryString(filters)}`}
              className="text-[11px] text-[var(--color-accent)] hover:underline">
              Export CSV
            </a>
          }
        />
        <table className="w-full text-[12px]">
          <thead>
            <tr className="text-left text-[var(--color-faint)]">
              <th className="px-3 py-1">URL</th><th>Domain</th><th className="text-right pr-3">Count</th>
            </tr>
          </thead>
          <tbody>
            {(top ?? []).map((u) => (
              <tr key={u.url_canonical} className="border-t border-[var(--color-line)]">
                <td className="px-3 py-1">
                  <a href={u.url_canonical} target="_blank" rel="noreferrer"
                    className="truncate text-[var(--color-accent)] hover:underline">
                    {u.url_canonical}
                  </a>
                </td>
                <td className="text-[var(--color-ink-3)]">{u.domain}</td>
                <td className="tabular text-right pr-3 text-[var(--color-ink)]">{u.count}</td>
              </tr>
            ))}
            {top && top.length === 0 && (
              <tr><td colSpan={3} className="px-3 py-4 text-center text-[var(--color-faint)]">No citations yet.</td></tr>
            )}
          </tbody>
        </table>
      </Card>

      <Card data-testid="url-diff">
        <CardHeader title="New / dropped URLs" action={
          <label className="flex items-center gap-2 text-[11px] text-[var(--color-ink-3)]">
            Compare month
            <input data-testid="compare-month" value={compare} onChange={(e) => setCompare(e.target.value)}
              placeholder="YYYY-MM"
              className="tabular w-20 rounded-md border border-[var(--color-line)] px-1.5 py-0.5 text-[11px]" />
          </label>
        } />
        <div className="grid grid-cols-1 gap-4 p-4 md:grid-cols-2">
          <DiffList title="New this month" items={diff?.new ?? []} testid="diff-new"
            empty={compare ? "No new URLs." : "Pick a compare month."} />
          <DiffList title="Dropped vs compare" items={diff?.dropped ?? []} testid="diff-dropped"
            empty={compare ? "No dropped URLs." : ""} />
        </div>
      </Card>
    </div>
  )
}

function DiffList({ title, items, testid, empty }: {
  title: string; items: TopUrl[]; testid: string; empty: string
}) {
  return (
    <div data-testid={testid}>
      <div className="mb-1 text-[11px] font-semibold tracking-wider text-[var(--color-faint)]">{title}</div>
      {items.length === 0 ? (
        <div className="text-[11px] text-[var(--color-faint)]">{empty}</div>
      ) : (
        <ul className="divide-y divide-[var(--color-line)] text-[12px]">
          {items.slice(0, 30).map((u) => (
            <li key={u.url_canonical} className="flex items-center justify-between gap-3 py-1">
              <a href={u.url_canonical} target="_blank" rel="noreferrer"
                className="truncate text-[var(--color-accent)] hover:underline">
                {u.url_canonical}
              </a>
              <span className="tabular text-[var(--color-faint)]">{u.count}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

function queryString(f: { month: string; ai: string; group: string; comparableOnly: boolean }): string {
  const p = new URLSearchParams()
  if (f.month) p.append("months", f.month)
  if (f.ai) p.append("ai", f.ai)
  if (f.group) p.append("group", f.group)
  const qs = p.toString()
  return qs ? `?${qs}` : ""
}
