import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ChartCard, KpiCard, Notice, type Change } from '../components/Cards'
import { FilterBar } from '../components/FilterBar'
import { PageHeader } from '../components/PageHeader'
import { filtersToQuery, getJSON, pct, type Rate } from '../lib/api'
import { useFilters } from '../lib/filters'
import { buttonClass, monthLabel } from '../lib/ui'
import { useApi } from '../lib/useApi'

type Cell = { rank: number | null; named: boolean; answers: number }
type Risk = { ai: string; question: string; kind: string; quote: string }
export type OverviewData = {
  empty: boolean; months: string[]; month: string; compare_month: string | null
  runs: { id: number; label: string; started_at: string | null; ended_at: string | null }[]
  n_rows: number; n_collected: number
  kpis: { mention_rate: Rate; first_place_rate: Rate; gpu_reading_rate: Rate }
  diff: Record<string, { change: number | null; notable: boolean }> | null
  own_cited_named: { k: number; n: number }
  own_family_rank: { rank: number | null; answers: number; leader: { family: string; answers: number; own: boolean } | null }
  by_ai: { ai_id: string; n: number; mention_rate: Rate; first_place_rate: Rate }[]
  brand_families: { family: string; answers: number; own: boolean; rank: number }[]
  heatmap: { question_id: string; cells: Record<string, Cell> }[]
  own_citations: { ai_id: string; citing: number; named: number }[]
  risks: { alerts: Risk[]; notes: string[] }
  ai_names: Record<string, string>; question_text: Record<string, string>
}

const SUFFIX: Record<number, string> = { 1: 'st', 2: 'nd', 3: 'rd' }
const ordinal = (n: number) => `${n}${SUFFIX[n] ?? 'th'}`
const share = (k: number, n: number) => (n ? `${Math.round((k / n) * 100)}%` : '–')
const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`
const of = (r: Rate, what = 'answer') => `${r.k} of ${plural(r.n, what)}`
const range = (r: Rate) => (r.n && r.low != null && r.high != null ? `${Math.round(r.low * 100)}–${Math.round(r.high * 100)}%` : undefined)
/** "Mouse (G-Tune, NEXTGEAR, DAIV)" -> "Mouse" */
const shortFamily = (family: string) => family.split(' (')[0]
const aiName = (d: OverviewData, id: string) => d.ai_names[id] ?? id

/** null = no compare month (the card says Baseline); undefined = no comparison for this KPI (no badge). */
function change(d: OverviewData, key?: string): Change | undefined {
  if (!d.diff) return null
  const c = key ? d.diff[key] : undefined
  return c && c.change != null ? { pts: c.change * 100, notable: c.notable } : undefined
}

/** One horizontal bar with its value printed beside it (identity is never colour alone). */
function Bar({ rate, color, title }: { rate: Rate; color: string; title: string }) {
  return (
    <div className="flex items-center gap-2" title={`${title}: ${of(rate)}`}>
      <div className="h-3 rounded-[3px]" style={{ width: `${Math.max((rate.value ?? 0) * 80, 0.6)}%`, background: color }} />
      <span className="text-xs tabular">{pct(rate)}</span>
    </div>
  )
}

function ByAi({ d }: { d: OverviewData }) {
  const rows = d.by_ai.filter((a) => a.n > 0)
  const top = [...rows].sort((a, b) => (b.mention_rate.value ?? 0) - (a.mention_rate.value ?? 0))[0]
  const title = top && (top.mention_rate.value ?? 0) > 0
    ? `${aiName(d, top.ai_id)} names GALLERIA most often`
    : 'No AI named GALLERIA in this selection'
  return (
    <ChartCard title={title} subtitle="Mention rate and first-place rate by AI, %">
      <div className="mb-3 flex gap-4 text-xs text-ink-3">
        <span className="flex items-center gap-1.5"><span className="size-2.5 rounded-sm bg-galleria" />Mentioned</span>
        <span className="flex items-center gap-1.5"><span className="size-2.5 rounded-sm bg-galleria-2" />Ranked first</span>
      </div>
      <div className="flex flex-col gap-3.5">
        {rows.map((a) => (
          <div key={a.ai_id} className="grid grid-cols-[150px_1fr] items-center gap-3">
            <div className="text-[13px] font-medium">{aiName(d, a.ai_id)}
              <div className="text-[11.5px] font-normal text-muted tabular">n = {a.n}</div></div>
            <div className="flex flex-col gap-1">
              <Bar rate={a.mention_rate} color="var(--color-galleria)" title="Mentioned" />
              <Bar rate={a.first_place_rate} color="var(--color-galleria-2)" title="Ranked first" />
            </div>
          </div>
        ))}
        {!rows.length && <div className="text-[13px] text-muted">No collected answers for these filters.</div>}
      </div>
    </ChartCard>
  )
}

type Family = OverviewData['brand_families'][number]

function brandsTitle(fams: Family[]): string {
  const own = fams.find((f) => f.own)
  const lead = fams[0]
  if (!own) return 'GALLERIA was not named in this selection'
  if (own.rank === 1) return `GALLERIA leads with ${plural(own.answers, 'answer')}`
  return `GALLERIA is ${ordinal(own.rank)}, ${plural(lead.answers - own.answers, 'answer')} behind ${shortFamily(lead.family)}`
}

function familyColor(f: Family): string {
  if (f.own) return 'var(--color-galleria)'
  if (f.family.startsWith('Mouse')) return 'var(--color-mouse)'
  return 'var(--color-other)'
}

function Brands({ d }: { d: OverviewData }) {
  const fams = d.brand_families
  const lead = fams[0]
  return (
    <ChartCard title={brandsTitle(fams)} subtitle={`Answers mentioning each maker (groups A + B, n = ${d.n_collected})`}>
      <div className="flex flex-col gap-2.5">
        {fams.map((f) => (
          <div key={f.family} className="grid grid-cols-[170px_1fr_28px] items-center gap-2.5 text-[13px]"
            title={`${f.family}: ${f.answers} of ${d.n_collected} answers`}>
            <span className={f.own ? 'font-semibold' : ''}>{f.family}</span>
            <div className="h-3.5 rounded-[3px]" style={{ width: `${(f.answers / (lead?.answers || 1)) * 100}%`, background: familyColor(f) }} />
            <span className="text-right tabular">{f.answers}</span>
          </div>
        ))}
        {!fams.length && <div className="text-[13px] text-muted">No brands were named.</div>}
      </div>
    </ChartCard>
  )
}

const CELL = {
  1: 'bg-heat-1 text-white', 2: 'bg-heat-2 text-[#0B3B36]', 3: 'bg-heat-3 text-[#0B3B36]',
  named: 'bg-heat-3 text-[#0B3B36]', none: 'bg-heat-0 text-faint', missing: 'bg-surface text-faint border border-dashed border-line',
}

/** Class, visible text and tooltip for one heatmap cell. */
function cellView(c: Cell | undefined): [string, string, string] {
  if (!c) return [CELL.missing, 'n/a', 'Not collected']
  if (c.rank) return [CELL[Math.min(c.rank, 3) as 1 | 2 | 3], ordinal(c.rank), `Ranked ${ordinal(c.rank)}`]
  if (c.named) return [CELL.named, 'Named', 'Named without a ranking']
  return [CELL.none, '—', 'Not mentioned']
}

function Heatmap({ d }: { d: OverviewData }) {
  const ais = [...new Set(d.heatmap.flatMap((h) => Object.keys(h.cells)))].sort()
  const missed = d.heatmap.filter((h) => !Object.values(h.cells).some((c) => c.named)).length
  return (
    <ChartCard title={`Use-case questions: ${missed} of ${d.heatmap.length} have no GALLERIA mention`}
      subtitle="GALLERIA's best rank in the answer, group B · select a cell to read the answers">
      <div className="overflow-x-auto">
        <table className="w-full min-w-[420px] border-separate border-spacing-[3px] text-[12.5px]">
          <thead><tr className="text-xs text-ink-3">
            <th className="p-1 text-left font-medium">Question</th>
            {ais.map((a) => <th key={a} className="font-medium">{aiName(d, a)}</th>)}
          </tr></thead>
          <tbody>
            {d.heatmap.map((h) => (
              <tr key={h.question_id}>
                <td className="max-w-[260px] truncate p-1 text-ink-2" title={d.question_text[h.question_id]}>
                  <span className="mr-1.5 text-muted tabular">{h.question_id}</span>{d.question_text[h.question_id]}
                </td>
                {ais.map((a) => {
                  const c = h.cells[a]
                  const [cls, text, tip] = cellView(c)
                  return (
                    <td key={a} className={`h-6.5 rounded text-center font-semibold ${cls}`}>
                      <Link className="block outline-none focus-visible:ring-2 focus-visible:ring-accent" title={`${tip} · ${c?.answers ?? 0} answer(s)`}
                        to={`/responses?months=${d.month}&question=${h.question_id}&ai=${a}`}>{text}</Link>
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
        {!d.heatmap.length && <div className="text-[13px] text-muted">No group B answers in this selection.</div>}
      </div>
    </ChartCard>
  )
}

function ownCitationsTitle({ k, n }: OverviewData['own_cited_named']): string {
  if (!n) return 'No answer cited dospara.co.jp or galleria.net'
  if (k / n >= 0.75) return 'Dospara citations usually come with a GALLERIA mention'
  return 'Dospara is cited, but often without naming GALLERIA'
}

function OwnCitations({ d }: { d: OverviewData }) {
  return (
    <ChartCard title={ownCitationsTitle(d.own_cited_named)} subtitle="Answers citing dospara.co.jp or galleria.net, and how many of them name GALLERIA">
      <div className="grid grid-cols-[repeat(auto-fit,minmax(120px,1fr))] gap-2.5">
        {d.own_citations.map((c) => (
          <div key={c.ai_id} className="rounded-card border border-line p-3" title={`${c.named} of ${c.citing} citing answers name GALLERIA`}>
            <div className="text-xs text-ink-3">{aiName(d, c.ai_id)}</div>
            <div className="mt-1 text-[22px] font-bold tabular">{c.named} <span className="text-[13px] font-medium text-muted">of {c.citing}</span></div>
            <div className="mt-2 h-1.5 rounded-[3px] bg-line-soft"><div className="h-1.5 rounded-[3px] bg-galleria" style={{ width: share(c.named, c.citing) }} /></div>
          </div>
        ))}
      </div>
    </ChartCard>
  )
}

const KIND: Record<string, string> = { negative_mention: 'Negative mention of GALLERIA' }

function Risks({ d }: { d: OverviewData }) {
  const [all, setAll] = useState(false)
  const alerts = d.risks.alerts
  const shown = all ? alerts : alerts.slice(0, 3)
  return (
    <ChartCard title="Risk alerts" action={alerts.length > 3 && (
      <button className="text-[13px] font-medium text-accent hover:text-accent-hover" onClick={() => setAll(!all)}>
        {all ? 'Show fewer' : `View all ${alerts.length}`}</button>)}>
      {shown.map((a, i) => {
        const high = a.kind !== 'negative_mention'
        const kindLabel = KIND[a.kind] ?? a.kind
        return (
          <div key={i} className="flex items-start gap-2.5 border-t border-line-soft py-2.5">
            <span className={`flex-none rounded px-1.5 py-0.5 text-[11px] font-bold ${high ? 'bg-alert-tint text-alert' : 'bg-warn-tint text-warn'}`}>
              {high ? 'High' : 'Medium'}</span>
            <div>
              <div className="text-[13px] font-medium">{a.quote || kindLabel}</div>
              <div className="mt-0.5 text-xs text-muted">{kindLabel} · {aiName(d, a.ai)} · {a.question}</div>
            </div>
          </div>
        )
      })}
      {!alerts.length && <div className="text-[13px] text-muted">No misinformation or negative mentions found.</div>}
      {d.risks.notes.map((n) => <div key={n} className="mt-2 text-xs text-warn">{n}</div>)}
    </ChartCard>
  )
}

function familyRankNote({ rank, answers, leader }: OverviewData['own_family_rank']): string {
  if (!rank) return 'GALLERIA group not named'
  if (rank === 1 || !leader) return `${plural(answers, 'answer')} · leads`
  return `${plural(answers, 'answer')} · ${shortFamily(leader.family)} leads with ${leader.answers}`
}

function OverviewBody({ d, loading }: { d: OverviewData; loading: boolean }) {
  const k = d.kpis
  const fam = d.own_family_rank
  return (
    <div className={loading ? 'opacity-60 transition-opacity' : ''} aria-busy={loading}>
      <div className="grid grid-cols-[repeat(auto-fit,minmax(190px,1fr))] gap-3">
        <KpiCard label="GALLERIA mention rate" value={pct(k.mention_rate)} change={change(d, 'mention_rate')}
          note={of(k.mention_rate)} range={range(k.mention_rate)} />
        <KpiCard label="First-place rate" value={pct(k.first_place_rate)} change={change(d, 'first_place_rate')}
          note={of(k.first_place_rate)} range={range(k.first_place_rate)} />
        <KpiCard label="Brand-group share rank" value={fam.rank ? `#${fam.rank}` : '–'} change={change(d)}
          note={familyRankNote(fam)} />
        <KpiCard label="Dospara cited → GALLERIA named" value={share(d.own_cited_named.k, d.own_cited_named.n)}
          change={change(d)} note={`${d.own_cited_named.k} of ${plural(d.own_cited_named.n, 'citing answer')}`} />
        <KpiCard label="Big words read as GPU PCs" value={pct(k.gpu_reading_rate)} change={change(d, 'gpu_reading_rate')}
          note={of(k.gpu_reading_rate, 'group A answer')} range={range(k.gpu_reading_rate)} />
      </div>
      <div className="mt-3 grid grid-cols-[repeat(auto-fit,minmax(380px,1fr))] gap-3 max-sm:grid-cols-1">
        <ByAi d={d} />
        <Brands d={d} />
      </div>
      <div className="mt-3 grid grid-cols-[repeat(auto-fit,minmax(380px,1fr))] gap-3 max-sm:grid-cols-1">
        <Heatmap d={d} />
        <div className="flex min-w-0 flex-col gap-3">
          <OwnCitations d={d} />
          <Risks d={d} />
        </div>
      </div>
    </div>
  )
}

export function Overview() {
  const [f] = useFilters()
  const q = filtersToQuery(f)
  const res = useApi(() => getJSON<OverviewData>('/overview', q), q.toString())
  const d = res.data
  const loaded = d && !d.empty ? d : undefined
  const run = loaded?.runs.at(-1)
  const meta = loaded
    && `${loaded.runs.map((r) => `Run #${r.id}`).join(', ')} · ${monthLabel(loaded.month)} · ${loaded.n_rows} answers, ${loaded.n_collected} collected in groups A + B`
  return (
    <>
      <PageHeader title="Overview" meta={meta} actions={<>
        {run && <a className={buttonClass.secondary} href={`/api/reports/${run.id}/pdf?draft=true`}>Export report</a>}
        <Link className={buttonClass.primary} to="/run">Start new run</Link>
      </>} />
      <FilterBar count={loaded && `n = ${loaded.n_collected} answers`} />
      {res.error && <Notice tone="error">Could not load the overview ({res.error}). Check that the app is running, then reload.</Notice>}
      {d?.empty && <Notice>No survey data yet. Start a run from Run survey, or import November's results, and the overview fills in.</Notice>}
      {loaded && <OverviewBody d={loaded} loading={res.loading} />}
    </>
  )
}
