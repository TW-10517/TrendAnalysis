import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ChartCard, Notice } from '../components/Cards'
import { FilterBar } from '../components/FilterBar'
import { PageHeader } from '../components/PageHeader'
import { exportHref, filtersToQuery, getJSON, sendJSON } from '../lib/api'
import { useFilters } from '../lib/filters'
import { buttonClass, plural } from '../lib/ui'
import { useApi } from '../lib/useApi'

type Site = {
  id: number; url_canonical: string; domain: string; site_category: string; category_reason: string; galleria_listed: boolean | null
  galleria_position: number | null; competitors_listed: string[]; matched_competitors: string[]; contribution: string
  next_action: string; priority: number; consecutive_months: number; citation_count: number; fetch_status: string
  owner: string; action_status: string; note: string
}
const VIEWS = [
  { id: 'driving', label: 'Driving competitor picks', hint: 'GALLERIA not listed, and the page likely shaped a competitor recommendation (strong or medium)' },
  { id: 'all', label: 'All cited sites', hint: 'Every surveyed page, highest priority first' },
  { id: 'review', label: 'Review queue', hint: 'Pages the survey could not read or classify' },
]
const STATUS = [{ id: 'todo', label: 'To do' }, { id: 'in_progress', label: 'In progress' }, { id: 'done', label: 'Done' }, { id: 'wont_do', label: "Won't do" }]
const CONTRIB: Record<string, string> = { strong: 'bg-alert-tint text-alert', medium: 'bg-warn-tint text-warn', weak: 'bg-line-soft text-ink-3', none: 'bg-line-soft text-faint' }

function ActionCells({ s, onSaved }: { s: Site; onSaved: () => void }) {
  const [owner, setOwner] = useState(s.owner)
  const [error, setError] = useState<string | null>(null)
  const save = async (patch: Partial<{ owner: string; status: string; note: string }>) => {
    setError(null)
    try { await sendJSON('PUT', '/sites/action', { url: s.url_canonical, ...patch }); onSaved() }
    catch (e) { setError((e as Error).message) }
  }
  return <>
    <td><input aria-label={`Owner for ${s.domain}`} className="h-8 w-28 rounded border border-[#D0D5DD] px-2 text-[13px]" value={owner}
      placeholder="Assign" onChange={(e) => setOwner(e.target.value)} onBlur={() => owner !== s.owner && save({ owner })} /></td>
    <td><select aria-label={`Status for ${s.domain}`} className="h-8 rounded border border-[#D0D5DD] bg-surface px-2 text-[13px]" value={s.action_status}
      onChange={(e) => save({ status: e.target.value })}>{STATUS.map((x) => <option key={x.id} value={x.id}>{x.label}</option>)}</select>
      {error && <div className="text-xs text-alert">{error}</div>}</td>
  </>
}

export function Sites() {
  const [f] = useFilters()
  const [params, setParams] = useSearchParams()
  const view = params.get('view') ?? 'driving'
  const [rev, setRev] = useState(0)
  const q = filtersToQuery({ ...f, compare_month: null })
  if (view === 'review') q.set('queue', 'review')
  q.set('limit', '500')
  const path = view === 'driving' ? '/sites/driving' : '/sites'
  const res = useApi(() => getJSON<Site[] | { total: number; items: Site[] }>(path, q).then((r) => (Array.isArray(r) ? r : r.items)), `${path}?${q}-${rev}`)
  const rows = res.data ?? []
  const current = VIEWS.find((v) => v.id === view)!
  const open = rows.filter((r) => r.action_status !== 'done' && r.action_status !== 'wont_do').length

  return (
    <>
      <PageHeader title="Site actions" meta="Pages the AIs cite, what they say about GALLERIA, and what to do next"
        actions={<>
          <a className={buttonClass.secondary} href={exportHref('sites', 'csv', f)} download>Export CSV</a>
          <a className={buttonClass.secondary} href={exportHref('sites', 'xlsx', f)} download>Excel</a>
        </>} />
      <FilterBar compare={false} count={res.data ? `${plural(rows.length, 'site')} · ${open} open` : undefined} />
      <div className="flex flex-wrap gap-2" role="tablist" aria-label="Site lists">
        {VIEWS.map((v) => (
          <button key={v.id} role="tab" aria-selected={view === v.id}
            onClick={() => setParams((p) => { const n = new URLSearchParams(p); n.set('view', v.id); return n }, { replace: true })}
            className={`h-8 rounded-full px-3 text-[13px] ${view === v.id ? 'bg-accent text-white' : 'border border-line bg-surface text-ink-3 hover:text-ink'}`}>{v.label}</button>
        ))}
      </div>
      {res.error && <Notice tone="error">Could not load sites ({res.error}).</Notice>}
      <ChartCard title={`${current.label}: ${rows.length}`} subtitle={current.hint}>
        {rows.length ? (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[1000px] text-[13px]">
              <thead><tr className="text-left text-xs text-ink-3">
                <th className="py-1 font-medium">Priority</th><th className="font-medium">Page</th><th className="font-medium">Category</th>
                <th className="font-medium">Influence</th><th className="font-medium">GALLERIA</th><th className="font-medium">Competitors on page</th>
                <th className="font-medium">Months</th><th className="font-medium">Next action</th><th className="font-medium">Owner</th><th className="font-medium">Status</th>
              </tr></thead>
              <tbody>{rows.map((s) => (
                <tr key={s.id} className="border-t border-line-soft align-top">
                  <td className="py-2 tabular">{s.priority}</td>
                  <td className="max-w-64 pr-2"><a className="break-all text-accent hover:text-accent-hover" href={s.url_canonical} target="_blank" rel="noopener noreferrer">{s.domain || s.url_canonical}</a>
                    <div className="text-xs text-muted tabular">cited {s.citation_count}×{s.fetch_status !== 'ok' ? ` · page not read (${s.fetch_status})` : ''}</div></td>
                  <td>{s.site_category}{s.category_reason && <div className="text-xs text-muted">{s.category_reason}</div>}</td>
                  <td><span className={`rounded px-1.5 py-0.5 text-[11px] font-semibold ${CONTRIB[s.contribution] ?? ''}`}>{s.contribution}</span></td>
                  <td>{s.galleria_listed == null ? '–' : s.galleria_listed ? `Listed${s.galleria_position ? ` #${s.galleria_position}` : ''}` : <span className="font-semibold text-alert">Not listed</span>}</td>
                  <td className="text-xs">{(s.matched_competitors.length ? s.matched_competitors : s.competitors_listed).join(', ') || '–'}</td>
                  <td className="tabular">{s.consecutive_months}</td>
                  <td className="max-w-56 pr-2">{s.next_action}</td>
                  <ActionCells s={s} onSaved={() => setRev((n) => n + 1)} />
                </tr>))}</tbody>
            </table>
          </div>
        ) : <p className="text-[13px] text-muted">{view === 'review' ? 'Nothing to review.' : 'No sites yet. The site survey runs during analysis.'}</p>}
      </ChartCard>
    </>
  )
}
