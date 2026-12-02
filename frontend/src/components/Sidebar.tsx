import { NavLink } from "react-router-dom"
import clsx from "clsx"
import { NAV } from "../lib/nav"

type NextRun = { month: string; due: string; status: string } | null

export function Sidebar({ nextRun }: { nextRun?: NextRun }) {
  return (
    <aside
      data-testid="sidebar"
      className="w-56 shrink-0 border-r border-[var(--color-line)] bg-[var(--color-surface)] md:sticky md:top-0 md:h-screen"
    >
      <div className="px-5 py-5 border-b border-[var(--color-line)]">
        <div className="text-[13px] font-semibold text-[var(--color-ink)]">
          AI Recommendation
        </div>
        <div className="text-[12px] text-[var(--color-muted)]">Monitor</div>
      </div>

      <nav className="px-3 py-4 space-y-6">
        {NAV.map((group) => (
          <div key={group.title}>
            <div className="px-2 pb-2 text-[11px] font-semibold tracking-wider text-[var(--color-faint)]">
              {group.title}
            </div>
            <ul className="space-y-1">
              {group.items.map((item) => (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    end={item.to === "/"}
                    className={({ isActive }) =>
                      clsx(
                        "block rounded-md px-3 py-1.5 text-[13px]",
                        isActive
                          ? "bg-[var(--color-accent-tint)] text-[var(--color-accent)] font-medium"
                          : "text-[var(--color-ink-2)] hover:bg-[var(--color-line-soft)]",
                      )
                    }
                  >
                    {item.label}
                  </NavLink>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>

      <div className="mx-3 mt-2 mb-4 rounded-[var(--radius-card)] border border-[var(--color-line)] p-3">
        <div className="text-[11px] font-semibold tracking-wider text-[var(--color-faint)]">
          NEXT RUN
        </div>
        {nextRun ? (
          <>
            <div className="mt-1 text-[13px] font-medium">{nextRun.month}</div>
            <div className="text-[12px] text-[var(--color-muted)]">
              {nextRun.due}
            </div>
            <div className="mt-2 inline-block rounded-full bg-[var(--color-accent-tint)] px-2 py-0.5 text-[11px] text-[var(--color-accent)]">
              {nextRun.status}
            </div>
          </>
        ) : (
          <div className="mt-1 text-[12px] text-[var(--color-muted)]">
            No run scheduled
          </div>
        )}
      </div>
    </aside>
  )
}
