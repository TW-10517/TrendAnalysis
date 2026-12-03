import clsx from "clsx"
import { useState } from "react"
import { useFilters } from "../hooks/useFilters"
import { useApi } from "../hooks/useApi"
import { fetchKpis, fetchBreakdown, fetchTopUrls, type Rate, type Kpis } from "../lib/api"
import { KpiCard } from "../components/cards/KpiCard"
import { ChartCard } from "../components/cards/ChartCard"
import { TableCard } from "../components/cards/TableCard"
import { Card } from "../components/cards/Card"
import { pct, num } from "../lib/format"

const AI_LABELS: Record<string, string> = {
  A1: "ChatGPT",
  A3: "AI Overview",
  A3b: "AI Mode",
  A4: "Perplexity",
}

export function Overview() {
  const filters = useFilters()
  const dep = JSON.stringify(filters)
  const kpis = useApi(() => fetchKpis(filters), [dep])
  const byAi = useApi(() => fetchBreakdown("ai_id", filters), [dep])
  const topUrls = useApi(() => fetchTopUrls(20, filters), [dep])

  if (kpis.loading || byAi.loading || topUrls.loading) return <Loading />
  if (kpis.error) return <ErrorBox message={kpis.error} />

  const k = kpis.data?.kpis
  const nCollected = kpis.data?.n_collected ?? 0
  const alerts = buildAlerts(k, nCollected, byAi.data?.breakdown ?? {})
  const dospara = (topUrls.data ?? []).filter((u) => /dospara\.co\.jp/.test(u.domain)).slice(0, 3)

  return (
    <div className="space-y-6">
      <KpiRow k={k} n={nCollected} />
      <div className="grid gap-6 lg:grid-cols-2">
        <ChartCard title="Mention & first-place rate by AI">
          <BreakdownBars breakdown={byAi.data?.breakdown ?? {}} />
        </ChartCard>
        <ChartCard title="Brand share of voice">
          <BrandShare share={k?.share_of_voice ?? []} byAi={byAi.data?.breakdown ?? {}} />
        </ChartCard>
      </div>
      <div className="grid gap-6 lg:grid-cols-[2fr_1fr]">
        <TableCard title="Top cited URLs" exportHref={`/api/export/citations.csv?months=${filters.month}`}>
          <TopUrlsTable rows={topUrls.data ?? []} />
        </TableCard>
        <div className="space-y-6">
          <DospoaraCitations rows={dospara} />
          <RiskAlerts alerts={alerts} />
        </div>
      </div>
    </div>
  )
}

function KpiRow({ k, n }: { k: Kpis | undefined; n: number }) {
  if (!k) return null
  const cards: { label: string; rate: Rate }[] = [
    { label: "GALLERIA mention rate", rate: k.mention_rate },
    { label: "First-place rate", rate: k.first_place_rate },
    { label: "Own-group mention rate", rate: k.own_group_mention_rate },
    { label: "Mention rate when GPU reading", rate: k.mention_rate_when_gpu },
    { label: "Own-domain citation rate", rate: k.own_domain_citation_rate },
  ]
  return (
    <div data-testid="kpi-row" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
      {cards.map((c) => (
        <KpiCard
          key={c.label}
          label={c.label}
          value={pct(c.rate.value)}
          range={
            c.rate.low != null && c.rate.high != null && c.rate.n > 0
              ? `[${(c.rate.low * 100).toFixed(1)}, ${(c.rate.high * 100).toFixed(1)}]`
              : null
          }
          n={c.rate.n}
        />
      ))}
      <div className="col-span-full text-[11px] text-[var(--color-faint)]">
        n = {num(n)} answers collected
      </div>
    </div>
  )
}

function BreakdownBars({ breakdown }: { breakdown: Record<string, Kpis> }) {
  const rows = Object.entries(breakdown).sort(([a], [b]) => a.localeCompare(b))
  if (rows.length === 0) return <Empty text="No AI data for this month" />
  const max = Math.max(
    ...rows.flatMap(([, v]) => [v.mention_rate.value ?? 0, v.first_place_rate.value ?? 0]),
    0.1,
  )
  return (
    <div data-testid="by-ai" className="space-y-3">
      {rows.map(([ai, v]) => (
        <div key={ai} className="grid grid-cols-[8rem_1fr] items-center gap-3">
          <div className="text-[12px] text-[var(--color-ink-2)]">{AI_LABELS[ai] ?? ai}</div>
          <div className="space-y-1">
            <Bar label="Mention" value={v.mention_rate.value} max={max} color="var(--color-galleria)" />
            <Bar label="First place" value={v.first_place_rate.value} max={max} color="var(--color-accent)" />
          </div>
        </div>
      ))}
    </div>
  )
}

function Bar({
  label,
  value,
  max,
  color,
}: {
  label: string
  value: number | null
  max: number
  color: string
}) {
  const w = value != null && max > 0 ? Math.max(1, (value / max) * 100) : 0
  return (
    <div className="flex items-center gap-2">
      <div className="h-3 w-full rounded-sm bg-[var(--color-line-soft)]">
        <div
          style={{ width: `${w}%`, background: color }}
          className="h-3 rounded-sm"
          aria-label={label}
        />
      </div>
      <div className="tabular w-16 text-right text-[11px] text-[var(--color-ink-3)]">
        {value == null ? "—" : pct(value)}
      </div>
    </div>
  )
}

const OWN_GROUP_BRANDS = new Set(["GALLERIA", "ガレリア", "Dospara", "ドスパラ", "raytrek", "レイトレック"])

function BrandShare({ share, byAi }: { share: Kpis["share_of_voice"]; byAi: Record<string, Kpis> }) {
  const [hideOwn, setHideOwn] = useState(false)
  const [showMatrix, setShowMatrix] = useState(false)
  const filtered = hideOwn ? share.filter((b) => !OWN_GROUP_BRANDS.has(b.brand)) : share
  const top = filtered.slice(0, 8)
  if (share.length === 0) return <Empty text="No brand mentions yet" />
  return (
    <div data-testid="brand-share" className="space-y-3">
      <div className="flex flex-wrap items-center gap-3 text-[11px] text-[var(--color-ink-3)]">
        <label className="flex items-center gap-1.5">
          <input type="checkbox" data-testid="hide-own" checked={hideOwn} onChange={(e) => setHideOwn(e.target.checked)} />
          Hide own-group (GALLERIA / Dospara / raytrek)
        </label>
        <button type="button" data-testid="toggle-matrix" onClick={() => setShowMatrix((v) => !v)}
          className="ml-auto rounded-md border border-[var(--color-line)] px-2 py-0.5 hover:bg-[var(--color-page)]">
          {showMatrix ? "Hide per-AI matrix" : "Show per-AI matrix"}
        </button>
      </div>
      {top.length === 0 ? <Empty text="No brands match the current filter" /> : top.map((b) => (
        <div key={b.brand} className="grid grid-cols-[8rem_1fr_3.5rem] items-center gap-3">
          <div className="truncate text-[12px] text-[var(--color-ink-2)]" title={b.brand}>
            {b.brand}
          </div>
          <div className="h-3 w-full rounded-sm bg-[var(--color-line-soft)]">
            <div
              style={{
                width: `${Math.max(1, b.share * 100)}%`,
                background:
                  b.brand === "GALLERIA" ? "var(--color-galleria)" :
                  b.brand === "mouse" || b.brand === "mouse computer" ? "var(--color-mouse)" :
                  "var(--color-other)",
              }}
              className="h-3 rounded-sm"
            />
          </div>
          <div className="tabular text-right text-[11px] text-[var(--color-ink-3)]">
            {pct(b.share, 0)}
          </div>
        </div>
      ))}
      {showMatrix && <PerAiMatrix brands={top.map((b) => b.brand)} byAi={byAi} />}
    </div>
  )
}

function PerAiMatrix({ brands, byAi }: { brands: string[]; byAi: Record<string, Kpis> }) {
  const ais = ["A1", "A3", "A3b", "A4"]
  return (
    <div data-testid="per-ai-matrix" className="mt-2 overflow-x-auto rounded-md border border-[var(--color-line)]">
      <table className="min-w-full text-[11px]">
        <thead>
          <tr>
            <th className="px-2 py-1 text-left text-[var(--color-ink-3)]">Brand</th>
            {ais.map((a) => <th key={a} className="px-2 py-1 text-right text-[var(--color-ink-3)]">{AI_LABELS[a] ?? a}</th>)}
          </tr>
        </thead>
        <tbody>
          {brands.map((brand) => (
            <tr key={brand} data-testid={`matrix-${brand}`} className="border-t border-[var(--color-line)]">
              <td className="px-2 py-1">{brand}</td>
              {ais.map((a) => {
                const row = byAi[a]?.share_of_voice?.find((s) => s.brand === brand)
                return (
                  <td key={a} className="px-2 py-1 text-right tabular"
                    style={row && row.share > 0 ? {
                      background: `color-mix(in srgb, var(--color-accent) ${Math.round(Math.min(row.share, 1) * 60)}%, transparent)`
                    } : undefined}>
                    {row && row.answers > 0 ? `${(row.share * 100).toFixed(0)}% · ${row.answers}` : "—"}
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function TopUrlsTable({ rows }: { rows: { url_canonical: string; domain: string; count: number }[] }) {
  if (rows.length === 0) return <Empty text="No citations yet" />
  return (
    <table className="w-full text-[12px]">
      <thead>
        <tr className="border-b border-[var(--color-line)] text-left text-[var(--color-muted)]">
          <th className="px-4 py-2 font-medium">Domain</th>
          <th className="px-4 py-2 font-medium">URL</th>
          <th className="px-4 py-2 text-right font-medium">Count</th>
        </tr>
      </thead>
      <tbody>
        {rows.slice(0, 10).map((r) => (
          <tr key={r.url_canonical} className="border-b border-[var(--color-line-soft)]">
            <td className="px-4 py-2 text-[var(--color-ink-2)]">{r.domain}</td>
            <td className="truncate px-4 py-2 text-[var(--color-ink-3)]" title={r.url_canonical}>
              {r.url_canonical}
            </td>
            <td className="tabular px-4 py-2 text-right text-[var(--color-ink)]">{r.count}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function DospoaraCitations({ rows }: { rows: { url_canonical: string; domain: string; count: number }[] }) {
  return (
    <Card data-testid="dospara-cites" className="p-4">
      <div className="text-[13px] font-semibold">Dospara citations</div>
      <div className="mt-1 text-[11px] text-[var(--color-muted)]">dospara.co.jp pages cited this month</div>
      {rows.length === 0 ? (
        <div className="mt-3 text-[12px] text-[var(--color-muted)]">None yet.</div>
      ) : (
        <ul className="mt-3 space-y-2">
          {rows.map((r) => (
            <li key={r.url_canonical} className="text-[12px]">
              <div className="truncate text-[var(--color-ink-2)]" title={r.url_canonical}>
                {r.url_canonical}
              </div>
              <div className="tabular text-[11px] text-[var(--color-faint)]">{r.count} citations</div>
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}

type Alert = { kind: "warn" | "alert"; text: string }

function buildAlerts(k: Kpis | undefined, n: number, byAi: Record<string, Kpis>): Alert[] {
  const out: Alert[] = []
  if (n === 0) {
    out.push({ kind: "alert", text: "No collected answers for this month — start a Run survey." })
    return out
  }
  if (n < 50) out.push({ kind: "warn", text: `Only ${n} answers collected; KPIs are unstable below n=50.` })
  const expected = ["A1", "A3", "A3b", "A4"]
  const missing = expected.filter((a) => !(a in byAi))
  if (missing.length > 0) {
    out.push({ kind: "warn", text: `No data for ${missing.map((a) => AI_LABELS[a] ?? a).join(", ")}.` })
  }
  if (k && k.mention_rate.value != null && k.mention_rate.value < 0.3) {
    out.push({ kind: "warn", text: `GALLERIA mention rate below 30% (${pct(k.mention_rate.value)}).` })
  }
  if (k && k.cited_not_named > 0) {
    out.push({ kind: "warn", text: `Dospara cited but GALLERIA not named in ${k.cited_not_named} answers.` })
  }
  return out
}

function RiskAlerts({ alerts }: { alerts: Alert[] }) {
  return (
    <Card data-testid="risk-alerts" className="p-4">
      <div className="text-[13px] font-semibold">Risk alerts</div>
      {alerts.length === 0 ? (
        <div className="mt-2 text-[12px] text-[var(--color-muted)]">All clear.</div>
      ) : (
        <ul className="mt-3 space-y-2">
          {alerts.map((a, i) => (
            <li
              key={i}
              className={clsx(
                "rounded-md px-3 py-2 text-[12px]",
                a.kind === "alert"
                  ? "bg-[var(--color-alert-tint)] text-[var(--color-alert)]"
                  : "bg-[var(--color-warn-tint)] text-[var(--color-warn)]",
              )}
            >
              {a.text}
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}

function Loading() {
  return (
    <div data-testid="loading" className="text-[12px] text-[var(--color-muted)]">
      Loading…
    </div>
  )
}

function ErrorBox({ message }: { message: string }) {
  return (
    <Card data-testid="error" className="p-4">
      <div className="text-[13px] font-semibold text-[var(--color-alert)]">Could not load Overview</div>
      <div className="mt-1 text-[12px] text-[var(--color-ink-3)]">{message}</div>
    </Card>
  )
}

function Empty({ text }: { text: string }) {
  return <div className="text-[12px] text-[var(--color-muted)]">{text}</div>
}
