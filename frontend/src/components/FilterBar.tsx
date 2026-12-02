import { useState } from "react"

export type FilterState = {
  month: string
  ai: string
  group: string
  comparableOnly: boolean
}

const AI_OPTIONS = [
  { value: "", label: "All AIs" },
  { value: "A1", label: "ChatGPT" },
  { value: "A3", label: "AI Overview" },
  { value: "A3b", label: "AI Mode" },
  { value: "A4", label: "Perplexity" },
]

const GROUP_OPTIONS = [
  { value: "", label: "All groups" },
  { value: "A", label: "A: product" },
  { value: "B", label: "B: use-case" },
  { value: "C", label: "C: comparison" },
]

export function FilterBar({
  value,
  onChange,
}: {
  value: FilterState
  onChange: (next: FilterState) => void
}) {
  const [local, setLocal] = useState(value)
  const set = <K extends keyof FilterState>(k: K, v: FilterState[K]) => {
    const next = { ...local, [k]: v }
    setLocal(next)
    onChange(next)
  }
  return (
    <div
      data-testid="filter-bar"
      className="flex flex-wrap gap-3 border-b border-[var(--color-line)] bg-[var(--color-surface)] px-6 py-3"
    >
      <Select label="Month" value={local.month} onChange={(v) => set("month", v)}>
        <option value="2026-11">2026-11</option>
        <option value="2026-10">2026-10</option>
        <option value="2026-09">2026-09</option>
      </Select>
      <Select label="AI" value={local.ai} onChange={(v) => set("ai", v)}>
        {AI_OPTIONS.map((o) => (
          <option key={o.value} value={o.value}>{o.label}</option>
        ))}
      </Select>
      <Select label="Group" value={local.group} onChange={(v) => set("group", v)}>
        {GROUP_OPTIONS.map((o) => (
          <option key={o.value} value={o.value}>{o.label}</option>
        ))}
      </Select>
      <label className="ml-auto flex items-center gap-2 text-[12px] text-[var(--color-ink-3)]">
        <input
          type="checkbox"
          checked={local.comparableOnly}
          onChange={(e) => set("comparableOnly", e.target.checked)}
        />
        Comparable only
      </label>
    </div>
  )
}

function Select({
  label,
  value,
  onChange,
  children,
}: {
  label: string
  value: string
  onChange: (v: string) => void
  children: React.ReactNode
}) {
  return (
    <label className="flex items-center gap-2 text-[12px] text-[var(--color-ink-3)]">
      <span className="font-medium">{label}</span>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="rounded-md border border-[var(--color-line)] bg-[var(--color-surface)] px-2 py-1 text-[12px] text-[var(--color-ink)]"
      >
        {children}
      </select>
    </label>
  )
}
