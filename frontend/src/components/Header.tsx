export function Header({ title, subtitle }: { title: string; subtitle?: string }) {
  return (
    <header className="border-b border-[var(--color-line)] bg-[var(--color-surface)] px-6 py-4">
      <h1 className="text-[18px] font-semibold text-[var(--color-ink)]">
        {title}
      </h1>
      {subtitle && (
        <div className="mt-1 text-[12px] text-[var(--color-muted)]">
          {subtitle}
        </div>
      )}
    </header>
  )
}
