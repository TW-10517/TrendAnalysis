import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ChartCard, Notice } from '../components/Cards'
import { FilterBar } from '../components/FilterBar'
import { PageHeader } from '../components/PageHeader'
import { highlight } from '../lib/highlight'
import { exportHref, filtersToQuery, getJSON, sendJSON } from '../lib/api'
import { useFilters } from '../lib/filters'
import { buttonClass, plural } from '../lib/ui'
import { useApi } from '../lib/useApi'

type Row = {
  id: number; run_id: number; ai_id: string; question_id: string; question_group: string; question_text: string
  attempt: number; status: string; collector_mode: string; interpretation: string | null; galleria_score: number | null
  own_group_score: number | null; galleria_rank: number | null; sentiment: string | null; needs_review: boolean; overridden?: string[]
}
type Detail = Row & {
  text: string; status_reason: string; model_name: string; has_screenshot: boolean; highlights: string[]
  overrides: Record<string, string | number>
  label: { interpretation: string; galleria_score: number; own_group_score: number; galleria_rank: number | null
           reasons: Record<string, string>; specs: Record<string, unknown>; sentiment: string; needs_review: boolean } | null
  brands: { brand: string; rank: number | null; recommended: boolean; score: number; products: string[] }[]
  citations: { position: number; url_canonical: string; url_raw: string; domain: string; title: string; placement: string; citation_type: string; special: string }[]
}

const QUEUES = [
  { id: '', label: 'All answers' }, { id: 'needs_review', label: 'Needs review' }, { id: 'unknown_brands', label: 'Unknown brands' },
  { id: 'not_shown', label: 'AI Overview not shown' }, { id: 'not_collected', label: 'Not collected' },
]
const EDITABLE = {
  interpretation: { label: 'Read "AI PC" as', options: ['gpu', 'npu', 'both', 'unclear'] },
  galleria_score: { label: 'GALLERIA score', options: [3, 2, 1, 0, -1] },
  own_group_score: { label: 'Own-group score', options: [3, 2, 1, 0, -1] },
  sentiment: { label: 'Tone', options: ['positive', 'neutral', 'negative'] },
} as const
const SCORE_TEXT: Record<string, string> = { '3': '3 · first pick', '2': '2 · recommended', '1': '1 · mentioned', '0': '0 · not named', '-1': '−1 · negative' }
const PAGE = 50

function LabelEditor({ d, onSaved }: { d: Detail; onSaved: () => void }) {
  const [error, setError] = useState<string | null>(null)
  if (!d.label) return <p className="text-[13px] text-muted">Not analysed yet. Analysis runs automatically after Collect.</p>
  const label = d.label
  return (
    <div className="grid grid-cols-2 gap-2">
      {(Object.keys(EDITABLE) as (keyof typeof EDITABLE)[]).map((f) => {
        const value = d.overrides[f] ?? label[f]
        return (
          <label key={f} className="flex flex-col gap-1 text-xs text-muted">
            <span>{EDITABLE[f].label}{f in d.overrides && <span className="ml-1.5 rounded bg-warn-tint px-1 text-[10px] font-semibold text-warn">Corrected</span>}</span>
            <select className="h-8 rounded-md border border-[#D0D5DD] bg-surface px-2 text-[13px] text-ink" value={String(value)}
              onChange={async (e) => {
                setError(null)
                const v = typeof EDITABLE[f].options[0] === 'number' ? Number(e.target.value) : e.target.value
                try {
                  await sendJSON('POST', '/overrides', { target: 'response_label', natural_key: `response:${d.id}`, field: f, value: v })
                  onSaved()
                } catch (err) { setError((err as Error).message) }
              }}>
              {EDITABLE[f].options.map((o) => <option key={o} value={String(o)}>{SCORE_TEXT[String(o)] && f !== 'interpretation' && f !== 'sentiment' ? SCORE_TEXT[String(o)] : o}</option>)}
            </select>
          </label>
        )
      })}
      {error && <div className="col-span-2"><Notice tone="error">{error}</Notice></div>}
      <p className="col-span-2 text-xs text-muted">Corrections apply everywhere: KPIs, exports and reports. The analyser's own label is kept.</p>
    </div>
  )
}

function DetailPanel({ id, names, onClose, onChanged }: { id: number; names: Record<string, string>; onClose: () => void; onChanged: () => void }) {
  const [rev, setRev] = useState(0)
  const res = useApi(() => getJSON<Detail>(`/responses/${id}`), `resp-${id}-${rev}`)
  const d = res.data
  return (
    <aside aria-label="Answer detail" className="flex min-w-0 flex-col gap-4 rounded-card border border-line bg-surface p-4.5 lg:sticky lg:top-4 lg:max-h-[calc(100vh-2rem)] lg:overflow-y-auto">
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="text-xs text-muted tabular">{d ? `${names[d.ai_id] ?? d.ai_id} · ${d.question_id} · attempt ${d.attempt} · run #${d.run_id}` : 'Loading…'}</div>
          <h2 className="mt-1 text-[15px] font-semibold">{d?.question_text}</h2>
        </div>
        <button className="text-[13px] text-ink-3 hover:text-ink" onClick={onClose} aria-label="Close detail">Close</button>
      </div>
      {res.error && <Notice tone="error">{res.error}</Notice>}
      {d && <>
        {d.status !== 'ok' && <Notice>{d.status}{d.status_reason ? `: ${d.status_reason}` : ''}</Notice>}
        <LabelEditor d={d} onSaved={() => { setRev((n) => n + 1); onChanged() }} />
        {d.brands.length > 0 && (
          <table className="text-[13px]">
            <thead><tr className="text-left text-xs text-ink-3"><th className="py-1 font-medium">Brand</th><th className="font-medium">Rank</th><th className="font-medium">Score</th><th className="font-medium">Reason</th></tr></thead>
            <tbody>{[...d.brands].sort((a, b) => (a.rank ?? 99) - (b.rank ?? 99)).map((b) => (
              <tr key={b.brand} className="border-t border-line-soft align-top">
                <td className={`py-1.5 ${b.brand === 'GALLERIA' ? 'font-semibold' : ''}`}>{b.brand}{b.products.length > 0 && <div className="text-xs text-muted">{b.products.join(', ')}</div>}</td>
                <td className="tabular">{b.rank ?? '–'}</td><td className="tabular">{b.score}</td>
                <td className="text-xs text-ink-3">{d.label?.reasons?.[b.brand] ?? ''}</td>
              </tr>))}</tbody>
          </table>
        )}
        <div>
          <h3 className="mb-1 text-xs font-medium text-ink-3">Answer{d.model_name ? ` · ${d.model_name}` : ''}</h3>
          <div className="max-h-96 overflow-y-auto whitespace-pre-wrap rounded-md bg-page p-3 text-[13px] leading-relaxed">
            {d.text ? highlight(d.text, d.highlights) : <span className="text-muted">No answer text.</span>}
          </div>
        </div>
        {d.citations.length > 0 && (
          <div>
            <h3 className="mb-1 text-xs font-medium text-ink-3">Cited sources ({d.citations.filter((c) => c.url_canonical).length})</h3>
            <ol className="flex flex-col gap-1 text-[13px]">
              {d.citations.map((c) => c.url_canonical ? (
                <li key={`${c.position}-${c.url_canonical}`} className="flex gap-2">
                  <span className="w-5 text-right text-xs text-muted tabular">{c.position}</span>
                  <span className="min-w-0"><a className="break-all text-accent hover:text-accent-hover" href={c.url_canonical} target="_blank" rel="noopener noreferrer">{c.title || c.domain}</a>
                    <span className="ml-1.5 text-xs text-muted">{c.domain} · {c.citation_type || 'unclassified'}{c.placement !== 'body' ? ` · ${c.placement}` : ''}</span></span>
                </li>) : <li key={`s-${c.position}`} className="text-xs text-muted">{c.special}</li>)}
            </ol>
          </div>
        )}
        {d.has_screenshot && (
          <div>
            <h3 className="mb-1 text-xs font-medium text-ink-3">Screenshot as captured</h3>
            <a href={`/api/responses/${d.id}/screenshot`} target="_blank" rel="noopener noreferrer">
              <img src={`/api/responses/${d.id}/screenshot`} alt={`Page captured for ${d.question_id}`} className="w-full rounded-md border border-line" loading="lazy" /></a>
          </div>
        )}
      </>}
    </aside>
  )
}

export function Responses() {
  const [f] = useFilters()
  const [params, setParams] = useSearchParams()
  const queue = params.get('queue') ?? ''
  const selected = Number(params.get('id')) || null
  const filterKey = `${filtersToQuery(f)}|${queue}`
  const [paging, setPaging] = useState({ key: filterKey, page: 0 })
  const page = paging.key === filterKey ? paging.page : 0  // a new filter starts at the first page
  const setPage = (n: number) => setPaging({ key: filterKey, page: n })
  const [rev, setRev] = useState(0)
  const set = (k: string, v: string | null) => setParams((p) => { const n = new URLSearchParams(p); if (v) n.set(k, v); else n.delete(k); return n }, { replace: true })
  const q = filtersToQuery(f)
  if (queue) q.set('queue', queue)
  q.set('limit', String(PAGE)); q.set('offset', String(page * PAGE))
  const res = useApi(() => getJSON<{ total: number; items: Row[] }>('/responses', q), `${q}-${rev}`)
  const ais = useApi(() => getJSON<{ id: string; name: string }[]>('/settings/ai-targets'), 'ai-targets')
  const names = Object.fromEntries((ais.data ?? []).map((a) => [a.id, a.name]))
  const total = res.data?.total ?? 0

  return (
    <>
      <PageHeader title="Response explorer" meta="Read every answer, check its labels and correct them"
        actions={<>
          <a className={buttonClass.secondary} href={exportHref('responses', 'csv', f)} download>Export CSV</a>
          <a className={buttonClass.secondary} href={exportHref('responses', 'xlsx', f)} download>Excel</a>
        </>} />
      <FilterBar compare={false} count={res.data ? plural(total, 'answer') : undefined} />
      <div className="flex flex-wrap items-center gap-2" role="tablist" aria-label="Review queues">
        {QUEUES.map((x) => (
          <button key={x.id} role="tab" aria-selected={queue === x.id} onClick={() => { setPage(0); set('queue', x.id || null) }}
            className={`h-8 rounded-full px-3 text-[13px] ${queue === x.id ? 'bg-accent text-white' : 'border border-line bg-surface text-ink-3 hover:text-ink'}`}>{x.label}</button>
        ))}
        {(f.question ?? []).map((qid) => (
          <button key={qid} className="h-8 rounded-full border border-accent px-3 text-[13px] text-accent" onClick={() => set('question', null)}
            aria-label={`Remove question filter ${qid}`}>Question {qid} ×</button>
        ))}
      </div>
      {res.error && <Notice tone="error">Could not load answers ({res.error}).</Notice>}
      <div className={`grid gap-3 ${selected ? 'lg:grid-cols-[minmax(0,1fr)_minmax(360px,460px)]' : ''}`}>
        <ChartCard title={queue ? `${QUEUES.find((x) => x.id === queue)?.label}: ${total}` : plural(total, 'answer')} subtitle="Select an answer to read it and correct its labels">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] table-fixed text-[13px] [&_td]:pr-3 [&_th]:pr-3">
              <colgroup><col className="w-28" /><col /><col className="w-28" /><col className="w-20" /><col className="w-20" /><col className="w-14" /><col className="w-16" /></colgroup>
              <thead><tr className="text-left text-xs text-ink-3">
                <th className="py-1 font-medium">AI</th><th className="font-medium">Question</th><th className="font-medium">Status</th>
                <th className="font-medium">Reading</th><th className="font-medium">GALLERIA</th><th className="font-medium">Rank</th><th />
              </tr></thead>
              <tbody>
                {(res.data?.items ?? []).map((r) => (
                  <tr key={r.id} onClick={() => set('id', String(r.id))} aria-selected={selected === r.id}
                    className={`cursor-pointer border-t border-line-soft hover:bg-line-soft ${selected === r.id ? 'bg-accent-tint/50' : ''}`}>
                    <td className="py-2">{names[r.ai_id] ?? r.ai_id}</td>
                    <td title={r.question_text}>
                      <button className="block w-full truncate text-left outline-none focus-visible:ring-2 focus-visible:ring-accent" onClick={() => set('id', String(r.id))}>
                        <span className="mr-1.5 text-muted tabular">{r.question_id}#{r.attempt}</span>{r.question_text}</button></td>
                    <td className={`truncate ${r.status === 'ok' ? '' : 'text-warn'}`} title={r.status}>{r.status}</td>
                    <td>{r.interpretation ?? '–'}</td>
                    <td className="tabular">{r.galleria_score ?? '–'}{r.overridden?.length ? <span className="ml-1 text-[10px] font-semibold text-warn" title={`Corrected: ${r.overridden.join(', ')}`}>●</span> : null}</td>
                    <td className="tabular">{r.galleria_rank ?? '–'}</td>
                    <td className="text-right">{r.needs_review && <span className="rounded bg-warn-tint px-1.5 py-0.5 text-[11px] font-semibold text-warn">Review</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {res.data && !res.data.items.length && <p className="py-4 text-[13px] text-muted">{queue ? 'Nothing in this queue.' : 'No answers match these filters.'}</p>}
          </div>
          {total > PAGE && (
            <div className="mt-3 flex items-center gap-3 text-[13px]">
              <button className={buttonClass.secondary} disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button>
              <span className="text-muted tabular">{page * PAGE + 1}–{Math.min(total, (page + 1) * PAGE)} of {total}</span>
              <button className={buttonClass.secondary} disabled={(page + 1) * PAGE >= total} onClick={() => setPage(page + 1)}>Next</button>
            </div>
          )}
        </ChartCard>
        {selected && <DetailPanel key={selected} id={selected} names={names} onClose={() => set('id', null)} onChanged={() => setRev((n) => n + 1)} />}
      </div>
    </>
  )
}
