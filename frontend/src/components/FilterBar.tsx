import { useEffect, useRef, type ReactNode } from 'react'
import { getJSON, type AITarget, type RunSummary } from '../lib/api'
import { useFilters } from '../lib/filters'
import { monthLabel } from '../lib/ui'
import { useApi } from '../lib/useApi'

const control = 'h-8 rounded-md border border-[#D0D5DD] bg-surface px-3 text-[13px] font-medium text-ink outline-none focus-visible:ring-2 focus-visible:ring-accent'
const GROUPS = [
  { id: 'A', label: 'A · big words' }, { id: 'B', label: 'B · use cases' },
  { id: 'C', label: 'C · brand' }, { id: 'D', label: 'D · Dospara' },
]

function Field({ label, children }: { label: string; children: ReactNode }) {
  return <label className="flex items-center gap-2 text-xs text-muted">{label}{children}</label>
}

/** Multi-select as a disclosure with checkboxes: keyboard-accessible without a component library. */
function MultiPick({ label, all, value, onChange }: {
  label: string; all: { id: string; label: string }[]; value: string[]; onChange: (v: string[]) => void
}) {
  const summary = value.length === 0 || value.length === all.length ? 'All'
    : all.filter((o) => value.includes(o.id)).map((o) => o.label.split(' · ')[0]).join(', ')
  const ref = useRef<HTMLDetailsElement>(null)
  useEffect(() => {  // close on a click elsewhere or Esc, like a native menu
    const close = (e: Event) => {
      const el = ref.current
      if (el?.open && (e instanceof KeyboardEvent ? e.key === 'Escape' : !el.contains(e.target as Node))) el.open = false
    }
    document.addEventListener('mousedown', close)
    document.addEventListener('keydown', close)
    return () => { document.removeEventListener('mousedown', close); document.removeEventListener('keydown', close) }
  }, [])
  return (
    <div className="flex items-center gap-2 text-xs text-muted">
      {label}
      <details ref={ref} className="relative">
        <summary className={`${control} flex cursor-pointer list-none items-center`}>{summary} ▾</summary>
        <div className="absolute z-10 mt-1 min-w-48 rounded-card border border-line bg-surface p-2 shadow-sm">
          {all.map((o) => (
            <label key={o.id} className="flex items-center gap-2 rounded px-2 py-1.5 text-[13px] text-ink hover:bg-line-soft">
              <input type="checkbox" className="accent-accent" checked={value.includes(o.id)}
                onChange={(e) => onChange(e.target.checked ? [...value, o.id] : value.filter((x) => x !== o.id))} />
              {o.label}
            </label>
          ))}
        </div>
      </details>
    </div>
  )
}

/** Month, compare month, AI and question-group filters; `count` shows the n of the current view. */
export function FilterBar({ count, compare = true }: { count?: ReactNode; compare?: boolean }) {
  const [f, update] = useFilters()
  const runs = useApi(() => getJSON<RunSummary[]>('/runs'), 'runs')
  const ais = useApi(() => getJSON<AITarget[]>('/settings/ai-targets'), 'ai-targets')
  const months = [...new Set((runs.data ?? []).map((r) => r.month))]
  const month = f.months[0] ?? months[0] ?? ''

  return (
    <div role="search" aria-label="Filters" className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-card border border-line bg-surface px-3 py-2.5">
      <Field label="Month">
        <select className={control} value={month} onChange={(e) => update({ months: [e.target.value] })} disabled={!months.length}>
          {months.length ? months.map((m) => <option key={m} value={m}>{monthLabel(m)}</option>) : <option>No runs yet</option>}
        </select>
      </Field>
      {compare && (
        <Field label="Compare to">
          <select className={control} value={f.compare_month ?? ''} onChange={(e) => update({ compare_month: e.target.value || null })}>
            <option value="">None (baseline)</option>
            {months.filter((m) => m !== month).map((m) => <option key={m} value={m}>{monthLabel(m)}</option>)}
          </select>
        </Field>
      )}
      <MultiPick label="AI" value={f.ai} onChange={(ai) => update({ ai })}
        all={(ais.data ?? []).map((a) => ({ id: a.id, label: a.name }))} />
      <MultiPick label="Questions" value={f.group} onChange={(group) => update({ group })} all={GROUPS} />
      {count != null && <span className="ml-auto text-xs text-muted tabular">{count}</span>}
    </div>
  )
}
