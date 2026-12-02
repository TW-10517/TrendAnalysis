import { Card, CardHeader } from "./Card"

export function TableCard({
  title,
  exportHref,
  children,
}: {
  title: string
  exportHref?: string
  children: React.ReactNode
}) {
  return (
    <Card data-testid="table-card">
      <CardHeader
        title={title}
        action={
          exportHref ? (
            <a
              href={exportHref}
              className="rounded-md border border-[var(--color-line)] px-2.5 py-1 text-[12px] text-[var(--color-ink-2)] hover:bg-[var(--color-line-soft)]"
              data-testid="export-button"
            >
              Export
            </a>
          ) : null
        }
      />
      <div className="overflow-x-auto">{children}</div>
    </Card>
  )
}
