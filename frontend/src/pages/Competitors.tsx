import { useEffect, useMemo, useState } from "react"
import { Card, CardHeader } from "../components/cards/Card"
import { useFilters } from "../hooks/useFilters"
import { getJSON, type Kpis, type KpisResponse } from "../lib/api"

type Breakdown = { by: string; breakdown: Record<string, Kpis> }

const AIS: { id: string; label: string }[] = [
  { id: "A1", label: "ChatGPT" },
  { id: "A3", label: "AI Overview" },
  { id: "A3b", label: "AI Mode" },
  { id: "A4", label: "Perplexity" },
]

const OWN_GROUP = new Set(["GALLERIA", "ガレリア", "Dospara", "ドスパラ", "raytrek", "レイトレック"])

export function Competitors() {
  const filters = useFilters()
  const [overall, setOverall] = useState<KpisResponse | null>(null)
  const [byAi, setByAi] = useState<Breakdown | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [hideOwn, setHideOwn] = useState(true)
  const [topN, setTopN] = useState(15)

  useEffect(() => {
    const qs = new URLSearchParams()
    if (filters.month) qs.set("months", filters.month)
    if (filters.group) qs.set("group", filters.group)
    if (filters.comparableOnly) qs.set("comparable_only", "true")
    const q = qs.toString()
    setError(null)
    Promise.all([
      getJSON<KpisResponse>(`/kpis${q ? "?" + q : ""}`),
      getJSON<Breakdown>(`/kpis/breakdown?by=ai_id${q ? "&" + q : ""}`),
    ])
      .then(([o, b]) => { setOverall(o); setByAi(b) })
      .catch((e) => setError(String(e)))
  }, [filters.month, filters.group, filters.comparableOnly])

  const share = useMemo(() => {
    const raw = overall?.kpis.share_of_voice ?? []
    return hideOwn ? raw.filter((b) => !OWN_GROUP.has(b.brand)) : raw
  }, [overall, hideOwn])

  const brands = useMemo(() => share.slice(0, topN).map((b) => b.brand), [share, topN])

  const perAi = useMemo(() => {
    const out: Record<string, Record<string, { answers: number; share: number }>> = {}
    for (const b of brands) out[b] = {}
    const bd = byAi?.breakdown ?? {}
    for (const brand of brands) {
      for (const ai of AIS) {
        const row = bd[ai.id]?.share_of_voice?.find((s) => s.brand === brand)
        out[brand][ai.id] = row ? { answers: row.answers, share: row.share } : { answers: 0, share: 0 }
      }
    }
    return out
  }, [byAi, brands])

  if (!filters.month) {
    return <Card className="p-4 text-[12px] text-[var(--color-faint)]">Pick a month to see competitor share.</Card>
  }

  return (
    <div className="space-y-4">
      <Card className="flex flex-wrap items-center gap-3 p-3 text-[12px]">
        <label className="flex items-center gap-2 text-[var(--color-ink-3)]">
          <input type="checkbox" data-testid="hide-own" checked={hideOwn} onChange={(e) => setHideOwn(e.target.checked)} />
          Hide own-group brands (GALLERIA / Dospara / raytrek)
        </label>
        <label className="ml-auto flex items-center gap-2 text-[var(--color-ink-3)]">
          Top N
          <select value={topN} onChange={(e) => setTopN(Number(e.target.value))}
            className="rounded-md border border-[var(--color-line)] px-2 py-1 text-[12px]">
            {[10, 15, 25, 50].map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
        </label>
        <span className="text-[var(--color-faint)]">
          n_collected = {overall?.n_collected ?? 0}{filters.group ? ` · group ${filters.group}` : ""}
        </span>
      </Card>

      {error && <Card className="p-3 text-[12px] text-[var(--color-alert)]">{error}</Card>}

      <Card data-testid="share-card">
        <CardHeader title="Brand share-of-voice" />
        <div className="space-y-1.5 p-3 text-[12px]">
          {share.length === 0 && <div className="text-[var(--color-faint)]">No brands mentioned in this slice.</div>}
          {share.slice(0, topN).map((b) => (
            <div key={b.brand} data-testid={`share-${b.brand}`} className="flex items-center gap-3">
              <div className="w-32 truncate" title={b.brand}>{b.brand}</div>
              <div className="h-2 flex-1 rounded bg-[var(--color-line)]">
                <div className="h-2 rounded bg-[var(--color-accent)]" style={{ width: `${Math.round(b.share * 100)}%` }} />
              </div>
              <div className="tabular w-24 text-right text-[var(--color-faint)]">
                {(b.share * 100).toFixed(1)}% · {b.answers}
              </div>
            </div>
          ))}
        </div>
      </Card>

      <Card data-testid="per-ai">
        <CardHeader title="Per-AI share (answers mentioning brand)" />
        <div className="overflow-x-auto p-3">
          <table className="min-w-full text-[11px]">
            <thead>
              <tr>
                <th className="sticky left-0 bg-[var(--color-surface)] px-2 py-1 text-left text-[var(--color-ink-3)]">Brand</th>
                {AIS.map((ai) => (
                  <th key={ai.id} className="px-2 py-1 text-right text-[var(--color-ink-3)]">{ai.label}</th>
                ))}
                <th className="px-2 py-1 text-right text-[var(--color-ink-3)]">Overall</th>
              </tr>
            </thead>
            <tbody>
              {brands.map((brand) => {
                const total = share.find((s) => s.brand === brand)
                return (
                  <tr key={brand} data-testid={`row-${brand}`} className="border-t border-[var(--color-line)]">
                    <td className="sticky left-0 bg-[var(--color-surface)] px-2 py-1">{brand}</td>
                    {AIS.map((ai) => {
                      const cell = perAi[brand][ai.id]
                      return (
                        <td key={ai.id} className="px-2 py-1 text-right tabular"
                          style={cell.share > 0 ? {
                            background: `color-mix(in srgb, var(--color-accent) ${Math.round(Math.min(cell.share, 1) * 60)}%, transparent)`
                          } : undefined}>
                          {cell.answers > 0 ? `${(cell.share * 100).toFixed(0)}% · ${cell.answers}` : "—"}
                        </td>
                      )
                    })}
                    <td className="px-2 py-1 text-right tabular font-medium">
                      {total ? `${(total.share * 100).toFixed(1)}% · ${total.answers}` : "—"}
                    </td>
                  </tr>
                )
              })}
              {brands.length === 0 && (
                <tr><td colSpan={AIS.length + 2} className="px-2 py-3 text-[var(--color-faint)]">No brands to show.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
