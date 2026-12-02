import type { FilterState } from "../components/FilterBar"

export type Rate = { k: number; n: number; value: number | null; low: number | null; high: number | null }

export type Kpis = {
  n_collected: number
  mention_rate: Rate
  own_group_mention_rate: Rate
  first_place_rate: Rate
  average_score: number | null
  gpu_reading_rate: Rate
  mention_rate_when_gpu: Rate
  own_domain_citation_rate: Rate
  cited_not_named: number
  ai_overview_display_rate: Rate
  share_of_voice: { brand: string; answers: number; share: number }[]
}

export type KpisResponse = { n_rows: number; n_collected: number; kpis: Kpis }
export type BreakdownResponse = { by: string; breakdown: Record<string, Kpis> }
export type TopUrl = { url_canonical: string; domain: string; count: number }

function params(f: FilterState): string {
  const p = new URLSearchParams()
  if (f.month) p.append("months", f.month)
  if (f.ai) p.append("ai", f.ai)
  if (f.group) p.append("group", f.group)
  if (f.comparableOnly) p.set("comparable_only", "true")
  return p.toString()
}

export async function getJSON<T>(path: string, f?: FilterState): Promise<T> {
  const qs = f ? params(f) : ""
  const r = await fetch(`/api${path}${qs ? (path.includes("?") ? "&" : "?") + qs : ""}`)
  if (!r.ok) throw new Error(`${r.status} ${r.statusText} on ${path}`)
  return (await r.json()) as T
}

export const fetchKpis = (f: FilterState) => getJSON<KpisResponse>("/kpis", f)
export const fetchBreakdown = (by: string, f: FilterState) =>
  getJSON<BreakdownResponse>(`/kpis/breakdown?by=${by}`, f)
export const fetchTopUrls = (limit: number, f: FilterState) =>
  getJSON<TopUrl[]>(`/citations/top?limit=${limit}`, f)
