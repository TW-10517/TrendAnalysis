// Thin client for the local API (127.0.0.1). All requests go through /api (Vite proxies it in dev).

export type Rate = { k: number; n: number; value: number | null; low?: number | null; high?: number | null }
export type RunSummary = {
  id: number; month: string; label: string; status: string
  collector_modes: Record<string, string> | null
  started_at: string | null; ended_at: string | null; responses: number; ok: number
}
export type AITarget = { id: string; name: string; kind: string; allowed_modes: string[]; display_order: number }
export type QuestionRow = { id: string; group: string; tags: string[]; active: boolean; text: string; version: number }

export type Filters = { months: string[]; compare_month: string | null; ai: string[]; group: string[]; question?: string[] }

/** Same parameter names as backend/api/filters.py; lists repeat the key (months=a&months=b). */
export function filtersToQuery(f: Filters): URLSearchParams {
  const q = new URLSearchParams()
  f.months.forEach((m) => q.append('months', m))
  if (f.compare_month) q.set('compare_month', f.compare_month)
  f.ai.forEach((a) => q.append('ai', a))
  f.group.forEach((g) => q.append('group', g))
  f.question?.forEach((x) => q.append('question', x))
  return q
}

export async function getJSON<T>(path: string, query?: URLSearchParams): Promise<T> {
  const qs = query && [...query.keys()].length ? `?${query}` : ''
  const res = await fetch(`/api${path}${qs}`, { headers: { Accept: 'application/json' } })
  if (!res.ok) throw new Error(`${path} returned ${res.status}`)
  return res.json() as Promise<T>
}

export function exportHref(table: 'responses' | 'citations' | 'sites', format: 'csv' | 'xlsx', f: Filters): string {
  const qs = filtersToQuery(f).toString()
  return `/api/export/${table}.${format}${qs ? `?${qs}` : ''}`
}

export function pct(r: Rate | null | undefined, digits = 0): string {
  return r && r.value != null ? `${(r.value * 100).toFixed(digits)}%` : '–'
}

export async function sendJSON<T>(method: 'POST' | 'PUT' | 'PATCH' | 'DELETE', path: string, body?: unknown): Promise<T> {
  const res = await fetch(`/api${path}`, {
    method, headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(typeof data?.detail === 'string' ? data.detail : `${path} returned ${res.status}`)
  return data as T
}
