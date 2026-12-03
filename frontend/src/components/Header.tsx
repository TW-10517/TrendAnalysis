import { useEffect, useRef, useState } from "react"

export function Header({ title, subtitle, info }: { title: string; subtitle?: string; info?: string }) {
  const [open, setOpen] = useState(false)
  const wrapRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    function onDocClick(e: MouseEvent) {
      if (wrapRef.current && !wrapRef.current.contains(e.target as Node)) setOpen(false)
    }
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") setOpen(false)
    }
    document.addEventListener("mousedown", onDocClick)
    document.addEventListener("keydown", onKey)
    return () => {
      document.removeEventListener("mousedown", onDocClick)
      document.removeEventListener("keydown", onKey)
    }
  }, [open])

  return (
    <header className="flex items-start justify-between border-b border-[var(--color-line)] bg-[var(--color-surface)] px-6 py-4">
      <div>
        <h1 className="text-[18px] font-semibold text-[var(--color-ink)]">{title}</h1>
        {subtitle && (
          <div className="mt-1 text-[12px] text-[var(--color-muted)]">{subtitle}</div>
        )}
      </div>
      {info && (
        <div ref={wrapRef} className="relative">
          <button
            type="button"
            aria-label={open ? "Hide page description" : "Show page description"}
            aria-expanded={open}
            data-testid="page-info-toggle"
            onClick={() => setOpen((v) => !v)}
            className={
              "flex h-8 w-8 items-center justify-center rounded-full border transition " +
              (open
                ? "border-[var(--color-accent)] bg-[var(--color-accent)] text-white"
                : "border-[var(--color-line)] bg-[var(--color-surface)] text-[var(--color-muted)] hover:border-[var(--color-accent)] hover:text-[var(--color-accent)]")
            }
            title="What is this page for?"
          >
            {/* lightbulb (tube light) */}
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M9 18h6" />
              <path d="M10 22h4" />
              <path d="M12 2a7 7 0 0 0-4 12.7c.7.6 1 1.5 1 2.3v1h6v-1c0-.8.3-1.7 1-2.3A7 7 0 0 0 12 2z" />
            </svg>
          </button>
          {open && (
            <div
              role="dialog"
              aria-label={`${title} — page description`}
              data-testid="page-info-panel"
              className="absolute right-0 z-20 mt-2 w-[22rem] max-w-[90vw] rounded-lg border border-[var(--color-line)] bg-[var(--color-surface)] p-4 text-[13px] leading-relaxed text-[var(--color-ink)] shadow-lg"
            >
              <div className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-[var(--color-muted)]">
                What this page is for
              </div>
              {info}
            </div>
          )}
        </div>
      )}
    </header>
  )
}
