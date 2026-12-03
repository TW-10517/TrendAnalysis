import { useEffect, useMemo, useState } from "react"
import { Card, CardHeader } from "../components/cards/Card"
import { useFilters } from "../hooks/useFilters"
import { getJSON, type Kpis, type Rate, type TopUrl } from "../lib/api"

type RateDiff = { base: Rate; compare: Rate; change: number | null; p: number; notable: boolean }
type CompareResponse = {
  base: { months: string[]; kpis: Kpis; n: number }
  compare: { months: string[]; kpis: Kpis; n: number }
  diff: Record<string, RateDiff>
}

type Breakdown = { by: string; breakdown: Record<string, Kpis> }
type Run = { id: number; month: string; collector_modes: Record<string, string> }

const KPI_LABELS: Record<string, string> = {
  mention_rate: "Mention rate",
  first_place_rate: "First place",
  own_group_mention_rate: "Own-group mention",
  mention_rate_when_gpu: "Mention when GPU-reading",
  own_domain_citation_rate: "Own-domain citation",
  ai_overview_display_rate: "AI Overview shown",
  gpu_reading_rate: "GPU-reading",
}

export function Compare() {
  const filters = useFilters()
  const [compareMonth, setCompareMonth] = useState("")
  const [cmp, setCmp] = useState<CompareResponse | null>(null)
  const [baseAi, setBaseAi] = useState<Breakdown | null>(null)
  const [cmpAi, setCmpAi] = useState<Breakdown | null>(null)
  const [urls, setUrls] = useState<{ new: TopUrl[]; dropped: TopUrl[] } | null>(null)
  const [runs, setRuns] = useState<Run[]>([])
  const [error, setError] = useState<string | null>(null)

  const baseMonth = filters.month
  const ready = baseMonth && compareMonth && baseMonth !== compareMonth

  useEffect(() => {
    getJSON<Run[]>("/runs").then(setRuns).catch(() => {})
  }, [])

  useEffect(() => {
    if (!ready) { setCmp(null); setBaseAi(null); setCmpAi(null); setUrls(null); return }
    setError(null)
    const params = `months=${baseMonth}&compare_month=${compareMonth}`
      + (filters.ai ? `&ai=${filters.ai}` : "")
      + (filters.group ? `&group=${filters.group}` : "")
      + (filters.comparableOnly ? "&comparable_only=true" : "")
    Promise.all([
      getJSON<CompareResponse>(`/kpis/compare?${params}`),
      getJSON<Breakdown>(`/kpis/breakdown?by=ai_id&months=${baseMonth}`),
      getJSON<Breakdown>(`/kpis/breakdown?by=ai_id&months=${compareMonth}`),
      getJSON<{ new: TopUrl[]; dropped: TopUrl[] }>(
        `/citations/diff?month=${baseMonth}&compare_month=${compareMonth}`),
    ])
      .then(([c, a, b, d]) => { setCmp(c); setBaseAi(a); setCmpAi(b); setUrls(d) })
      .catch((e) => setError(String(e)))
  }, [baseMonth, compareMonth, filters.ai, filters.group, filters.comparableOnly])

  const methodChanges = useMemo(() => {
    const baseRun = runs.find((r) => r.month === baseMonth)
    const cmpRun = runs.find((r) => r.month === compareMonth)
    if (!baseRun || !cmpRun) return []
    const diffs: { ai: string; base: string; compare: string }[] = []
    const keys = new Set([...Object.keys(baseRun.collector_modes), ...Object.keys(cmpRun.collector_modes)])
    for (const ai of keys) {
      const bm = baseRun.collector_modes[ai] ?? "—"
      const cm = cmpRun.collector_modes[ai] ?? "—"
      if (bm !== cm) diffs.push({ ai, base: bm, compare: cm })
    }
    return diffs
  }, [runs, baseMonth, compareMonth])

  const missingAis = useMemo(() => {
    if (!baseAi || !cmpAi) return { missingInBase: [], missingInCompare: [] }
    const base = new Set(Object.keys(baseAi.breakdown))
    const cmpSet = new Set(Object.keys(cmpAi.breakdown))
    return {
      missingInBase: [...cmpSet].filter((a) => !base.has(a)),
      missingInCompare: [...base].filter((a) => !cmpSet.has(a)),
    }
  }, [baseAi, cmpAi])

  const aiMovers = useMemo(() => {
    if (!baseAi || !cmpAi) return []
    const ais = Array.from(new Set([...Object.keys(baseAi.breakdown), ...Object.keys(cmpAi.breakdown)]))
    return ais.map((ai) => {
      const b = baseAi.breakdown[ai]?.mention_rate?.value ?? null
      const c = cmpAi.breakdown[ai]?.mention_rate?.value ?? null
      const change = b != null && c != null ? c - b : null
      return { ai, base: b, compare: c, change }
    }).sort((x, y) => Math.abs(y.change ?? 0) - Math.abs(x.change ?? 0))
  }, [baseAi, cmpAi])

  return (
    <div className="space-y-4">
      <Card className="p-3">
        <div className="flex flex-wrap items-center gap-3 text-[12px]">
          <span className="text-[var(--color-ink-3)]">
            Base month: <b className="tabular text-[var(--color-ink)]">{baseMonth || "— pick in filter bar —"}</b>
          </span>
          <label className="flex items-center gap-2 text-[var(--color-ink-3)]">
            vs
            <input
              data-testid="compare-month"
              value={compareMonth}
              onChange={(e) => setCompareMonth(e.target.value)}
              placeholder="YYYY-MM"
              className="tabular w-24 rounded-md border border-[var(--color-line)] px-2 py-1 text-[12px]"
            />
          </label>
          {!ready && (
            <span className="text-[11px] text-[var(--color-faint)]">
              Set both months (and different) to compare.
            </span>
          )}
        </div>
      </Card>

      {error && <Card className="p-3 text-[12px] text-[var(--color-alert)]">{error}</Card>}

      {methodChanges.length > 0 && (
        <Card data-testid="method-change" className="bg-[var(--color-warn-tint)] p-3 text-[12px] text-[var(--color-warn)]">
          <b>Method changed:</b>{" "}
          {methodChanges.map((d) => `${d.ai}: ${d.base} → ${d.compare}`).join(", ")}
          . Direct comparison may be misleading.
        </Card>
      )}

      {(missingAis.missingInBase.length > 0 || missingAis.missingInCompare.length > 0) && (
        <Card data-testid="missing-ais" className="p-3 text-[12px] text-[var(--color-ink-3)]">
          {missingAis.missingInBase.length > 0 &&
            <div>Missing in <b>{baseMonth}</b>: {missingAis.missingInBase.join(", ")}</div>}
          {missingAis.missingInCompare.length > 0 &&
            <div>Missing in <b>{compareMonth}</b>: {missingAis.missingInCompare.join(", ")}</div>}
        </Card>
      )}

      {cmp && (
        <Card data-testid="kpi-diff">
          <CardHeader title={`KPIs — ${baseMonth} vs ${compareMonth}`} />
          <table className="w-full text-[12px]">
            <thead>
              <tr className="text-left text-[var(--color-faint)]">
                <th className="px-3 py-1">KPI</th>
                <th className="tabular">{baseMonth}</th>
                <th className="tabular">{compareMonth}</th>
                <th className="tabular">Change</th>
                <th>n (base / compare)</th>
                <th>Notable</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(cmp.diff).map(([name, d]) => (
                <tr key={name} data-testid={`row-${name}`} className="border-t border-[var(--color-line)]">
                  <td className="px-3 py-1.5 font-medium text-[var(--color-ink)]">{KPI_LABELS[name] ?? name}</td>
                  <td className="tabular">{fmtPct(d.base.value)} <Range r={d.base} /></td>
                  <td className="tabular">{fmtPct(d.compare.value)} <Range r={d.compare} /></td>
                  <td className={`tabular ${d.change != null && d.change !== 0
                    ? (d.change > 0 ? "text-[var(--color-accent)]" : "text-[var(--color-alert)]")
                    : "text-[var(--color-faint)]"}`}>
                    {fmtChange(d.change)}
                  </td>
                  <td className="tabular text-[var(--color-faint)]">{d.base.n} / {d.compare.n}</td>
                  <td>
                    {d.notable && (
                      <span data-testid={`notable-${name}`} className="rounded-full bg-[var(--color-alert-tint)] px-2 py-0.5 text-[11px] text-[var(--color-alert)]">
                        p={d.p.toFixed(3)}
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      {aiMovers.length > 0 && (
        <Card data-testid="ai-movers">
          <CardHeader title="Mention-rate movers by AI" />
          <table className="w-full text-[12px]">
            <thead><tr className="text-left text-[var(--color-faint)]">
              <th className="px-3 py-1">AI</th><th className="tabular">{baseMonth}</th>
              <th className="tabular">{compareMonth}</th><th className="tabular">Change</th>
            </tr></thead>
            <tbody>
              {aiMovers.map((m) => (
                <tr key={m.ai} data-testid={`mover-${m.ai}`} className="border-t border-[var(--color-line)]">
                  <td className="px-3 py-1.5 font-medium text-[var(--color-ink)]">{m.ai}</td>
                  <td className="tabular">{fmtPct(m.base)}</td>
                  <td className="tabular">{fmtPct(m.compare)}</td>
                  <td className={`tabular ${m.change != null && m.change !== 0
                    ? (m.change > 0 ? "text-[var(--color-accent)]" : "text-[var(--color-alert)]")
                    : "text-[var(--color-faint)]"}`}>
                    {fmtChange(m.change)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      {urls && (
        <Card data-testid="url-diff">
          <CardHeader title="New / dropped URLs" />
          <div className="grid grid-cols-1 gap-4 p-4 md:grid-cols-2">
            <UrlList title={`New in ${baseMonth}`} items={urls.new} testid="urls-new" />
            <UrlList title={`Dropped vs ${compareMonth}`} items={urls.dropped} testid="urls-dropped" />
          </div>
        </Card>
      )}
    </div>
  )
}

function UrlList({ title, items, testid }: { title: string; items: TopUrl[]; testid: string }) {
  return (
    <div data-testid={testid}>
      <div className="mb-1 text-[11px] font-semibold tracking-wider text-[var(--color-faint)]">{title}</div>
      {items.length === 0 ? (
        <div className="text-[11px] text-[var(--color-faint)]">None.</div>
      ) : (
        <ul className="divide-y divide-[var(--color-line)] text-[12px]">
          {items.slice(0, 20).map((u) => (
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

function Range({ r }: { r: Rate }) {
  if (r.low == null || r.high == null) return null
  return (
    <span className="ml-1 text-[10px] text-[var(--color-faint)]">
      [{fmtPct(r.low)} – {fmtPct(r.high)}]
    </span>
  )
}

function fmtPct(v: number | null): string {
  return v == null ? "—" : `${(v * 100).toFixed(1)}%`
}

function fmtChange(v: number | null): string {
  if (v == null) return "—"
  const s = (v * 100).toFixed(1)
  return v > 0 ? `+${s}pt` : `${s}pt`
}
