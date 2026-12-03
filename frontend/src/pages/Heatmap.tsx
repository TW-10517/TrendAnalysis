import { useEffect, useMemo, useState } from "react"
import { Card, CardHeader } from "../components/cards/Card"
import { useFilters } from "../hooks/useFilters"
import { getJSON, type Kpis } from "../lib/api"

type Question = { id: string; group: "A" | "B" | "C"; display_order: number; text: string; active: boolean }
type Breakdown = { by: string; breakdown: Record<string, Kpis> }

const AIS: { id: string; label: string }[] = [
  { id: "A1", label: "ChatGPT" },
  { id: "A3", label: "AI Overview" },
  { id: "A3b", label: "AI Mode" },
  { id: "A4", label: "Perplexity" },
]

type Metric = "mention_rate" | "first_place_rate" | "own_group_mention_rate"
const METRIC_LABELS: Record<Metric, string> = {
  mention_rate: "GALLERIA mention rate",
  first_place_rate: "GALLERIA first place",
  own_group_mention_rate: "Own-group mention",
}

export function Heatmap() {
  const filters = useFilters()
  const [questions, setQuestions] = useState<Question[]>([])
  const [byAi, setByAi] = useState<Record<string, Record<string, Kpis>>>({})
  const [metric, setMetric] = useState<Metric>("mention_rate")
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    getJSON<Question[]>("/questions").then(setQuestions).catch((e) => setError(String(e)))
  }, [])

  useEffect(() => {
    if (!filters.month) return
    setLoading(true); setError(null)
    const baseParams = new URLSearchParams()
    baseParams.set("months", filters.month)
    if (filters.group) baseParams.set("group", filters.group)
    if (filters.comparableOnly) baseParams.set("comparable_only", "true")
    const requests = AIS.map((ai) => {
      const p = new URLSearchParams(baseParams)
      p.set("ai", ai.id)
      return fetch(`/api/kpis/breakdown?by=question_id&${p.toString()}`).then((r) => {
        if (!r.ok) throw new Error(`${ai.id}: ${r.status}`)
        return r.json() as Promise<Breakdown>
      }).then((b) => [ai.id, b.breakdown] as const)
    })
    Promise.all(requests)
      .then((pairs) => setByAi(Object.fromEntries(pairs)))
      .catch((e) => setError(String(e)))
      .finally(() => setLoading(false))
  }, [filters.month, filters.group, filters.comparableOnly])

  const activeQuestions = useMemo(
    () => questions.filter((q) => q.active).sort((a, b) => a.display_order - b.display_order),
    [questions],
  )

  if (!filters.month) {
    return <Card className="p-4 text-[12px] text-[var(--color-faint)]">Pick a month to render the heatmap.</Card>
  }

  return (
    <div className="space-y-4">
      <Card className="flex flex-wrap items-center gap-3 p-3 text-[12px]">
        <label className="flex items-center gap-2 text-[var(--color-ink-3)]">
          Metric
          <select
            data-testid="metric-select"
            value={metric}
            onChange={(e) => setMetric(e.target.value as Metric)}
            className="rounded-md border border-[var(--color-line)] px-2 py-1 text-[12px]"
          >
            {Object.entries(METRIC_LABELS).map(([k, v]) => (
              <option key={k} value={k}>{v}</option>
            ))}
          </select>
        </label>
        <span className="text-[var(--color-faint)]">
          Month {filters.month}{filters.group ? ` · group ${filters.group}` : ""}
        </span>
        {loading && <span className="text-[var(--color-faint)]">loading…</span>}
      </Card>

      {error && <Card className="p-3 text-[12px] text-[var(--color-alert)]">{error}</Card>}

      <Card data-testid="heatmap-grid">
        <CardHeader title={`AI × Question — ${METRIC_LABELS[metric]}`} />
        <div className="overflow-x-auto p-3">
          <table className="min-w-full text-[11px]">
            <thead>
              <tr>
                <th className="sticky left-0 bg-[var(--color-surface)] px-2 py-1 text-left text-[var(--color-ink-3)]">Question</th>
                {AIS.map((ai) => (
                  <th key={ai.id} className="px-2 py-1 text-left text-[var(--color-ink-3)]">{ai.label}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {activeQuestions.map((q) => (
                <tr key={q.id} data-testid={`row-${q.id}`} className="border-t border-[var(--color-line)]">
                  <td className="sticky left-0 bg-[var(--color-surface)] px-2 py-1 align-top">
                    <div className="font-medium tabular">{q.id}</div>
                    <div className="max-w-[260px] truncate text-[var(--color-faint)]" title={q.text}>{q.text}</div>
                  </td>
                  {AIS.map((ai) => <Cell key={ai.id} k={byAi[ai.id]?.[q.id]} metric={metric} />)}
                </tr>
              ))}
              {activeQuestions.length === 0 && (
                <tr><td colSpan={AIS.length + 1} className="px-2 py-3 text-[var(--color-faint)]">No active questions.</td></tr>
              )}
            </tbody>
          </table>
        </div>
        <div className="flex items-center gap-2 px-3 pb-3 text-[11px] text-[var(--color-faint)]">
          <span>0%</span>
          <div className="h-2 flex-1 rounded"
            style={{ background: "linear-gradient(to right, var(--color-page), var(--color-accent))" }} />
          <span>100%</span>
          <span className="ml-3">— blank = not collected</span>
        </div>
      </Card>
    </div>
  )
}

function Cell({ k, metric }: { k: Kpis | undefined; metric: Metric }) {
  if (!k) return <td className="px-2 py-1 text-[var(--color-faint)]">—</td>
  const rate = k[metric]
  if (!rate || rate.n === 0) return <td className="px-2 py-1 text-[var(--color-faint)]">—</td>
  const v = rate.value ?? 0
  const alpha = Math.max(0.05, Math.min(1, v))
  return (
    <td data-testid="cell" data-rate={v.toFixed(3)}
      className="px-2 py-1 tabular"
      style={{ background: `color-mix(in srgb, var(--color-accent) ${Math.round(alpha * 70)}%, transparent)` }}
      title={`${rate.k}/${rate.n}`}
    >
      {(v * 100).toFixed(0)}% <span className="text-[var(--color-faint)]">({rate.k}/{rate.n})</span>
    </td>
  )
}
