import { useEffect, useState } from "react"
import { Card, CardHeader } from "../components/cards/Card"

type Run = { id: number; month: string; label: string; status: string }
type Bundle = {
  run_id: number
  month: string
  generated_at: string
  analyser: string
  summary: string
  items: {
    cover: { month: string; run_id: number; collector_modes: Record<string, string> }
    headline_kpis: {
      n: number
      galleria_mention_rate?: { k: number; n: number; value: number | null }
      galleria_first_place_rate?: { k: number; n: number; value: number | null }
      own_group_mention_rate?: { k: number; n: number; value: number | null }
      own_group_first_place_rate?: { k: number; n: number; value: number | null }
    }
    top_urls: { url_canonical: string; domain: string; count: number }[]
    citation_types: Record<string, number>
    brand_share: { brand: string; n: number; rate: number }[]
    risks: string[]
    methodology: { analyser: string; notes: string }
  }
}

type Published = {
  id: number
  run_id: number
  analysis_run_id: number
  compare_run_id: number | null
  published_at: string
  published_by: string
  payload: { month: string; n: number }
}

export function Reports() {
  const [runs, setRuns] = useState<Run[]>([])
  const [runId, setRunId] = useState<number | null>(null)
  const [bundle, setBundle] = useState<Bundle | null>(null)
  const [published, setPublished] = useState<Published[]>([])
  const [summary, setSummary] = useState("")
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)

  useEffect(() => {
    fetch("/api/runs").then((r) => r.json()).then((rs: Run[]) => {
      setRuns(rs)
      if (rs.length && runId == null) setRunId(rs[0].id)
    })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const load = (id: number) => {
    setError(null); setBundle(null)
    Promise.all([
      fetch(`/api/reports/${id}`).then((r) => r.ok ? r.json() : Promise.reject(new Error(String(r.status)))),
      fetch(`/api/runs/${id}/published`).then((r) => r.json()),
    ])
      .then(([b, pub]: [Bundle, Published[]]) => {
        setBundle(b); setSummary(b.summary); setPublished(pub)
      })
      .catch((e) => setError(String(e)))
  }
  useEffect(() => { if (runId != null) load(runId) }, [runId])

  const draft = async () => {
    if (runId == null) return
    setBusy("draft")
    const r = await fetch(`/api/reports/${runId}/summary/draft`, { method: "POST" })
    setBusy(null)
    if (r.ok) setSummary((await r.json()).text)
    else setError(`draft failed: ${r.status}`)
  }

  const saveSummary = async () => {
    if (runId == null) return
    setBusy("save"); setMsg(null)
    const r = await fetch(`/api/reports/${runId}/summary`, {
      method: "PUT", headers: { "content-type": "application/json" },
      body: JSON.stringify({ text: summary }),
    })
    setBusy(null)
    if (r.ok) { setMsg("summary saved"); load(runId) }
    else setError(`save failed: ${r.status}`)
  }

  const publish = async () => {
    if (runId == null) return
    setBusy("publish"); setMsg(null)
    const r = await fetch(`/api/runs/${runId}/publish`, {
      method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ published_by: "dashboard" }),
    })
    setBusy(null)
    if (r.ok) { setMsg("published ✓"); load(runId) }
    else setError(`publish failed: ${r.status} ${(await r.text()).slice(0, 200)}`)
  }

  return (
    <div className="space-y-4">
      <Card className="p-3">
        <div className="flex flex-wrap items-center gap-3 text-[12px]">
          <label className="flex items-center gap-2 text-[var(--color-ink-3)]">
            Run
            <select
              data-testid="run-select"
              value={runId ?? ""}
              onChange={(e) => setRunId(Number(e.target.value))}
              className="rounded-md border border-[var(--color-line)] px-2 py-1 text-[12px]"
            >
              {runs.map((r) => (
                <option key={r.id} value={r.id}>{r.month} · {r.label || `Run ${r.id}`}</option>
              ))}
            </select>
          </label>
          <div className="ml-auto flex gap-2">
            <a data-testid="dl-pdf" href={runId != null ? `/api/reports/${runId}/pdf` : "#"}
              className="rounded-md border border-[var(--color-line)] px-3 py-1 text-[12px] hover:bg-[var(--color-page)]">
              PDF
            </a>
            <a data-testid="dl-pptx" href={runId != null ? `/api/reports/${runId}/pptx` : "#"}
              className="rounded-md border border-[var(--color-line)] px-3 py-1 text-[12px] hover:bg-[var(--color-page)]">
              PPTX
            </a>
            <button type="button" data-testid="publish" onClick={publish} disabled={busy != null || !bundle}
              className="rounded-md bg-[var(--color-accent)] px-3 py-1 text-[12px] font-medium text-white hover:bg-[var(--color-accent-hover)] disabled:opacity-50">
              Publish snapshot
            </button>
          </div>
        </div>
        {msg && <div className="mt-2 text-[11px] text-[var(--color-faint)]">{msg}</div>}
      </Card>

      {error && <Card className="p-3 text-[12px] text-[var(--color-alert)]">{error}</Card>}

      {bundle && (
        <>
          <Card data-testid="summary">
            <CardHeader title="Executive summary" action={
              <div className="flex gap-2">
                <button type="button" data-testid="draft" onClick={draft} disabled={busy != null}
                  className="rounded-md border border-[var(--color-line)] px-2 py-0.5 text-[11px] hover:bg-[var(--color-page)]">
                  Draft from numbers
                </button>
                <button type="button" data-testid="save-summary" onClick={saveSummary}
                  disabled={busy != null || summary === bundle.summary}
                  className="rounded-md bg-[var(--color-accent)] px-2 py-0.5 text-[11px] font-medium text-white disabled:opacity-50">
                  Save
                </button>
              </div>
            } />
            <div className="p-4">
              <textarea data-testid="summary-text" rows={6} value={summary}
                onChange={(e) => setSummary(e.target.value)}
                className="w-full rounded-md border border-[var(--color-line)] bg-[var(--color-surface)] px-3 py-2 text-[12px] text-[var(--color-ink)]" />
            </div>
          </Card>

          <Card data-testid="headline">
            <CardHeader title={`Headline KPIs — ${bundle.month}`} />
            <div className="grid grid-cols-2 gap-3 p-4 text-[12px] md:grid-cols-4">
              <Kpi label="GALLERIA mention"
                value={bundle.items.headline_kpis.galleria_mention_rate?.value}
                n={bundle.items.headline_kpis.galleria_mention_rate?.n ?? bundle.items.headline_kpis.n} />
              <Kpi label="GALLERIA 1st place"
                value={bundle.items.headline_kpis.galleria_first_place_rate?.value}
                n={bundle.items.headline_kpis.galleria_first_place_rate?.n ?? bundle.items.headline_kpis.n} />
              <Kpi label="Own-group mention"
                value={bundle.items.headline_kpis.own_group_mention_rate?.value}
                n={bundle.items.headline_kpis.own_group_mention_rate?.n ?? bundle.items.headline_kpis.n} />
              <Kpi label="Own-group 1st place"
                value={bundle.items.headline_kpis.own_group_first_place_rate?.value}
                n={bundle.items.headline_kpis.own_group_first_place_rate?.n ?? bundle.items.headline_kpis.n} />
            </div>
          </Card>

          <Card data-testid="brand-share">
            <CardHeader title="Brand share-of-voice" />
            <div className="space-y-1.5 p-4 text-[12px]">
              {bundle.items.brand_share.slice(0, 10).map((b) => (
                <div key={b.brand} className="flex items-center gap-3">
                  <div className="w-24 text-[var(--color-ink-3)]">{b.brand}</div>
                  <div className="h-2 flex-1 rounded bg-[var(--color-line)]">
                    <div className="h-2 rounded bg-[var(--color-accent)]" style={{ width: `${Math.round(b.rate * 100)}%` }} />
                  </div>
                  <div className="tabular w-20 text-right text-[var(--color-faint)]">
                    {(b.rate * 100).toFixed(0)}% · {b.n}
                  </div>
                </div>
              ))}
              {bundle.items.brand_share.length === 0 && (
                <div className="text-[var(--color-faint)]">No brand mentions in this run.</div>
              )}
            </div>
          </Card>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <Card data-testid="top-urls">
              <CardHeader title="Top cited URLs" />
              <ul className="divide-y divide-[var(--color-line)] text-[12px]">
                {bundle.items.top_urls.slice(0, 10).map((u) => (
                  <li key={u.url_canonical} className="flex items-center justify-between gap-3 px-3 py-1">
                    <a href={u.url_canonical} target="_blank" rel="noreferrer"
                      className="truncate text-[var(--color-accent)] hover:underline">{u.url_canonical}</a>
                    <span className="tabular text-[var(--color-faint)]">{u.count}</span>
                  </li>
                ))}
                {bundle.items.top_urls.length === 0 && <li className="px-3 py-3 text-[var(--color-faint)]">No citations.</li>}
              </ul>
            </Card>

            <Card data-testid="risks">
              <CardHeader title="Risks" />
              <ul className="space-y-1 p-4 text-[12px] text-[var(--color-ink-2)]">
                {bundle.items.risks.length === 0
                  ? <li className="text-[var(--color-faint)]">No risks flagged.</li>
                  : bundle.items.risks.map((r, i) => (
                      <li key={i} className="flex gap-2">
                        <span className="text-[var(--color-warn)]">⚠</span>
                        <span>{r}</span>
                      </li>
                    ))}
              </ul>
            </Card>
          </div>

          <Card data-testid="methodology">
            <CardHeader title="Methodology" />
            <div className="p-4 text-[11px] text-[var(--color-ink-3)]">
              <div>{bundle.items.methodology.analyser}</div>
              <div className="mt-1 text-[var(--color-faint)]">{bundle.items.methodology.notes}</div>
            </div>
          </Card>

          <Card data-testid="published-history">
            <CardHeader title="Published snapshots" />
            <ul className="divide-y divide-[var(--color-line)] text-[12px]">
              {published.length === 0 && <li className="px-3 py-3 text-[var(--color-faint)]">None yet for this run.</li>}
              {published.map((p) => (
                <li key={p.id} className="flex items-center justify-between gap-3 px-3 py-1.5">
                  <span>
                    <span className="tabular font-medium">#{p.id}</span>
                    <span className="ml-2 text-[var(--color-faint)]">{p.published_at.replace("T", " ").slice(0, 19)}</span>
                    {p.published_by && <span className="ml-2 text-[var(--color-ink-3)]">· {p.published_by}</span>}
                  </span>
                  <a href={`/api/published/${p.id}`} target="_blank" rel="noreferrer"
                    className="text-[11px] text-[var(--color-accent)] hover:underline">payload</a>
                </li>
              ))}
            </ul>
          </Card>
        </>
      )}
    </div>
  )
}

function Kpi({ label, value, n }: { label: string; value: number | null | undefined; n: number }) {
  return (
    <div>
      <div className="text-[11px] tracking-wider text-[var(--color-faint)]">{label.toUpperCase()}</div>
      <div className="tabular text-[20px] font-semibold text-[var(--color-ink)]">
        {value == null ? "—" : `${(value * 100).toFixed(1)}%`}
      </div>
      <div className="tabular text-[11px] text-[var(--color-faint)]">n = {n}</div>
    </div>
  )
}
