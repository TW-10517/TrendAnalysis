import { Card } from "../components/cards/Card"

export function Placeholder({ name, task }: { name: string; task: string }) {
  return (
    <Card className="p-6">
      <div className="text-[14px] font-medium text-[var(--color-ink)]">{name}</div>
      <div className="mt-1 text-[12px] text-[var(--color-muted)]">
        Built in {task}.
      </div>
    </Card>
  )
}
