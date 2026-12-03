import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ChartCard, Notice } from '../components/Cards'
import { PageHeader } from '../components/PageHeader'
import { getJSON, sendJSON, type AITarget, type QuestionRow } from '../lib/api'
import { buttonClass, monthLabel, plural } from '../lib/ui'
import { useApi } from '../lib/useApi'

export type CollectStatus = {
  phase: 'idle' | 'collecting' | 'analysing' | 'done' | 'failed' | 'stopped'
  run_id?: number; month?: string; error?: string; note?: string
  analysis?: { done: number; total: number }
  per_ai?: Record<string, { total: number; done: number; failed: number }>
  current?: { ai_id: string; question_id: string; question_text: string } | null
  failed?: { key: string; ai_id: string; question_id: string; status: string; status_reason: string }[]
}

const ATTEMPTS: Record<string, number> = { A: 2, B: 2, C: 1, D: 1 }
const busy = (p?: string) => p === 'collecting' || p === 'analysing'

export function Collect() {
  const [st, setSt] = useState<CollectStatus>({ phase: 'idle' })
  const [month, setMonth] = useState(() => new Date().toISOString().slice(0, 7))
  const [error, setError] = useState<string | null>(null)
  const ais = useApi(() => getJSON<AITarget[]>('/settings/ai-targets'), 'ai-targets')
  const qs = useApi(() => getJSON<QuestionRow[]>('/questions'), 'questions')
  const on = (ais.data ?? []).filter((a) => a.allowed_modes.includes('automatic'))
  const active = (qs.data ?? []).filter((q) => q.active)
  const answers = active.reduce((n, q) => n + (ATTEMPTS[q.group] ?? 1), 0) * on.length
  const name = (id: string) => ais.data?.find((a) => a.id === id)?.name ?? id

  useEffect(() => {  // follow the job while it runs
    let live = true
    const load = () => getJSON<CollectStatus>('/collect/status').then((s) => live && setSt(s)).catch(() => {})
    load()
    const t = setInterval(() => { if (busy(st.phase)) load() }, 2000)
    return () => { live = false; clearInterval(t) }
  }, [st.phase])

  async function call(path: string, body?: unknown) {
    setError(null)
    try { setSt(await sendJSON<CollectStatus>('POST', path, body)) } catch (e) { setError((e as Error).message) }
  }

  const per = Object.entries(st.per_ai ?? {})
  const total = per.reduce((n, [, p]) => n + p.total, 0)
  const done = per.reduce((n, [, p]) => n + p.done, 0)

  return (
    <>
      <PageHeader title="Collect" meta="Asks every active question in each AI, saves the answers, then analyses them" />
      {error && <Notice tone="error">{error}</Notice>}

      <ChartCard title={busy(st.phase) ? 'Collecting now' : 'Collect this month'}
        subtitle={`${plural(active.length, 'active question')} × ${on.map((a) => a.name).join(', ') || 'no AI switched on'} · about ${plural(answers, 'answer')}`}>
        <div className="flex flex-wrap items-end gap-3">
          <label className="flex flex-col gap-1 text-xs text-muted">Survey month
            <input type="month" className="h-11 rounded-md border border-[#D0D5DD] bg-surface px-3 text-sm" value={month}
              disabled={busy(st.phase)} onChange={(e) => setMonth(e.target.value)} /></label>
          {busy(st.phase)
            ? <button className={`${buttonClass.secondary} h-11`} onClick={() => call('/collect/stop')}>Stop</button>
            : <button className={`${buttonClass.primary} h-11 px-8 text-base`} disabled={!on.length || !active.length}
                onClick={() => call('/collect/start', { month })}>Collect</button>}
        </div>
        <p className="mt-3 text-xs text-muted">
          The app opens each AI in its own browser window on this PC, types each question, waits for the full answer and saves it with its sources and a screenshot.
          Anything that fails is tried once more. Stopping is safe: press Collect again to carry on.</p>
      </ChartCard>

      {st.phase !== 'idle' && (
        <ChartCard
          title={st.phase === 'collecting' ? `Asking ${done + 1 > total ? total : done + 1} of ${total}`
            : st.phase === 'analysing' ? 'Analysing the answers'
            : st.phase === 'done' ? `${st.month ? monthLabel(st.month) : ''} collected and analysed`
            : st.phase === 'stopped' ? 'Stopped — press Collect to carry on'
            : 'Collection stopped with an error'}
          subtitle={st.phase === 'collecting' && st.current ? `${name(st.current.ai_id)} · ${st.current.question_id} · ${st.current.question_text}` : st.note || undefined}>
          {st.phase === 'failed' && <Notice tone="error">{st.error}</Notice>}
          {st.phase === 'analysing' && st.analysis && (
            <p className="text-[13px] text-ink-3 tabular">{st.analysis.done} of {st.analysis.total || '…'} answers analysed</p>)}
          <div className="mt-2 flex flex-col gap-3">
            {per.map(([ai, p]) => (
              <div key={ai} className="grid grid-cols-[160px_1fr_auto] items-center gap-3 text-[13px]">
                <span className="font-medium">{name(ai)}</span>
                <div className="h-2.5 overflow-hidden rounded bg-line-soft" role="progressbar" aria-label={`${name(ai)} progress`} aria-valuenow={p.done} aria-valuemax={p.total}>
                  <div className="h-full bg-galleria transition-[width]" style={{ width: `${(p.done / (p.total || 1)) * 100}%` }} />
                </div>
                <span className="text-xs text-muted tabular">{p.done} / {p.total}{p.failed ? ` · ${p.failed} not collected` : ''}</span>
              </div>
            ))}
          </div>
          {st.phase === 'done' && (
            <div className="mt-4 flex flex-wrap gap-2">
              <Link className={buttonClass.primary} to={`/?months=${st.month}`}>See the summary</Link>
              <Link className={buttonClass.secondary} to={`/responses?months=${st.month}`}>Read the answers</Link>
            </div>
          )}
          {(st.failed?.length ?? 0) > 0 && !busy(st.phase) && (
            <div className="mt-4">
              <h3 className="mb-1 text-xs font-medium text-ink-3">Not collected after a second try ({st.failed!.length})</h3>
              <ul className="text-[13px]">{st.failed!.map((f) => (
                <li key={f.key} className="border-t border-line-soft py-1.5">{name(f.ai_id)} · {f.question_id} — {f.status}{f.status_reason ? `: ${f.status_reason}` : ''}</li>))}</ul>
              <p className="mt-1 text-xs text-muted">Usually a login or bot check in that AI's window. Sign in there once, then collect again next month (or now, for a new month label).</p>
            </div>
          )}
        </ChartCard>
      )}
    </>
  )
}
