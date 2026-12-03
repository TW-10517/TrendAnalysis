import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ChartCard, Notice } from '../components/Cards'
import { FilterBar } from '../components/FilterBar'
import { PageHeader } from '../components/PageHeader'
import { filtersToQuery, getJSON } from '../lib/api'
import { useFilters } from '../lib/filters'
import { monthLabel } from '../lib/ui'
import { useApi } from '../lib/useApi'

type Cell = { galleria: number | null; own_group: number | null; rank: number | null; collected: number; answers: number; response_ids: number[]; statuses: string[] }
type Grid = { months: string[]; month: string | null; ais: string[]; ai_names: Record<string, string>
  rows: { question_id: string; group: string; text: string; cells: Record<string, Cell> }[] }
type Measure = 'galleria' | 'own_group'

const GROUP_LABEL: Record<string, string> = { A: 'Big words', B: 'Use cases', C: 'Brand questions' }
// Sequential steps of the approved heat ramp; negative scores use the alert tint (a different job: risk).
const STEPS = [
  { min: 2.5, cls: 'bg-heat-1 text-white', label: '3 · first pick' },
  { min: 1.5, cls: 'bg-heat-2 text-[#0B3B36]', label: '2 · recommended' },
  { min: 0.01, cls: 'bg-heat-3 text-[#0B3B36]', label: '1 · mentioned' },
  { min: -0.01, cls: 'bg-heat-0 text-faint', label: '0 · not named' },
  { min: -Infinity, cls: 'bg-alert-tint text-alert', label: '−1 · negative' },
]
const stepOf = (v: number) => STEPS.find((s) => v >= s.min)!

function CellLink({ c, q, ai, month, measure, aiName }: { c: Cell | undefined; q: string; ai: string; month: string; measure: Measure; aiName: string }) {
  if (!c) return <span className="block rounded border border-dashed border-line py-1 text-faint">n/a</span>
  const v = c[measure]
  const to = c.response_ids.length === 1
    ? `/responses?months=${month}&id=${c.response_ids[0]}`
    : `/responses?months=${month}&question=${q}&ai=${ai}`
  const tip = `${aiName} · ${q}: ${v == null ? 'not collected' : `mean ${v}`}${c.rank ? ` · best rank ${c.rank}` : ''} · ${c.collected} of ${c.answers} answers collected`
  if (v == null) return <Link to={to} title={tip} className="block rounded border border-dashed border-warn/40 py-1 text-warn">{c.statuses.join(', ')}</Link>
  const s = stepOf(v)
  return (
    <Link to={to} title={tip} className={`block rounded py-1 font-semibold tabular outline-none focus-visible:ring-2 focus-visible:ring-accent ${s.cls}`}>
      {Number.isInteger(v) ? v : v.toFixed(1)}{measure === 'galleria' && c.rank ? <span className="ml-1 text-[11px] font-medium opacity-80">#{c.rank}</span> : null}
    </Link>
  )
}

export function Heatmap() {
  const [f] = useFilters()
  const [measure, setMeasure] = useState<Measure>('galleria')
  const q = filtersToQuery({ ...f, compare_month: null })
  const res = useApi(() => getJSON<Grid>('/heatmap', q), q.toString())
  const d = res.data
  const groups = [...new Set((d?.rows ?? []).map((r) => r.group))]
  const name = (a: string) => d?.ai_names[a] ?? a

  return (
    <>
      <PageHeader title="Heatmap" meta={d?.month ? `${monthLabel(d.month)} · mean recommendation score per AI and question` : undefined} />
      <FilterBar compare={false} />
      {res.error && <Notice tone="error">Could not load the heatmap ({res.error}).</Notice>}
      {d && !d.rows.length && <Notice>No answers for these filters yet.</Notice>}
      {d && d.rows.length > 0 && (
        <ChartCard title={measure === 'galleria' ? 'Where GALLERIA is recommended' : 'Where any own-group brand is recommended'}
          subtitle="Mean score over attempts (3 first pick … −1 negative); #n is GALLERIA's best rank. Select a cell to read the answers."
          action={
            <div role="radiogroup" aria-label="Score" className="flex rounded-md border border-line p-0.5 text-[13px]">
              {(['galleria', 'own_group'] as Measure[]).map((m) => (
                <button key={m} role="radio" aria-checked={measure === m} onClick={() => setMeasure(m)}
                  className={`rounded px-3 py-1 ${measure === m ? 'bg-accent text-white' : 'text-ink-3 hover:text-ink'}`}>
                  {m === 'galleria' ? 'GALLERIA' : 'Own group (incl. Dospara, Thirdwave)'}</button>))}
            </div>}>
          <div className="mb-3 flex flex-wrap gap-3 text-xs text-ink-3" aria-label="Legend">
            {STEPS.map((s) => <span key={s.label} className="flex items-center gap-1.5"><span className={`inline-block h-3 w-5 rounded-sm ${s.cls}`} />{s.label}</span>)}
          </div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[560px] border-separate border-spacing-[3px] text-center text-[12.5px]">
              <thead><tr className="text-xs text-ink-3"><th className="p-1 text-left font-medium">Question</th>
                {d.ais.map((a) => <th key={a} className="min-w-24 font-medium">{name(a)}</th>)}</tr></thead>
              <tbody>
                {groups.map((g) => [
                  <tr key={`g-${g}`}><th colSpan={d.ais.length + 1} className="pt-3 pb-1 text-left text-xs font-semibold text-ink-2">Group {g} · {GROUP_LABEL[g] ?? ''}</th></tr>,
                  ...d.rows.filter((r) => r.group === g).map((r) => (
                    <tr key={r.question_id}>
                      <td className="max-w-[320px] truncate p-1 text-left text-ink-2" title={r.text}><span className="mr-1.5 text-muted tabular">{r.question_id}</span>{r.text}</td>
                      {d.ais.map((a) => <td key={a}><CellLink c={r.cells[a]} q={r.question_id} ai={a} month={d.month!} measure={measure} aiName={name(a)} /></td>)}
                    </tr>)),
                ])}
              </tbody>
            </table>
          </div>
        </ChartCard>
      )}
    </>
  )
}
