import { useEffect, useMemo, useRef, useState } from "react"
import { Card, CardHeader } from "../components/cards/Card"

type Run = {
  id: number
  month: string
  label: string
  status: string
  collector_modes: Record<string, string>
  started_at: string | null
  ended_at: string | null
  responses: number
  ok: number
}

type AiTarget = { id: string; name: string; allowed_modes: string[] }
type Question = { id: string; group: "A" | "B" | "C"; text: string; active: boolean }

type Progress = {
  run_id: number
  status: string
  responses_by_ai: Record<string, number>
  ok_by_ai: Record<string, number>
  per_ai: Record<string, { total: number; done: number; failed: number }>
  running: boolean
  current: { ai_id: string; key: string; mode: string } | null
}

const MODES = ["assisted", "agent", "automatic"] as const

export function RunSurvey() {
  const [runs, setRuns] = useState<Run[] | null>(null)
  const [ais, setAis] = useState<AiTarget[]>([])
  const [questions, setQuestions] = useState<Question[]>([])
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [progress, setProgress] = useState<Progress | null>(null)
  const [creating, setCreating] = useState(false)
  const [importing, setImporting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const loadRuns = () =>
    fetch("/api/runs")
      .then((r) => r.json())
      .then((rs: Run[]) => {
        setRuns(rs)
        if (selectedId == null && rs.length) setSelectedId(rs[0].id)
      })
      .catch((e) => setError(String(e)))

  useEffect(() => {
    loadRuns()
    fetch("/api/settings/ai-targets").then((r) => r.json()).then(setAis).catch(() => {})
    fetch("/api/questions").then((r) => r.json()).then(setQuestions).catch(() => {})
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    if (selectedId == null) return
    let cancelled = false
    const tick = () =>
      fetch(`/api/runs/${selectedId}/progress`)
        .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
        .then((p) => { if (!cancelled) setProgress(p) })
        .catch(() => {})
    tick()
    const id = setInterval(tick, 3000)
    return () => { cancelled = true; clearInterval(id) }
  }, [selectedId])

  const selected = runs?.find((r) => r.id === selectedId) ?? null

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-[14px] font-semibold text-[var(--color-ink)]">Run survey (T-020)</h2>
        <div className="flex gap-2">
          <button
            type="button"
            data-testid="run-new"
            onClick={() => setCreating(true)}
            className="rounded-md bg-[var(--color-accent)] px-3 py-1 text-[12px] font-medium text-white hover:bg-[var(--color-accent-hover)]"
          >
            New run
          </button>
        </div>
      </div>

      {error && <Card className="p-3 text-[12px] text-[var(--color-alert)]">{error}</Card>}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[320px_1fr]">
        <Card>
          <CardHeader title="Runs" />
          <ul data-testid="runs-list" className="divide-y divide-[var(--color-line)]">
            {(runs ?? []).map((r) => (
              <li key={r.id}>
                <button
                  type="button"
                  data-testid={`run-row-${r.id}`}
                  onClick={() => setSelectedId(r.id)}
                  className={`flex w-full flex-col items-start gap-0.5 px-3 py-2 text-left text-[12px] hover:bg-[var(--color-page)] ${selectedId === r.id ? "bg-[var(--color-page)]" : ""}`}
                >
                  <span className="tabular font-medium text-[var(--color-ink)]">
                    {r.month} · {r.label || `Run ${r.id}`}
                  </span>
                  <span className="text-[var(--color-faint)]">
                    {r.status} · {r.ok}/{r.responses} ok
                  </span>
                </button>
              </li>
            ))}
            {runs?.length === 0 && (
              <li className="px-3 py-4 text-[12px] text-[var(--color-faint)]">No runs yet.</li>
            )}
          </ul>
        </Card>

        <div className="space-y-4">
          {selected ? (
            <RunDetail
              run={selected}
              progress={progress}
              onChanged={loadRuns}
              onImport={() => setImporting(true)}
            />
          ) : (
            <Card className="p-6 text-center text-[12px] text-[var(--color-faint)]">
              Select a run on the left, or create a new one.
            </Card>
          )}
        </div>
      </div>

      {creating && (
        <CreateRunDialog
          ais={ais}
          questions={questions}
          onClose={() => setCreating(false)}
          onCreated={() => { setCreating(false); loadRuns() }}
        />
      )}
      {importing && selected && (
        <AgentImportDialog
          runId={selected.id}
          onClose={() => setImporting(false)}
          onDone={() => { setImporting(false); loadRuns() }}
        />
      )}
    </div>
  )
}

function RunDetail({ run, progress, onChanged, onImport }: {
  run: Run; progress: Progress | null; onChanged: () => void; onImport: () => void
}) {
  const [busy, setBusy] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const [assistedAi, setAssistedAi] = useState<string>(Object.keys(run.collector_modes)[0] ?? "")

  const post = async (url: string, body?: unknown) => {
    setBusy(url); setMsg(null)
    try {
      const r = await fetch(url, body === undefined ? { method: "POST" } : {
        method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
      })
      if (!r.ok) setMsg(`${r.status} ${(await r.text()).slice(0, 200)}`)
      else { setMsg("ok"); onChanged() }
    } finally { setBusy(null) }
  }

  const assistedAis = Object.entries(run.collector_modes).filter(([, m]) => m === "assisted").map(([a]) => a)

  return (
    <>
      <Card data-testid="run-detail">
        <CardHeader
          title={`${run.month} · ${run.label || `Run ${run.id}`}`}
          action={
            <span className="tabular rounded-full bg-[var(--color-accent-tint)] px-2 py-0.5 text-[11px] text-[var(--color-accent)]">
              {run.status}
            </span>
          }
        />
        <div className="space-y-4 p-4">
          <div className="flex flex-wrap gap-2">
            <button type="button" data-testid="run-start" disabled={busy != null}
              onClick={() => post(`/api/runs/${run.id}/start`)}
              className="rounded-md border border-[var(--color-line)] px-3 py-1 text-[12px] hover:bg-[var(--color-page)]">
              Start automatic
            </button>
            <button type="button" data-testid="run-stop" disabled={busy != null}
              onClick={() => post(`/api/runs/${run.id}/stop`)}
              className="rounded-md border border-[var(--color-line)] px-3 py-1 text-[12px] hover:bg-[var(--color-page)]">
              Stop
            </button>
            <button type="button" data-testid="run-finish" disabled={busy != null}
              onClick={() => post(`/api/runs/${run.id}/finish`)}
              className="rounded-md border border-[var(--color-line)] px-3 py-1 text-[12px] hover:bg-[var(--color-page)]">
              Finish & import
            </button>
            <button type="button" data-testid="run-import-agent" onClick={onImport}
              className="rounded-md border border-[var(--color-line)] px-3 py-1 text-[12px] hover:bg-[var(--color-page)]">
              Import agent run
            </button>
          </div>
          {msg && <div className="text-[11px] text-[var(--color-faint)]">{msg}</div>}

          <div>
            <div className="text-[11px] font-semibold tracking-wider text-[var(--color-faint)]">PER-AI PROGRESS</div>
            <table data-testid="progress-table" className="mt-2 w-full text-[12px]">
              <thead>
                <tr className="text-left text-[var(--color-faint)]">
                  <th className="py-1">AI</th><th>Mode</th><th>Done</th><th>Failed</th><th className="w-[40%]">Progress</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(run.collector_modes).map(([ai, mode]) => {
                  const p = progress?.per_ai?.[ai] ?? { total: 0, done: 0, failed: 0 }
                  const pct = p.total > 0 ? Math.round((p.done / p.total) * 100) : 0
                  return (
                    <tr key={ai} data-testid={`progress-${ai}`} className="border-t border-[var(--color-line)]">
                      <td className="py-1.5 font-medium text-[var(--color-ink)]">{ai}</td>
                      <td>{mode}</td>
                      <td className="tabular">{p.done}/{p.total}</td>
                      <td className="tabular">{p.failed}</td>
                      <td>
                        <div className="h-2 w-full rounded bg-[var(--color-line)]">
                          <div className="h-2 rounded bg-[var(--color-accent)]" style={{ width: `${pct}%` }} />
                        </div>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>

          {progress?.current && (
            <div data-testid="current-item" className="rounded-md bg-[var(--color-warn-tint)] px-3 py-2 text-[12px] text-[var(--color-warn)]">
              In progress: {progress.current.ai_id} · {progress.current.key} · {progress.current.mode}
            </div>
          )}
        </div>
      </Card>

      {assistedAis.length > 0 && (
        <Card data-testid="assisted-panel">
          <CardHeader title="Assisted capture" />
          <div className="space-y-3 p-4 text-[12px] text-[var(--color-ink-2)]">
            <p className="text-[var(--color-faint)]">
              For AIs in <b>assisted</b> mode: Open opens the AI's home page in the tool's browser.
              Paste the next question there, then click Capture to save the visible answer.
            </p>
            <div className="flex flex-wrap items-center gap-2">
              <select
                data-testid="assisted-ai"
                value={assistedAi}
                onChange={(e) => setAssistedAi(e.target.value)}
                className="rounded-md border border-[var(--color-line)] px-2 py-1 text-[12px]"
              >
                {assistedAis.map((a) => <option key={a} value={a}>{a}</option>)}
              </select>
              <button type="button" data-testid="assisted-open" disabled={busy != null || !assistedAi}
                onClick={() => post(`/api/runs/${run.id}/assisted/open?ai_id=${encodeURIComponent(assistedAi)}`)}
                className="rounded-md border border-[var(--color-line)] px-3 py-1 text-[12px] hover:bg-[var(--color-page)]">
                Open
              </button>
              <button type="button" data-testid="assisted-capture" disabled={busy != null || !assistedAi}
                onClick={() => post(`/api/runs/${run.id}/assisted/capture`, { ai_id: assistedAi })}
                className="rounded-md bg-[var(--color-accent)] px-3 py-1 text-[12px] font-medium text-white hover:bg-[var(--color-accent-hover)]">
                Capture now
              </button>
            </div>
          </div>
        </Card>
      )}
    </>
  )
}

function CreateRunDialog({ ais, questions, onClose, onCreated }: {
  ais: AiTarget[]; questions: Question[]; onClose: () => void; onCreated: () => void
}) {
  const now = new Date()
  const defaultMonth = `${now.getUTCFullYear()}-${String(now.getUTCMonth() + 1).padStart(2, "0")}`
  const [month, setMonth] = useState(defaultMonth)
  const [label, setLabel] = useState("")
  const [modes, setModes] = useState<Record<string, string>>(() => {
    const m: Record<string, string> = {}
    for (const a of ais) m[a.id] = a.allowed_modes[0] ?? "assisted"
    return m
  })
  const [pickedQs, setPickedQs] = useState<Set<string>>(
    () => new Set(questions.filter((q) => q.active).map((q) => q.id)),
  )
  const [err, setErr] = useState<string | null>(null)
  const firstRun = useRef(true)
  useEffect(() => {
    if (firstRun.current && ais.length && Object.keys(modes).length === 0) {
      const m: Record<string, string> = {}
      for (const a of ais) m[a.id] = a.allowed_modes[0] ?? "assisted"
      setModes(m)
      firstRun.current = false
    }
  }, [ais, modes])
  useEffect(() => {
    if (pickedQs.size === 0 && questions.length) {
      setPickedQs(new Set(questions.filter((q) => q.active).map((q) => q.id)))
    }
  }, [questions, pickedQs.size])

  const chosenAis = useMemo(() => Object.keys(modes).filter((a) => modes[a]), [modes])
  const submit = async () => {
    setErr(null)
    const body = {
      month, label,
      question_ids: Array.from(pickedQs),
      modes: Object.fromEntries(chosenAis.map((a) => [a, modes[a]])),
    }
    const r = await fetch("/api/runs", {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    })
    if (!r.ok) setErr(`${r.status} ${(await r.text()).slice(0, 200)}`)
    else onCreated()
  }

  return (
    <Dialog onClose={onClose} title="New run" testid="create-run">
      <label className="block text-[12px]">Month
        <input data-testid="new-month" value={month} onChange={(e) => setMonth(e.target.value)}
          className="mt-1 w-full rounded-md border border-[var(--color-line)] px-2 py-1 text-[12px]" />
      </label>
      <label className="block text-[12px]">Label
        <input data-testid="new-label" value={label} onChange={(e) => setLabel(e.target.value)}
          className="mt-1 w-full rounded-md border border-[var(--color-line)] px-2 py-1 text-[12px]" />
      </label>
      <div className="text-[12px]">
        <div className="mb-1 font-medium">Collector mode per AI</div>
        {ais.map((a) => (
          <div key={a.id} className="flex items-center gap-2 py-0.5">
            <span className="w-32">{a.name} ({a.id})</span>
            <select data-testid={`new-mode-${a.id}`} value={modes[a.id] ?? ""}
              onChange={(e) => setModes({ ...modes, [a.id]: e.target.value })}
              className="rounded-md border border-[var(--color-line)] px-2 py-0.5 text-[12px]">
              <option value="">— skip —</option>
              {MODES.filter((m) => a.allowed_modes.includes(m)).map((m) => (
                <option key={m} value={m}>{m}</option>
              ))}
            </select>
          </div>
        ))}
      </div>
      <div className="text-[12px]">
        <div className="mb-1 font-medium">Questions ({pickedQs.size}/{questions.length})</div>
        <div className="max-h-40 overflow-auto rounded-md border border-[var(--color-line)] p-2">
          {questions.map((q) => (
            <label key={q.id} className="flex items-start gap-2 py-0.5 text-[11px]">
              <input type="checkbox" checked={pickedQs.has(q.id)}
                onChange={(e) => {
                  const next = new Set(pickedQs)
                  if (e.target.checked) next.add(q.id); else next.delete(q.id)
                  setPickedQs(next)
                }} />
              <span className="tabular text-[var(--color-faint)]">{q.id}</span>
              <span className="text-[var(--color-ink-2)]">{q.text}</span>
            </label>
          ))}
        </div>
      </div>
      {err && <div className="text-[12px] text-[var(--color-alert)]" data-testid="create-err">{err}</div>}
      <div className="flex justify-end gap-2">
        <button type="button" onClick={onClose} className="rounded-md border border-[var(--color-line)] px-3 py-1 text-[12px]">Cancel</button>
        <button type="button" data-testid="create-submit"
          disabled={!month || pickedQs.size === 0 || chosenAis.length === 0}
          onClick={submit}
          className="rounded-md bg-[var(--color-accent)] px-3 py-1 text-[12px] font-medium text-white disabled:opacity-50">
          Create
        </button>
      </div>
    </Dialog>
  )
}

function AgentImportDialog({ runId, onClose, onDone }: {
  runId: number; onClose: () => void; onDone: () => void
}) {
  const [folder, setFolder] = useState("")
  const [err, setErr] = useState<string | null>(null)
  const submit = async () => {
    setErr(null)
    const r = await fetch(`/api/runs/${runId}/import-agent`, {
      method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ folder }),
    })
    if (!r.ok) setErr(`${r.status} ${(await r.text()).slice(0, 200)}`)
    else onDone()
  }
  return (
    <Dialog onClose={onClose} title="Import agent-run folder" testid="import-agent">
      <div className="text-[11px] text-[var(--color-faint)]">
        Absolute path to a folder prepared per collector/agent/AGENT_PROMPT.md
        (manifest.json + responses.jsonl + optional citations/screenshots).
      </div>
      <input data-testid="import-folder" value={folder} onChange={(e) => setFolder(e.target.value)}
        placeholder="C:\path\to\agent-run"
        className="w-full rounded-md border border-[var(--color-line)] px-2 py-1 text-[12px]" />
      {err && <div className="text-[12px] text-[var(--color-alert)]" data-testid="import-err">{err}</div>}
      <div className="flex justify-end gap-2">
        <button type="button" onClick={onClose} className="rounded-md border border-[var(--color-line)] px-3 py-1 text-[12px]">Cancel</button>
        <button type="button" data-testid="import-submit" disabled={!folder} onClick={submit}
          className="rounded-md bg-[var(--color-accent)] px-3 py-1 text-[12px] font-medium text-white disabled:opacity-50">
          Import
        </button>
      </div>
    </Dialog>
  )
}

function Dialog({ title, testid, children, onClose }: {
  title: string; testid?: string; children: React.ReactNode; onClose: () => void
}) {
  return (
    <div className="fixed inset-0 z-40 flex items-center justify-center bg-black/30 p-4" data-testid={testid}>
      <div className="w-[560px] max-w-full space-y-3 rounded-lg bg-[var(--color-surface)] p-4 shadow-xl">
        <div className="flex items-center justify-between">
          <div className="text-[13px] font-semibold text-[var(--color-ink)]">{title}</div>
          <button type="button" onClick={onClose} className="text-[14px] text-[var(--color-faint)]">×</button>
        </div>
        {children}
      </div>
    </div>
  )
}
