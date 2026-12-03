import { Fragment, useState } from 'react'
import { ChartCard, Notice } from '../components/Cards'
import { PageHeader } from '../components/PageHeader'
import { getJSON, sendJSON, type QuestionRow } from '../lib/api'
import { buttonClass } from '../lib/ui'
import { useApi } from '../lib/useApi'

type Version = { version: number; text: string; minor: boolean; change_reason: string; valid_from: string; valid_to: string | null }
type Detail = QuestionRow & { versions: Version[] }

const GROUP_LABEL: Record<string, string> = { A: 'A · Big words', B: 'B · Use cases', C: 'C · Brand', D: 'D · Dospara' }
const field = 'rounded-md border border-[#D0D5DD] bg-surface px-3 text-sm outline-none focus-visible:ring-2 focus-visible:ring-accent'
const linkBtn = 'text-[13px] font-medium text-accent hover:text-accent-hover disabled:text-faint'
const tagsOf = (s: string) => s.split(/[\s,]+/).filter(Boolean)

function Editor({ q, onSaved, onClose }: { q: QuestionRow; onSaved: () => void; onClose: () => void }) {
  const detail = useApi(() => getJSON<Detail>(`/questions/${q.id}`), `q-${q.id}-${q.version}`)
  const [text, setText] = useState(q.text)
  const [reason, setReason] = useState('')
  const [minor, setMinor] = useState(false)
  const [tags, setTags] = useState(q.tags.join(' '))
  const [error, setError] = useState<string | null>(null)

  async function save(e: React.FormEvent) {
    e.preventDefault(); setError(null)
    try {
      if (text.trim() !== q.text) await sendJSON('PUT', `/questions/${q.id}/text`, { text, reason, minor })
      if (tags.trim() !== q.tags.join(' ')) await sendJSON('PATCH', `/questions/${q.id}`, { tags: tagsOf(tags) })
      onSaved()
    } catch (err) { setError((err as Error).message) }
  }
  const changed = text.trim() !== q.text
  return (
    <form onSubmit={save} className="flex flex-col gap-3 rounded-card border border-accent/40 bg-accent-tint/30 p-4">
      <label className="flex flex-col gap-1 text-xs text-muted">Question text
        <textarea className={`${field} min-h-16 py-2 text-[14px] text-ink`} value={text} onChange={(e) => setText(e.target.value)} /></label>
      {changed && (
        <div className="flex flex-col gap-2 text-[13px]">
          <label className="flex items-center gap-2"><input type="checkbox" className="accent-accent" checked={minor} onChange={(e) => setMinor(e.target.checked)} />
            Minor fix (typo or punctuation): months stay comparable</label>
          {!minor && <>
            <label className="flex flex-col gap-1 text-xs text-muted">Why is the wording changing?
              <input className={`${field} h-9`} value={reason} required onChange={(e) => setReason(e.target.value)} /></label>
            <p className="text-xs text-warn">A new wording starts a new comparison series: months asked with the old wording are compared only with "comparable questions only" off.</p>
          </>}
        </div>
      )}
      <label className="flex flex-col gap-1 text-xs text-muted">Tags (spaces between; lowercase, digits, _)
        <input className={`${field} h-9`} value={tags} onChange={(e) => setTags(e.target.value)} /></label>
      {error && <Notice tone="error">{error}</Notice>}
      <div className="flex gap-2">
        <button className={buttonClass.primary}>Save</button>
        <button type="button" className={buttonClass.secondary} onClick={onClose}>Cancel</button>
      </div>
      {detail.data && detail.data.versions.length > 0 && (
        <details className="text-[13px]" open={detail.data.versions.length > 1}>
          <summary className="cursor-pointer text-xs text-muted">Wording history ({detail.data.versions.length})</summary>
          <ol className="mt-2 flex flex-col gap-1.5">
            {[...detail.data.versions].reverse().map((v) => (
              <li key={v.version} className="grid grid-cols-[48px_1fr] gap-2">
                <span className="text-xs text-muted tabular">v{v.version}</span>
                <span>{v.text}<span className="block text-xs text-muted">
                  {v.valid_from.slice(0, 10)}{v.valid_to ? ` – ${v.valid_to.slice(0, 10)}` : ' – now'}
                  {v.minor ? ' · minor fix' : v.change_reason ? ` · ${v.change_reason}` : ''}</span></span>
              </li>))}
          </ol>
        </details>
      )}
    </form>
  )
}

function AddQuestion({ onAdded }: { onAdded: () => void }) {
  const [group, setGroup] = useState('B')
  const [text, setText] = useState('')
  const [tags, setTags] = useState('')
  const [error, setError] = useState<string | null>(null)
  return (
    <ChartCard title="Add a question" subtitle="New questions get the next number in their group and are asked from the next run.">
      <form className="flex flex-wrap items-end gap-2" onSubmit={async (e) => {
        e.preventDefault(); setError(null)
        try { await sendJSON('POST', '/questions', { group, text, tags: tagsOf(tags) }); setText(''); setTags(''); onAdded() }
        catch (err) { setError((err as Error).message) }
      }}>
        <label className="flex flex-col gap-1 text-xs text-muted">Group
          <select className={`${field} h-9`} value={group} onChange={(e) => setGroup(e.target.value)}>
            {Object.entries(GROUP_LABEL).map(([g, l]) => <option key={g} value={g}>{l}</option>)}</select></label>
        <label className="flex min-w-72 flex-[3] flex-col gap-1 text-xs text-muted">Question
          <input className={`${field} h-9`} required minLength={2} value={text} onChange={(e) => setText(e.target.value)} /></label>
        <label className="flex min-w-40 flex-1 flex-col gap-1 text-xs text-muted">Tags
          <input className={`${field} h-9`} value={tags} placeholder="image_generation" onChange={(e) => setTags(e.target.value)} /></label>
        <button className={buttonClass.primary}>Add question</button>
      </form>
      {error && <div className="mt-3"><Notice tone="error">{error}</Notice></div>}
    </ChartCard>
  )
}

export function Questions() {
  const [rev, setRev] = useState(0)
  const list = useApi(() => getJSON<QuestionRow[]>('/questions'), `questions-${rev}`)
  const [editing, setEditing] = useState<string | null>(null)
  const [showRetired, setShowRetired] = useState(false)
  const [msg, setMsg] = useState<{ tone: 'info' | 'error'; text: string } | null>(null)
  const reload = () => setRev((n) => n + 1)
  const all = list.data ?? []
  const shown = all.filter((q) => showRetired || q.active)
  const retired = all.length - all.filter((q) => q.active).length

  async function run(p: Promise<unknown>, ok?: string) {
    setMsg(null)
    try { await p; if (ok) setMsg({ tone: 'info', text: ok }); reload() }
    catch (e) { setMsg({ tone: 'error', text: (e as Error).message }) }
  }
  function move(id: string, by: -1 | 1) {
    const ids = all.map((q) => q.id)
    const i = ids.indexOf(id), j = i + by
    if (j < 0 || j >= ids.length) return
    ;[ids[i], ids[j]] = [ids[j], ids[i]]
    run(sendJSON('POST', '/questions/order', { ids }))
  }

  return (
    <>
      <PageHeader title="Questions" meta={`${all.length - retired} active · ${retired} retired · wording changes keep their history`}
        actions={<>
          <a className={buttonClass.secondary} href="/api/questions-export.csv" download>Export CSV</a>
          <label className={`${buttonClass.secondary} cursor-pointer`}>Import CSV
            <input type="file" accept=".csv,text/csv" className="sr-only" onChange={async (e) => {
              const file = e.target.files?.[0]; e.target.value = ''
              if (!file) return
              const csv = await file.text()
              run(sendJSON<{ added: string[]; changed: string[] }>('POST', '/questions-import', { csv })
                .then((r) => { setMsg({ tone: 'info', text: `Imported: ${r.added.length} added, ${r.changed.length} reworded.` }) }))
            }} /></label>
        </>} />
      {msg && <Notice tone={msg.tone}>{msg.text}</Notice>}
      <AddQuestion onAdded={() => { reload(); setMsg({ tone: 'info', text: 'Question added.' }) }} />
      <ChartCard title="Question bank" subtitle="Asked in this order. Retired questions stay in past months' results."
        action={<label className="flex items-center gap-2 text-xs text-muted"><input type="checkbox" className="accent-accent"
          checked={showRetired} onChange={(e) => setShowRetired(e.target.checked)} />Show retired</label>}>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-[13px]">
            <thead><tr className="text-left text-xs text-ink-3">
              <th className="w-16 py-1 font-medium">ID</th><th className="w-28 font-medium">Group</th><th className="font-medium">Question</th>
              <th className="w-40 font-medium">Tags</th><th className="w-12 font-medium">Ver.</th><th className="w-56" /></tr></thead>
            <tbody>
              {shown.map((q) => (
                <Fragment key={q.id}>
                  <tr className={`border-t border-line-soft align-top [&>td]:py-2 ${q.active ? '' : 'text-faint'}`}>
                    <td className="py-2 tabular">{q.id}</td>
                    <td>{GROUP_LABEL[q.group] ?? q.group}</td>
                    <td className="pr-3">{q.text}{!q.active && <span className="ml-2 rounded bg-line-soft px-1.5 text-[11px]">Retired</span>}</td>
                    <td className="text-xs text-muted">{q.tags.join(', ')}</td>
                    <td className="tabular">v{q.version}</td>
                    <td className="text-right whitespace-nowrap">
                      <button className={linkBtn} aria-label={`Move ${q.id} up`} onClick={() => move(q.id, -1)}>↑</button>
                      <button className={`${linkBtn} ml-2`} aria-label={`Move ${q.id} down`} onClick={() => move(q.id, 1)}>↓</button>
                      <button className={`${linkBtn} ml-4`} onClick={() => setEditing(editing === q.id ? null : q.id)}>Edit</button>
                      <button className={`${linkBtn} ml-3`} onClick={() => run(sendJSON('PATCH', `/questions/${q.id}`, { active: !q.active }),
                        q.active ? `${q.id} retired. It is no longer asked in new runs.` : `${q.id} restored.`)}>{q.active ? 'Retire' : 'Restore'}</button>
                    </td>
                  </tr>
                  {editing === q.id && (
                    <tr><td colSpan={6} className="pb-3">
                      <Editor q={q} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); reload(); setMsg({ tone: 'info', text: `${q.id} saved.` }) }} />
                    </td></tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      </ChartCard>
    </>
  )
}
