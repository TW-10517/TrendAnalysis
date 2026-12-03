import { useEffect, useState } from "react"
import { Card, CardHeader } from "../components/cards/Card"
import { getJSON } from "../lib/api"
import { useFilters } from "../hooks/useFilters"

type ResponseRow = {
  id: number
  run_id: number
  ai_id: string
  question_id: string | null
  question_group: string | null
  question_text: string
  attempt: number
  status: string
  collector_mode: string
  collected_at: string | null
}

type BrandMention = {
  brand: string
  rank: number | null
  recommended: boolean
  score: number
  products: string[]
}

type Citation = {
  position: number
  url_canonical: string
  url_raw: string
  domain: string
  title: string
  placement: string
  citation_type: string
  special?: string
}

type Label = {
  interpretation: string
  galleria_score: number
  own_group_score: number
  galleria_rank: number | null
  own_domain_cited: boolean
  sentiment: string
  needs_review: boolean
}

type ResponseDetail = ResponseRow & {
  text: string
  citations: Citation[]
  label: Label | null
  brands: BrandMention[]
}

type ListResult = { total: number; limit: number; offset: number; items: ResponseRow[] }

const QUEUES = [
  { id: "all", label: "All" },
  { id: "not_shown", label: "Not shown" },
  { id: "needs_review", label: "Needs review" },
  { id: "blocked_captcha", label: "Blocked" },
] as const

export function Responses() {
  const filters = useFilters()
  const [queue, setQueue] = useState<(typeof QUEUES)[number]["id"]>("all")
  const [rows, setRows] = useState<ListResult | null>(null)
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let params = ""
    if (queue === "needs_review") params = "needs_review=true"
    else if (queue !== "all") params = `status=${queue}`
    setError(null)
    getJSON<ListResult>(`/responses${params ? `?${params}` : ""}`, filters)
      .then((r) => {
        setRows(r)
        if (r.items.length && (selectedId == null || !r.items.some((x) => x.id === selectedId))) {
          setSelectedId(r.items[0].id)
        }
        if (!r.items.length) setSelectedId(null)
      })
      .catch((e) => setError(String(e)))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [queue, filters.month, filters.ai, filters.group])

  return (
    <div className="space-y-4">
      <Card className="p-3">
        <div className="flex flex-wrap gap-2" data-testid="queue-tabs">
          {QUEUES.map((q) => (
            <button
              key={q.id}
              type="button"
              data-testid={`queue-${q.id}`}
              onClick={() => setQueue(q.id)}
              className={`rounded-md border px-3 py-1 text-[12px] ${
                queue === q.id
                  ? "border-[var(--color-accent)] bg-[var(--color-accent-tint)] text-[var(--color-accent)]"
                  : "border-[var(--color-line)] text-[var(--color-ink-3)] hover:bg-[var(--color-page)]"
              }`}
            >
              {q.label}
            </button>
          ))}
          <span className="tabular ml-auto text-[11px] text-[var(--color-faint)]">
            {rows ? `${rows.total} rows` : "…"}
          </span>
        </div>
      </Card>

      {error && <Card className="p-3 text-[12px] text-[var(--color-alert)]">{error}</Card>}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[1fr_minmax(0,1fr)]">
        <Card>
          <CardHeader title="Responses" />
          <table className="w-full text-[12px]" data-testid="responses-table">
            <thead>
              <tr className="text-left text-[var(--color-faint)]">
                <th className="px-3 py-1">AI</th>
                <th>Question</th>
                <th>Status</th>
                <th>Collected</th>
              </tr>
            </thead>
            <tbody>
              {(rows?.items ?? []).map((r) => (
                <tr
                  key={r.id}
                  data-testid={`response-row-${r.id}`}
                  onClick={() => setSelectedId(r.id)}
                  className={`cursor-pointer border-t border-[var(--color-line)] hover:bg-[var(--color-page)] ${
                    selectedId === r.id ? "bg-[var(--color-page)]" : ""
                  }`}
                >
                  <td className="px-3 py-1.5 font-medium text-[var(--color-ink)]">{r.ai_id}</td>
                  <td className="text-[var(--color-ink-2)]">
                    <span className="tabular text-[var(--color-faint)]">{r.question_id}</span>
                    <span className="ml-2">{r.question_text}</span>
                  </td>
                  <td>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[11px] ${
                        r.status === "ok"
                          ? "bg-[var(--color-accent-tint)] text-[var(--color-accent)]"
                          : "bg-[var(--color-warn-tint)] text-[var(--color-warn)]"
                      }`}
                    >
                      {r.status}
                    </span>
                  </td>
                  <td className="tabular text-[var(--color-faint)]">
                    {r.collected_at?.slice(0, 16).replace("T", " ") ?? ""}
                  </td>
                </tr>
              ))}
              {rows && rows.items.length === 0 && (
                <tr>
                  <td colSpan={4} className="px-3 py-6 text-center text-[var(--color-faint)]">
                    No responses match this queue.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </Card>

        {selectedId != null ? <DetailPanel id={selectedId} /> : (
          <Card className="p-6 text-center text-[12px] text-[var(--color-faint)]">
            Select a response to view its detail.
          </Card>
        )}
      </div>
    </div>
  )
}

function DetailPanel({ id }: { id: number }) {
  const [detail, setDetail] = useState<ResponseDetail | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [saved, setSaved] = useState<string | null>(null)

  const reload = () => {
    setError(null)
    getJSON<ResponseDetail>(`/responses/${id}`)
      .then(setDetail)
      .catch((e) => setError(String(e)))
  }
  useEffect(reload, [id])

  if (error) return <Card className="p-3 text-[12px] text-[var(--color-alert)]">{error}</Card>
  if (!detail) return <Card className="p-6 text-center text-[12px] text-[var(--color-faint)]">Loading…</Card>

  const saveOverride = async (field: string, value: unknown) => {
    setSaved(null)
    const r = await fetch("/api/overrides", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        target: "response_label",
        natural_key: `response:${id}`,
        field,
        value,
        author: "dashboard",
      }),
    })
    if (r.ok) { setSaved(field); reload() }
    else setError(`${r.status} ${(await r.text()).slice(0, 200)}`)
  }

  const brandNames = detail.brands.map((b) => b.brand)

  return (
    <Card data-testid="response-detail">
      <CardHeader
        title={`${detail.ai_id} · ${detail.question_id} · attempt ${detail.attempt}`}
        action={
          <span className="tabular rounded-full bg-[var(--color-accent-tint)] px-2 py-0.5 text-[11px] text-[var(--color-accent)]">
            {detail.status}
          </span>
        }
      />
      <div className="space-y-4 p-4 text-[12px]">
        <div>
          <div className="text-[11px] font-semibold tracking-wider text-[var(--color-faint)]">QUESTION</div>
          <div className="mt-1 text-[var(--color-ink-2)]">{detail.question_text}</div>
        </div>

        {detail.text && (
          <div>
            <div className="text-[11px] font-semibold tracking-wider text-[var(--color-faint)]">ANSWER (text only)</div>
            <div
              data-testid="detail-text"
              className="mt-1 max-h-64 overflow-auto whitespace-pre-wrap rounded-md border border-[var(--color-line)] bg-[var(--color-page)] p-3 text-[var(--color-ink-2)]"
            >
              {highlight(detail.text, brandNames)}
            </div>
          </div>
        )}

        {detail.brands.length > 0 && (
          <div>
            <div className="text-[11px] font-semibold tracking-wider text-[var(--color-faint)]">BRANDS</div>
            <ul className="mt-1 flex flex-wrap gap-1.5" data-testid="detail-brands">
              {detail.brands.map((b) => (
                <li
                  key={b.brand}
                  className="rounded-full border border-[var(--color-line)] bg-[var(--color-surface)] px-2 py-0.5 text-[11px] text-[var(--color-ink-2)]"
                >
                  {b.brand}
                  {b.rank && <span className="tabular ml-1 text-[var(--color-faint)]">#{b.rank}</span>}
                  {b.recommended && <span className="ml-1 text-[var(--color-accent)]">✓</span>}
                </li>
              ))}
            </ul>
          </div>
        )}

        {detail.citations.length > 0 && (
          <div>
            <div className="text-[11px] font-semibold tracking-wider text-[var(--color-faint)]">CITATIONS</div>
            <ol className="mt-1 space-y-1" data-testid="detail-citations">
              {detail.citations.map((c) => (
                <li key={`${c.position}-${c.url_canonical}`} className="flex gap-2">
                  <span className="tabular w-6 text-right text-[var(--color-faint)]">{c.position}</span>
                  <a
                    href={c.url_canonical || c.url_raw}
                    target="_blank"
                    rel="noreferrer"
                    className="truncate text-[var(--color-accent)] hover:underline"
                  >
                    {c.url_canonical || c.url_raw}
                  </a>
                  {c.citation_type && (
                    <span className="tabular rounded bg-[var(--color-page)] px-1.5 text-[10px] text-[var(--color-faint)]">
                      {c.citation_type}
                    </span>
                  )}
                </li>
              ))}
            </ol>
          </div>
        )}

        <div>
          <div className="text-[11px] font-semibold tracking-wider text-[var(--color-faint)]">SCREENSHOT</div>
          <img
            data-testid="detail-screenshot"
            src={`/api/responses/${id}/screenshot`}
            alt="rendered answer"
            className="mt-1 max-h-64 rounded-md border border-[var(--color-line)] bg-[var(--color-page)]"
            onError={(e) => { (e.currentTarget as HTMLImageElement).style.display = "none" }}
          />
        </div>

        {detail.label && <LabelEditor label={detail.label} onSave={saveOverride} savedField={saved} />}
      </div>
    </Card>
  )
}

function LabelEditor({ label, onSave, savedField }: {
  label: Label; onSave: (field: string, value: unknown) => void; savedField: string | null
}) {
  const [interp, setInterp] = useState(label.interpretation)
  const [gScore, setGScore] = useState(label.galleria_score)
  const [owner, setOwner] = useState(label.own_group_score)
  const [sent, setSent] = useState(label.sentiment)

  useEffect(() => {
    setInterp(label.interpretation); setGScore(label.galleria_score)
    setOwner(label.own_group_score); setSent(label.sentiment)
  }, [label])

  return (
    <div data-testid="label-editor" className="rounded-md border border-[var(--color-line)] bg-[var(--color-page)] p-3">
      <div className="mb-2 text-[11px] font-semibold tracking-wider text-[var(--color-faint)]">LABEL (corrections override the analyser)</div>
      <div className="grid grid-cols-2 gap-x-3 gap-y-2">
        <Field label="Interpretation" savedKey="interpretation" savedField={savedField}>
          <select
            data-testid="edit-interpretation"
            value={interp}
            onChange={(e) => setInterp(e.target.value)}
            className="w-full rounded-md border border-[var(--color-line)] bg-[var(--color-surface)] px-2 py-0.5 text-[12px]"
          >
            {["gpu", "npu", "both", "unclear"].map((x) => <option key={x} value={x}>{x}</option>)}
          </select>
          <SaveBtn onClick={() => onSave("interpretation", interp)} disabled={interp === label.interpretation}
            testid="save-interpretation" />
        </Field>
        <Field label="Sentiment" savedKey="sentiment" savedField={savedField}>
          <select
            data-testid="edit-sentiment"
            value={sent}
            onChange={(e) => setSent(e.target.value)}
            className="w-full rounded-md border border-[var(--color-line)] bg-[var(--color-surface)] px-2 py-0.5 text-[12px]"
          >
            {["positive", "neutral", "negative"].map((x) => <option key={x} value={x}>{x}</option>)}
          </select>
          <SaveBtn onClick={() => onSave("sentiment", sent)} disabled={sent === label.sentiment}
            testid="save-sentiment" />
        </Field>
        <Field label="GALLERIA score" savedKey="galleria_score" savedField={savedField}>
          <input
            data-testid="edit-galleria-score"
            type="number" min={0} max={3} value={gScore}
            onChange={(e) => setGScore(Number(e.target.value))}
            className="w-full rounded-md border border-[var(--color-line)] bg-[var(--color-surface)] px-2 py-0.5 text-[12px]"
          />
          <SaveBtn onClick={() => onSave("galleria_score", gScore)} disabled={gScore === label.galleria_score}
            testid="save-galleria-score" />
        </Field>
        <Field label="Own group score" savedKey="own_group_score" savedField={savedField}>
          <input
            data-testid="edit-own-group-score"
            type="number" min={0} max={3} value={owner}
            onChange={(e) => setOwner(Number(e.target.value))}
            className="w-full rounded-md border border-[var(--color-line)] bg-[var(--color-surface)] px-2 py-0.5 text-[12px]"
          />
          <SaveBtn onClick={() => onSave("own_group_score", owner)} disabled={owner === label.own_group_score}
            testid="save-own-group-score" />
        </Field>
      </div>
    </div>
  )
}

function Field({ label, savedKey, savedField, children }: {
  label: string; savedKey: string; savedField: string | null; children: React.ReactNode
}) {
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between">
        <label className="text-[11px] text-[var(--color-ink-3)]">{label}</label>
        {savedField === savedKey && (
          <span className="text-[10px] text-[var(--color-accent)]" data-testid={`saved-${savedKey}`}>saved ✓</span>
        )}
      </div>
      <div className="flex items-center gap-2">{children}</div>
    </div>
  )
}

function SaveBtn({ onClick, disabled, testid }: {
  onClick: () => void; disabled: boolean; testid: string
}) {
  return (
    <button
      type="button"
      data-testid={testid}
      disabled={disabled}
      onClick={onClick}
      className="rounded-md bg-[var(--color-accent)] px-2 py-0.5 text-[11px] font-medium text-white hover:bg-[var(--color-accent-hover)] disabled:cursor-not-allowed disabled:opacity-40"
    >
      Save
    </button>
  )
}

function highlight(text: string, brands: string[]): React.ReactNode {
  if (brands.length === 0) return text
  const pattern = new RegExp(`(${brands.map(escapeRe).join("|")})`, "g")
  return text.split(pattern).map((p, i) =>
    brands.includes(p) ? (
      <mark key={i} className="rounded bg-[var(--color-accent-tint)] px-0.5 text-[var(--color-accent)]">{p}</mark>
    ) : (
      <span key={i}>{p}</span>
    ),
  )
}

function escapeRe(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")
}
