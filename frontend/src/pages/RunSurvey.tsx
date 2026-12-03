import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { ChartCard, Notice } from '../components/Cards'
import { PageHeader } from '../components/PageHeader'
import { getJSON, sendJSON, type AITarget, type QuestionRow, type RunSummary } from '../lib/api'
import { buttonClass, monthLabel, plural } from '../lib/ui'
import { useApi } from '../lib/useApi'

type Next = { key: string; question_id: string; question_text: string; attempt: number; remaining: number } | null
type Failed = { key: string; ai_id: string; question_id: string; attempt: number; status: string; status_reason: string }
export type RunState = {
  run_id: number; modes: Record<string, string>; running: boolean; current: { ai_id: string; key: string; mode: string } | null
  per_ai: Record<string, { total: number; done: number; failed: number; statuses?: Record<string, number> }>
  next: Record<string, Next>; failed: Failed[]
}

const MODE_LABEL: Record<string, string> = { assisted: 'Assisted', agent: 'Agent', automatic: 'Automatic' }
const OVERRIDES = [
  { status: 'not_shown', label: 'No AI answer shown' }, { status: 'login_wall', label: 'Login required' },
  { status: 'blocked_captcha', label: 'Bot check / CAPTCHA' }, { status: 'rate_limited', label: 'Rate limited' },
]
const field = 'h-9 rounded-md border border-[#D0D5DD] bg-surface px-3 text-sm outline-none focus-visible:ring-2 focus-visible:ring-accent'
const thisMonth = () => new Date().toISOString().slice(0, 7)

function NewRunForm({ onCreated }: { onCreated: (s: RunState) => void }) {
  const ais = useApi(() => getJSON<AITarget[]>('/settings/ai-targets'), 'ai-targets')
  const qs = useApi(() => getJSON<QuestionRow[]>('/questions'), 'questions')
  const [month, setMonth] = useState(thisMonth())
  const [label, setLabel] = useState('')
  const [modes, setModes] = useState<Record<string, string>>({})
  const [picked, setPicked] = useState<string[] | null>(null)
  const [attempts, setAttempts] = useState({ A: 2, B: 2, C: 1, D: 1 })
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const active = useMemo(() => (qs.data ?? []).filter((q) => q.active), [qs.data])
  const chosen = picked ?? active.map((q) => q.id)
  const groups = [...new Set(active.map((q) => q.group))]
  const items = active.filter((q) => chosen.includes(q.id))
    .reduce((n, q) => n + (attempts[q.group as keyof typeof attempts] ?? 1), 0) * Object.keys(modes).length

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setBusy(true); setError(null)
    try {
      onCreated(await sendJSON<RunState>('POST', '/collect/runs', { month, label, question_ids: chosen, modes, attempts }))
    } catch (err) { setError((err as Error).message) } finally { setBusy(false) }
  }

  return (
    <ChartCard title="Start a new run" subtitle="Choose the month, the AIs and how each is collected, and the questions">
      <form onSubmit={submit} className="flex flex-col gap-5">
        <div className="flex flex-wrap gap-4">
          <label className="flex flex-col gap-1 text-xs text-muted">Survey month
            <input className={field} type="month" required value={month} onChange={(e) => setMonth(e.target.value)} /></label>
          <label className="flex min-w-60 flex-1 flex-col gap-1 text-xs text-muted">Label (optional)
            <input className={field} value={label} placeholder={`Survey ${month}`} onChange={(e) => setLabel(e.target.value)} /></label>
        </div>
        <fieldset>
          <legend className="mb-2 text-[13px] font-semibold">AIs</legend>
          <div className="grid grid-cols-[repeat(auto-fit,minmax(220px,1fr))] gap-2">
            {(ais.data ?? []).map((a) => {
              const on = a.id in modes
              return (
                <div key={a.id} className={`flex items-center justify-between gap-2 rounded-card border p-3 ${on ? 'border-accent bg-accent-tint/40' : 'border-line'}`}>
                  <label className="flex items-center gap-2 text-[13px] font-medium">
                    <input type="checkbox" className="accent-accent" checked={on} onChange={(e) => {
                      const next = { ...modes }
                      if (e.target.checked) next[a.id] = a.allowed_modes[0] ?? 'assisted'; else delete next[a.id]
                      setModes(next)
                    }} />{a.name}</label>
                  <select aria-label={`${a.name} collection mode`} className="h-8 rounded-md border border-[#D0D5DD] bg-surface px-2 text-xs"
                    disabled={!on} value={modes[a.id] ?? a.allowed_modes[0]}
                    onChange={(e) => setModes({ ...modes, [a.id]: e.target.value })}>
                    {a.allowed_modes.map((m) => <option key={m} value={m}>{MODE_LABEL[m] ?? m}</option>)}
                  </select>
                </div>
              )
            })}
          </div>
          <p className="mt-2 text-xs text-muted">Only the modes cleared for each AI are offered (Settings → AI targets).</p>
        </fieldset>
        <fieldset>
          <legend className="mb-2 text-[13px] font-semibold">Questions · {chosen.length} of {active.length} active</legend>
          {groups.map((g) => (
            <div key={g} className="mb-3">
              <div className="mb-1 flex items-center gap-3 text-xs text-muted">
                <span>Group {g}</span>
                <label className="flex items-center gap-1">Attempts
                  <input type="number" min={1} max={5} className="h-7 w-14 rounded border border-[#D0D5DD] px-2 text-xs"
                    value={attempts[g as keyof typeof attempts] ?? 1}
                    onChange={(e) => setAttempts({ ...attempts, [g]: Number(e.target.value) || 1 })} /></label>
              </div>
              <div className="grid grid-cols-[repeat(auto-fill,minmax(280px,1fr))] gap-x-4 gap-y-1">
                {active.filter((q) => q.group === g).map((q) => (
                  <label key={q.id} className="flex items-start gap-2 text-[13px]" title={q.text}>
                    <input type="checkbox" className="mt-0.5 accent-accent" checked={chosen.includes(q.id)}
                      onChange={(e) => setPicked(e.target.checked ? [...chosen, q.id] : chosen.filter((x) => x !== q.id))} />
                    <span className="truncate"><span className="mr-1.5 text-muted tabular">{q.id}</span>{q.text}</span>
                  </label>
                ))}
              </div>
            </div>
          ))}
        </fieldset>
        {error && <Notice tone="error">{error}</Notice>}
        <div className="flex items-center gap-3">
          <button className={buttonClass.primary} disabled={busy || !Object.keys(modes).length || !chosen.length}>Create run</button>
          <span className="text-xs text-muted tabular">{plural(items, 'answer')} to collect</span>
        </div>
      </form>
    </ChartCard>
  )
}

function Progress({ s, names }: { s: RunState; names: Record<string, string> }) {
  return (
    <div className="flex flex-col gap-3">
      {Object.entries(s.per_ai).map(([ai, p]) => (
        <div key={ai} className="grid grid-cols-[150px_1fr_auto] items-center gap-3 text-[13px]">
          <span className="font-medium">{names[ai] ?? ai}</span>
          <div className="h-2.5 overflow-hidden rounded bg-line-soft" role="progressbar" aria-label={`${names[ai] ?? ai} progress`}
            aria-valuenow={p.done} aria-valuemax={p.total}>
            <div className="h-full bg-galleria" style={{ width: `${(p.done / (p.total || 1)) * 100}%` }} />
          </div>
          <span className="text-xs text-muted tabular">{p.done} / {p.total}{p.failed ? ` · ${p.failed} failed` : ''}</span>
        </div>
      ))}
    </div>
  )
}

function ActiveRun({ runId, initial, names, onDone }: {
  runId: number; initial: RunState | null; names: Record<string, string>; onDone: () => void
}) {
  const [s, setS] = useState<RunState | null>(initial)
  const [picked, setAi] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [copied, setCopied] = useState(false)

  useEffect(() => {  // poll while automatic collection runs; otherwise refresh once
    let live = true
    const load = () => getJSON<RunState>(`/collect/runs/${runId}`).then((x) => live && setS(x)).catch((e) => live && setError(e.message))
    load()
    const t = setInterval(() => { if (s?.running) load() }, 3000)
    return () => { live = false; clearInterval(t) }
  }, [runId, s?.running])

  async function act(path: string, body: unknown = {}) {
    setBusy(true); setError(null)
    try { setS(await sendJSON<RunState>('POST', `/collect/runs/${runId}${path}`, body)) }
    catch (e) { setError((e as Error).message) } finally { setBusy(false) }
  }

  if (!s) return <Notice>Loading run #{runId}…</Notice>
  const modes = s.modes
  const ai = picked ?? Object.keys(modes).find((a) => modes[a] === 'assisted') ?? Object.keys(modes)[0]
  const next = s.next[ai]
  const autoAis = Object.keys(modes).filter((a) => modes[a] === 'automatic')
  const left = Object.values(s.next).some(Boolean)

  return (
    <div className="flex flex-col gap-3">
      {error && <Notice tone="error">{error}</Notice>}
      <ChartCard title={left ? `Collecting run #${runId}` : `Run #${runId}: every question is collected`}
        subtitle={s.running ? `Automatic collection running${s.current ? ` · ${names[s.current.ai_id] ?? s.current.ai_id} ${s.current.key}` : ''}` : 'Answers are saved as soon as they are captured; you can stop and resume any time'}>
        <Progress s={s} names={names} />
        <div className="mt-4 flex flex-wrap gap-2">
          {autoAis.length > 0 && (s.running
            ? <button className={buttonClass.secondary} disabled={busy} onClick={() => act('/auto/stop')}>Stop automatic collection</button>
            : <button className={buttonClass.secondary} disabled={busy || !left} onClick={() => act('/auto/start', { ai_ids: autoAis })}>Start automatic collection</button>)}
          <button className={buttonClass.primary} disabled={busy || s.running}
            onClick={async () => { await act('/finish'); onDone() }}>Finish run and analyse later</button>
        </div>
      </ChartCard>

      {Object.values(modes).includes('assisted') && (
        <ChartCard title="Assisted capture" subtitle="The tool opens the AI in its own browser. You paste the question, wait for the full answer, then capture it.">
          <div className="flex flex-wrap items-center gap-2">
            <label className="flex items-center gap-2 text-xs text-muted">AI
              <select className={field} value={ai} onChange={(e) => setAi(e.target.value)}>
                {Object.keys(modes).filter((a) => modes[a] === 'assisted').map((a) => <option key={a} value={a}>{names[a] ?? a}</option>)}
              </select></label>
            <button className={buttonClass.secondary} disabled={busy || !next} onClick={() => act('/assisted/open', { ai_id: ai })}>Open {names[ai] ?? ai}</button>
          </div>
          {next ? (
            <div className="mt-4 rounded-card border border-line p-4">
              <div className="text-xs text-muted tabular">{next.question_id} · attempt {next.attempt} · {next.remaining} left for this AI</div>
              <p className="mt-1.5 text-base font-medium">{next.question_text}</p>
              <div className="mt-3 flex flex-wrap gap-2">
                <button className={buttonClass.secondary} onClick={async () => {
                  await navigator.clipboard?.writeText(next.question_text); setCopied(true); setTimeout(() => setCopied(false), 1500)
                }}>{copied ? 'Copied' : 'Copy question'}</button>
                <button className={buttonClass.primary} disabled={busy} onClick={() => act('/assisted/capture', { ai_id: ai })}>Capture answer</button>
                <select aria-label="Record a problem instead" className={field} value="" disabled={busy}
                  onChange={(e) => e.target.value && act('/assisted/capture', { ai_id: ai, status: e.target.value, reason: 'marked by the person collecting' })}>
                  <option value="">Record a problem instead…</option>
                  {OVERRIDES.map((o) => <option key={o.status} value={o.status}>{o.label}</option>)}
                </select>
              </div>
            </div>
          ) : <p className="mt-3 text-[13px] text-muted">Nothing left to collect for {names[ai] ?? ai}.</p>}
        </ChartCard>
      )}

      <ChartCard title={s.failed.length ? `${plural(s.failed.length, 'answer')} not collected` : 'No failed answers'}
        subtitle="Login walls, bot checks, time-outs and parse failures. Retry asks them again; the new answer replaces the failed one."
        action={s.failed.length > 0 && <button className={buttonClass.secondary} disabled={busy} onClick={() => act('/retry', {})}>Retry all</button>}>
        {s.failed.length > 0 && (
          <table className="w-full text-[13px]">
            <thead><tr className="text-left text-xs text-ink-3"><th className="py-1 font-medium">AI</th><th className="font-medium">Question</th><th className="font-medium">Problem</th><th /></tr></thead>
            <tbody>{s.failed.map((f) => (
              <tr key={f.key} className="border-t border-line-soft">
                <td className="py-1.5">{names[f.ai_id] ?? f.ai_id}</td>
                <td className="tabular">{f.question_id} #{f.attempt}</td>
                <td>{f.status}{f.status_reason ? ` · ${f.status_reason}` : ''}</td>
                <td className="text-right"><button className="text-accent hover:text-accent-hover" disabled={busy} onClick={() => act('/retry', { keys: [f.key] })}>Retry</button></td>
              </tr>))}</tbody>
          </table>
        )}
      </ChartCard>
    </div>
  )
}

function ImportFolder({ onImported }: { onImported: () => void }) {
  const [path, setPath] = useState('')
  const [msg, setMsg] = useState<{ tone: 'info' | 'error'; text: string } | null>(null)
  return (
    <ChartCard title="Import an agent-mode folder" subtitle="The folder the agent wrote (it holds manifest.json and responses.jsonl). Everything is checked before anything is saved.">
      <form className="flex flex-wrap gap-2" onSubmit={async (e) => {
        e.preventDefault(); setMsg(null)
        try {
          const r = await sendJSON<{ run_id: number; month: string }>('POST', '/collect/import', { path })
          setMsg({ tone: 'info', text: `Imported as run #${r.run_id} (${monthLabel(r.month)}).` }); onImported()
        } catch (err) { setMsg({ tone: 'error', text: (err as Error).message }) }
      }}>
        <input className={`${field} min-w-72 flex-1`} placeholder="C:\Users\…\agent-run-2026-12" value={path}
          onChange={(e) => setPath(e.target.value)} aria-label="Folder path" required />
        <button className={buttonClass.secondary}>Import folder</button>
      </form>
      {msg && <div className="mt-3"><Notice tone={msg.tone}>{msg.text}</Notice></div>}
    </ChartCard>
  )
}

type Job = { state: 'idle' | 'running' | 'done' | 'failed'; done?: number; total?: number; error?: string; llm?: boolean }

function AnalyseRow({ run }: { run: RunSummary }) {
  const [job, setJob] = useState<Job>({ state: 'idle' })
  useEffect(() => {
    let live = true
    const load = () => getJSON<Job>(`/collect/runs/${run.id}/analyse`).then((j) => live && setJob(j)).catch(() => {})
    load()
    const t = setInterval(() => { if (job.state === 'running') load() }, 2000)
    return () => { live = false; clearInterval(t) }
  }, [run.id, job.state])
  const start = async (use_llm: boolean) => {
    try { setJob(await sendJSON<Job>('POST', `/collect/runs/${run.id}/analyse`, { use_llm })) }
    catch (e) { setJob({ state: 'failed', error: (e as Error).message }) }
  }
  return (
    <tr className="border-t border-line-soft align-top">
      <td className="py-2 tabular">#{run.id}</td>
      <td>{monthLabel(run.month)}<div className="text-xs text-muted">{run.label}</div></td>
      <td className="tabular">{run.ok} / {run.responses}</td>
      <td className="text-xs">
        {job.state === 'running' && <span className="tabular">Analysing {job.done ?? 0} / {job.total || '…'}{job.llm ? ' with the local model' : ''}</span>}
        {job.state === 'done' && <span className="text-accent">Analysed — numbers are up to date</span>}
        {job.state === 'failed' && <span className="text-alert">{job.error}. Try rules only if the local model is not running.</span>}
      </td>
      <td className="text-right whitespace-nowrap">
        <button className="text-[13px] font-medium text-accent hover:text-accent-hover disabled:text-faint" disabled={job.state === 'running'} onClick={() => start(true)}>Analyse</button>
        <button className="ml-3 text-[13px] text-ink-3 hover:text-ink disabled:text-faint" disabled={job.state === 'running'} onClick={() => start(false)}>Rules only</button>
      </td>
    </tr>
  )
}

function AnalyseRuns({ runs }: { runs: RunSummary[] }) {
  return (
    <ChartCard title="Analyse finished runs" subtitle="Labels every collected answer. With the local model it can take several minutes per run on a CPU; rules only is quick but skips reasons and specs.">
      {runs.length ? (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[560px] text-[13px]">
            <thead><tr className="text-left text-xs text-ink-3"><th className="py-1 font-medium">Run</th><th className="font-medium">Month</th>
              <th className="font-medium">Collected</th><th className="font-medium">Status</th><th /></tr></thead>
            <tbody>{runs.map((r) => <AnalyseRow key={r.id} run={r} />)}</tbody>
          </table>
        </div>
      ) : <p className="text-[13px] text-muted">No finished runs yet.</p>}
    </ChartCard>
  )
}

export function RunSurvey() {
  const [refresh, setRefresh] = useState(0)
  const runs = useApi(() => getJSON<RunSummary[]>('/runs'), `runs-${refresh}`)
  const ais = useApi(() => getJSON<AITarget[]>('/settings/ai-targets'), 'ai-targets')
  const names = Object.fromEntries((ais.data ?? []).map((a) => [a.id, a.name]))
  const collecting = (runs.data ?? []).filter((r) => r.status === 'collecting')
  const [selected, setSelected] = useState<{ id: number; state: RunState | null } | null>(null)
  const current = selected ?? (collecting[0] ? { id: collecting[0].id, state: null } : null)

  return (
    <>
      <PageHeader title="Run survey" meta={collecting.length ? `${plural(collecting.length, 'run')} still collecting` : 'No run in progress'}
        actions={current && <button className={buttonClass.secondary} onClick={() => setSelected({ id: -1, state: null })}>New run</button>} />
      {collecting.length > 1 && (
        <div className="flex flex-wrap gap-2 text-[13px]">
          {collecting.map((r) => (
            <button key={r.id} className={r.id === current?.id ? buttonClass.primary : buttonClass.secondary}
              onClick={() => setSelected({ id: r.id, state: null })}>#{r.id} · {monthLabel(r.month)}</button>))}
        </div>
      )}
      {current && current.id > 0 ? (
        <ActiveRun key={current.id} runId={current.id} initial={current.state} names={names}
          onDone={() => { setSelected(null); setRefresh((n) => n + 1) }} />
      ) : (
        <NewRunForm onCreated={(st) => { setSelected({ id: st.run_id, state: st }); setRefresh((n) => n + 1) }} />
      )}
      <ImportFolder onImported={() => setRefresh((n) => n + 1)} />
      <AnalyseRuns runs={(runs.data ?? []).filter((r) => r.status !== 'collecting')} />
      <p className="text-xs text-muted">After analysing, the numbers appear on <Link className="text-accent" to="/">Overview</Link> and in <Link className="text-accent" to="/reports">Reports</Link>.</p>
    </>
  )
}
