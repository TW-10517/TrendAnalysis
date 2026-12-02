import clsx from "clsx"
import { Card } from "./Card"

export type KpiCardProps = {
  label: string
  value: string
  change?: string | null
  changeDirection?: "up" | "down" | "flat"
  range?: string | null
  n?: number | null
  notable?: boolean
}

export function KpiCard({
  label,
  value,
  change,
  changeDirection = "flat",
  range,
  n,
  notable,
}: KpiCardProps) {
  return (
    <Card data-testid="kpi-card" className="p-4">
      <div className="flex items-start justify-between">
        <div className="text-[12px] text-[var(--color-muted)]">{label}</div>
        {notable && (
          <span className="rounded-full bg-[var(--color-accent-tint)] px-2 py-0.5 text-[10px] font-medium text-[var(--color-accent)]">
            notable
          </span>
        )}
      </div>
      <div className="tabular mt-2 text-[24px] font-semibold text-[var(--color-ink)]">
        {value}
      </div>
      <div className="mt-2 flex items-center gap-2 text-[12px]">
        {change && (
          <span
            className={clsx(
              "tabular",
              changeDirection === "up" && "text-[var(--color-accent)]",
              changeDirection === "down" && "text-[var(--color-alert)]",
              changeDirection === "flat" && "text-[var(--color-muted)]",
            )}
          >
            {change}
          </span>
        )}
        {range && (
          <span className="tabular text-[var(--color-faint)]">{range}</span>
        )}
        {n != null && (
          <span className="tabular ml-auto text-[var(--color-faint)]">n={n}</span>
        )}
      </div>
    </Card>
  )
}
