import type { ReactNode } from 'react'

export function PageHeader({ title, meta, actions }: { title: string; meta?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div>
        {meta && <div className="text-[13px] text-muted">{meta}</div>}
        <h1 className="mt-1 text-[26px] font-bold tracking-[-.01em]">{title}</h1>
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  )
}
