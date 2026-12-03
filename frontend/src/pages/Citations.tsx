import { Link } from 'react-router-dom'
import { ChartCard, KpiCard, Notice } from '../components/Cards'
import { FilterBar } from '../components/FilterBar'
import { PageHeader } from '../components/PageHeader'
import { exportHref, filtersToQuery, getJSON } from '../lib/api'
import { useFilters } from '../lib/filters'
import { buttonClass, monthLabel } from '../lib/ui'
import { useApi } from '../lib/useApi'

type Summary = {
  months: string[]; month: string | null; compare_month: string | null; n_answers: number; answers_with_citations: number
  top_urls: { url: string; domain: string; type: string; count: number; ais: string[]; questions: string[] }[]
  by_citation_type: Record<string, number>; by_site_category: Record<string, number>
  cited_not_named: { response_id: number; ai_id: string; question_id: string }[]
  new_urls: string[]; dropped_urls: string[]
}

const TYPE_LABEL: Record<string, string> = { own: 'Own (Dospara / GALLERIA)', competitor: 'Competitor', third_party: 'Third party', official: 'Official / maker', other: 'Other', unknown: 'Unclassified' }
const CATEGORY_LABEL: Record<string, string> = { major_media: 'Major media', affiliate: 'Affiliate / comparison', own: 'Own site', competitor: 'Competitor site',
  official: 'Official', community: 'Community / Q&A', needs_checking: 'Needs checking' }

/** Count bars sorted largest first; every bar carries its number, so colour never carries meaning alone. */
function Counts({ data, labels, own }: { data: Record<string, number>; labels: Record<string, string>; own?: string }) {
  const entries = Object.entries(data).sort((a, b) => b[1] - a[1])
  const max = Math.max(1, ...entries.map(([, n]) => n))
  if (!entries.length) return <p className="text-[13px] text-muted">Nothing recorded for these filters.</p>
  return (
    <div className="flex flex-col gap-2">
      {entries.map(([k, n]) => (
        <div key={k} className="grid grid-cols-[170px_1fr_32px] items-center gap-2.5 text-[13px]" title={`${labels[k] ?? k}: ${n}`}>
          <span className={k === own ? 'font-semibold' : ''}>{labels[k] ?? k}</span>
          <div className="h-3 rounded-[3px]" style={{ width: `${(n / max) * 100}%`, background: k === own ? 'var(--color-galleria)' : 'var(--color-other)' }} />
          <span className="text-right tabular">{n}</span>
        </div>
      ))}
    </div>
  )
}

function UrlList({ urls, empty }: { urls: string[]; empty: string }) {
  if (!urls.length) return <p className="text-[13px] text-muted">{empty}</p>
  return (
    <ul className="flex max-h-64 flex-col gap-1 overflow-y-auto text-[13px]">
      {urls.map((u) => <li key={u} className="break-all"><a className="text-accent hover:text-accent-hover" href={u} target="_blank" rel="noopener noreferrer">{u}</a></li>)}
    </ul>
  )
}

export function Citations() {
  const [f] = useFilters()
  const q = filtersToQuery(f)
  const res = useApi(() => getJSON<Summary>('/citations/summary', q), q.toString())
  const ais = useApi(() => getJSON<{ id: string; name: string }[]>('/settings/ai-targets'), 'ai-targets')
  const name = (a: string) => ais.data?.find((x) => x.id === a)?.name ?? a
  const d = res.data
  const ownCited = d ? (d.by_citation_type.own ?? 0) : 0
  return (
    <>
      <PageHeader title="Citations" meta={d?.month ? `${monthLabel(d.month)}${d.compare_month ? ` · new and dropped vs ${monthLabel(d.compare_month)}` : ' · first month: no comparison'}` : undefined}
        actions={<>
          <a className={buttonClass.secondary} href={exportHref('citations', 'csv', f)} download>Export CSV</a>
          <a className={buttonClass.secondary} href={exportHref('citations', 'xlsx', f)} download>Excel</a>
        </>} />
      <FilterBar count={d?.month ? `${d.n_answers} collected answers` : undefined} />
      {res.error && <Notice tone="error">Could not load citations ({res.error}).</Notice>}
      {d && !d.month && <Notice>No survey data yet.</Notice>}
      {d?.month && <>
        <div className="grid grid-cols-[repeat(auto-fit,minmax(200px,1fr))] gap-3">
          <KpiCard label="Answers citing sources" value={`${d.answers_with_citations}`} note={`of ${d.n_answers} collected answers`} />
          <KpiCard label="Citations of own pages" value={`${ownCited}`} note="dospara.co.jp / galleria.net links" />
          <KpiCard label="Own page cited, GALLERIA not named" value={`${d.cited_not_named.length}`} note="answers to fix with clearer pages" />
          <KpiCard label="New / dropped URLs" value={`${d.new_urls.length} / ${d.dropped_urls.length}`} note={d.compare_month ? `vs ${monthLabel(d.compare_month)}` : 'baseline month'} />
        </div>
        <ChartCard title={d.top_urls[0] ? `${d.top_urls[0].domain} is the most cited page` : 'No URLs were cited'} subtitle="Top 20 URLs by number of citations">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[720px] text-[13px]">
              <thead><tr className="text-left text-xs text-ink-3"><th className="py-1 font-medium">URL</th><th className="font-medium">Type</th>
                <th className="font-medium">Cited</th><th className="font-medium">AIs</th><th className="font-medium">Questions</th></tr></thead>
              <tbody>{d.top_urls.map((u) => (
                <tr key={u.url} className="border-t border-line-soft align-top">
                  <td className="max-w-[420px] py-1.5 pr-3"><a className="break-all text-accent hover:text-accent-hover" href={u.url} target="_blank" rel="noopener noreferrer">{u.url}</a></td>
                  <td className={u.type === 'own' ? 'font-semibold text-galleria' : ''}>{TYPE_LABEL[u.type] ?? u.type}</td>
                  <td className="tabular">{u.count}</td>
                  <td className="text-xs">{u.ais.map(name).join(', ')}</td>
                  <td className="text-xs tabular">{u.questions.join(', ')}</td>
                </tr>))}</tbody>
            </table>
          </div>
        </ChartCard>
        <div className="grid grid-cols-[repeat(auto-fit,minmax(360px,1fr))] gap-3 max-sm:grid-cols-1">
          <ChartCard title="Who gets cited" subtitle="Citations by type of site"><Counts data={d.by_citation_type} labels={TYPE_LABEL} own="own" /></ChartCard>
          <ChartCard title="What kind of pages" subtitle="Cited pages by category (site survey)"><Counts data={d.by_site_category} labels={CATEGORY_LABEL} own="own" /></ChartCard>
        </div>
        <div className="grid grid-cols-[repeat(auto-fit,minmax(300px,1fr))] gap-3">
          <ChartCard title="Own page cited, GALLERIA not named" subtitle="The AI read our page but recommended something else">
            {d.cited_not_named.length ? (
              <ul className="flex flex-col gap-1 text-[13px]">{d.cited_not_named.map((c) => (
                <li key={c.response_id}><Link className="text-accent hover:text-accent-hover" to={`/responses?months=${d.month}&id=${c.response_id}`}>{name(c.ai_id)} · {c.question_id}</Link></li>))}</ul>
            ) : <p className="text-[13px] text-muted">None this month.</p>}
          </ChartCard>
          <ChartCard title={`New URLs (${d.new_urls.length})`} subtitle="Cited this month, not in the comparison month"><UrlList urls={d.new_urls} empty={d.compare_month ? 'No new URLs.' : 'First month: nothing to compare.'} /></ChartCard>
          <ChartCard title={`Dropped URLs (${d.dropped_urls.length})`} subtitle="Cited in the comparison month, not this month"><UrlList urls={d.dropped_urls} empty="No dropped URLs." /></ChartCard>
        </div>
      </>}
    </>
  )
}
