import clsx from 'clsx'
import type { ReactNode } from 'react'
import { buttonClass } from '../lib/ui'

export type Change = { pts: number; notable: boolean } | null

/** Headline number: value, change vs the compared month, 95% range and n.
 *  change null = no month to compare (Baseline); undefined = this KPI has no comparison (no badge). */
function changeBadge(change: Change | undefined): { text: string; cls: string } | null {
  if (change === undefined) return null
  if (change === null) return { text: 'Baseline', cls: 'bg-accent-tint text-accent' }
  const sign = change.pts > 0 ? '+' : ''
  const text = `${sign}${change.pts.toFixed(1)} pt${change.notable ? '' : ' · not significant'}`
  if (!change.notable) return { text, cls: 'bg-line-soft text-muted' }
  return { text, cls: change.pts >= 0 ? 'bg-accent-tint text-accent' : 'bg-alert-tint text-alert' }
}

export function KpiCard({ label, value, change, range, note }: {
  label: string; value: string; change?: Change; range?: string; note?: ReactNode
}) {
  const badge = changeBadge(change)
  return (
    <div className="rounded-card border border-line bg-surface p-4">
      <div className="text-[13px] font-medium text-ink-3">{label}</div>
      <div className="mt-2 flex flex-wrap items-baseline gap-2">
        <span className="text-[30px] font-bold tracking-[-.02em] tabular">{value}</span>
        {badge && <span className={clsx('rounded px-1.5 py-0.5 text-xs font-semibold', badge.cls)}>{badge.text}</span>}
      </div>
      {note && <div className="mt-1.5 text-xs text-muted tabular">{note}</div>}
      {range && <div className="mt-0.5 text-xs text-faint tabular">95% range {range}</div>}
    </div>
  )
}

/** Section card whose title states the finding; subtitle says what is measured. */
export function ChartCard({ title, subtitle, action, children, className }: {
  title: string; subtitle?: string; action?: ReactNode; children: ReactNode; className?: string
}) {
  return (
    <section className={clsx('min-w-0 rounded-card border border-line bg-surface p-4.5', className)}>
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-[15px] font-semibold">{title}</h2>
          {subtitle && <div className="mt-1 text-xs text-muted">{subtitle}</div>}
        </div>
        {action}
      </div>
      <div className="mt-3.5">{children}</div>
    </section>
  )
}

/** Table card with CSV / Excel export of exactly the filtered rows. */
export function TableCard({ title, subtitle, exportLinks, children }: {
  title: string; subtitle?: string; exportLinks?: { csv: string; xlsx: string }; children: ReactNode
}) {
  return (
    <ChartCard title={title} subtitle={subtitle} action={exportLinks && (
      <div className="flex gap-2">
        <a className={buttonClass.secondary} href={exportLinks.csv} download>Export CSV</a>
        <a className={buttonClass.secondary} href={exportLinks.xlsx} download>Excel</a>
      </div>
    )}>
      <div className="overflow-x-auto">{children}</div>
    </ChartCard>
  )
}

/** Empty and error states tell the user what to do next. */
export function Notice({ tone = 'info', children }: { tone?: 'info' | 'error'; children: ReactNode }) {
  return (
    <div role={tone === 'error' ? 'alert' : 'status'}
      className={clsx('rounded-card border px-4 py-3 text-[13px]',
        tone === 'error' ? 'border-alert/30 bg-alert-tint text-alert' : 'border-line bg-surface text-ink-3')}>
      {children}
    </div>
  )
}
