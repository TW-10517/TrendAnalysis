import { useState } from "react"
import { useSearchParams } from "react-router-dom"
import { Card, CardHeader } from "../components/cards/Card"

type BrandMention = {
  brand: string
  group: string
  rank: number | null
  recommended: boolean
  top_pick: boolean
  negative: boolean
  score: number
  products: string[]
}

type Citation = {
  position: number
  url: string
  site_name: string
  title: string
  placement: string
}

type Result = {
  ai_id: string
  ai_name?: string
  status: string
  status_reason: string
  text?: string
  model_name?: string
  web_search?: string
  citations?: Citation[]
  brands?: BrandMention[]
  interpretation?: string
  galleria_score?: number
  galleria_rank?: number | null
  own_group_score?: number
  sentiment?: string
  own_domain_cited?: boolean
}

type AskResponse = { question: string; results: Result[] }

const AIS = [
  { id: "A1", name: "ChatGPT" },
  { id: "A3", name: "Google AI Overview" },
  { id: "A3b", name: "Google AI Mode" },
  { id: "A4", name: "Perplexity" },
]

export function Ask() {
  const [params] = useSearchParams()
  const [question, setQuestion] = useState(params.get("q") ?? "ゲーミングPCのおすすめは?")
  const [selected, setSelected] = useState<string[]>(["A1"])
  const [loading, setLoading] = useState(false)
  const [results, setResults] = useState<Result[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [elapsed, setElapsed] = useState<number | null>(null)

  const toggle = (id: string) =>
    setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]))

  const run = async () => {
    if (!question.trim() || selected.length === 0 || loading) return
    setLoading(true)
    setError(null)
    setResults(null)
    const start = performance.now()
    try {
      const r = await fetch("/api/ask", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ question: question.trim(), ais: selected }),
      })
      if (!r.ok) {
        const text = await r.text()
        setError(`${r.status} ${r.statusText}: ${text.slice(0, 300)}`)
      } else {
        const data = (await r.json()) as AskResponse
        setResults(data.results)
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setElapsed((performance.now() - start) / 1000)
      setLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      <Card className="p-4">
        <div className="text-[13px] font-semibold text-[var(--color-ink)]">Ask the AIs now</div>
        <div className="mt-1 text-[12px] text-[var(--color-muted)]">
          Fires a Playwright browser against each selected AI's public page and runs brand /
          citation extraction on the answer. Not stored in the database. The project rule
          "never log in, never solve CAPTCHAs" still applies — if a site challenges, it
          comes back as <span className="font-mono">blocked_captcha</span>.
        </div>

        <label className="mt-4 block text-[12px] font-medium text-[var(--color-ink-2)]">
          Question (Japanese or English)
        </label>
        <textarea
          data-testid="ask-question"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          rows={3}
          className="mt-1 w-full rounded-md border border-[var(--color-line)] bg-[var(--color-surface)] px-3 py-2 text-[13px] text-[var(--color-ink)]"
        />

        <div className="mt-3 flex flex-wrap gap-3">
          {AIS.map((a) => (
            <label key={a.id} className="flex items-center gap-2 text-[12px] text-[var(--color-ink-3)]">
              <input
                type="checkbox"
                checked={selected.includes(a.id)}
                onChange={() => toggle(a.id)}
                data-testid={`ask-ai-${a.id}`}
              />
              {a.name}
            </label>
          ))}
        </div>

        <div className="mt-4 flex items-center gap-3">
          <button
            type="button"
            onClick={run}
            disabled={loading || selected.length === 0 || !question.trim()}
            data-testid="ask-check"
            className="rounded-md bg-[var(--color-accent)] px-4 py-1.5 text-[13px] font-medium text-white hover:bg-[var(--color-accent-hover)] disabled:cursor-not-allowed disabled:opacity-50"
          >
            {loading ? "Checking…" : "Check"}
          </button>
          {elapsed != null && !loading && (
            <span className="tabular text-[11px] text-[var(--color-faint)]">
              {elapsed.toFixed(1)}s
            </span>
          )}
        </div>
      </Card>

      {error && (
        <Card className="p-4" data-testid="ask-error">
          <div className="text-[13px] font-semibold text-[var(--color-alert)]">Request failed</div>
          <div className="mt-1 text-[12px] text-[var(--color-ink-3)]">{error}</div>
        </Card>
      )}

      {results?.map((r) => <ResultCard key={r.ai_id} r={r} />)}
    </div>
  )
}

function ResultCard({ r }: { r: Result }) {
  const ok = r.status === "ok"
  return (
    <Card data-testid={`ask-result-${r.ai_id}`}>
      <CardHeader
        title={`${r.ai_name ?? r.ai_id} — ${ok ? r.interpretation ?? "ok" : r.status}`}
        action={
          r.galleria_score != null ? (
            <span
              className="tabular rounded-full bg-[var(--color-accent-tint)] px-2 py-0.5 text-[11px] text-[var(--color-accent)]"
              title="GALLERIA score 0–3"
            >
              GALLERIA score {r.galleria_score}
              {r.galleria_rank ? ` · rank ${r.galleria_rank}` : ""}
            </span>
          ) : null
        }
      />
      <div className="space-y-3 p-4">
        {!ok && (
          <div className="rounded-md bg-[var(--color-warn-tint)] px-3 py-2 text-[12px] text-[var(--color-warn)]">
            {r.status_reason || r.status}
          </div>
        )}

        {r.text && (
          <div>
            <div className="text-[11px] font-semibold tracking-wider text-[var(--color-faint)]">
              ANSWER
            </div>
            <div className="mt-1 max-h-72 overflow-auto whitespace-pre-wrap rounded-md border border-[var(--color-line)] bg-[var(--color-page)] p-3 text-[12px] text-[var(--color-ink-2)]">
              {highlight(r.text, (r.brands ?? []).map((b) => b.brand))}
            </div>
          </div>
        )}

        {(r.brands?.length ?? 0) > 0 && (
          <div>
            <div className="text-[11px] font-semibold tracking-wider text-[var(--color-faint)]">
              BRANDS
            </div>
            <ul className="mt-1 flex flex-wrap gap-2">
              {r.brands!.map((b) => (
                <li
                  key={b.brand}
                  className="rounded-full border border-[var(--color-line)] bg-[var(--color-surface)] px-2.5 py-1 text-[11px] text-[var(--color-ink-2)]"
                  title={b.products.join(", ")}
                >
                  <span className="font-medium">{b.brand}</span>
                  {b.rank ? <span className="tabular ml-1 text-[var(--color-faint)]">#{b.rank}</span> : null}
                  {b.recommended && <span className="ml-1 text-[var(--color-accent)]">✓</span>}
                  {b.negative && <span className="ml-1 text-[var(--color-alert)]">✗</span>}
                </li>
              ))}
            </ul>
          </div>
        )}

        {(r.citations?.length ?? 0) > 0 && (
          <div>
            <div className="text-[11px] font-semibold tracking-wider text-[var(--color-faint)]">
              CITATIONS
            </div>
            <ol className="mt-1 space-y-1 text-[12px]">
              {r.citations!.slice(0, 20).map((c) => (
                <li key={`${c.position}-${c.url}`} className="flex gap-2">
                  <span className="tabular w-6 text-right text-[var(--color-faint)]">{c.position}</span>
                  <a
                    href={c.url}
                    target="_blank"
                    rel="noreferrer"
                    className="truncate text-[var(--color-accent)] hover:underline"
                  >
                    {c.url}
                  </a>
                </li>
              ))}
            </ol>
          </div>
        )}
      </div>
    </Card>
  )
}

/** Wrap known brand names with a <mark> span for quick visual scanning. */
function highlight(text: string, brands: string[]): React.ReactNode {
  if (brands.length === 0) return text
  const pattern = new RegExp(`(${brands.map(escapeRe).join("|")})`, "g")
  const parts = text.split(pattern)
  return parts.map((p, i) =>
    brands.includes(p) ? (
      <mark key={i} className="rounded bg-[var(--color-accent-tint)] px-0.5 text-[var(--color-accent)]">
        {p}
      </mark>
    ) : (
      <span key={i}>{p}</span>
    ),
  )
}

function escapeRe(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")
}
