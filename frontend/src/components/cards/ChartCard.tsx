import { Card, CardHeader } from "./Card"

export function ChartCard({
  title,
  children,
  action,
}: {
  title: string
  children: React.ReactNode
  action?: React.ReactNode
}) {
  return (
    <Card data-testid="chart-card">
      <CardHeader title={title} action={action} />
      <div className="p-4">{children}</div>
    </Card>
  )
}
