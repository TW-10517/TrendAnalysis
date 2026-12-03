import clsx from 'clsx'
import { NavLink } from 'react-router-dom'
import { getJSON, type AITarget, type QuestionRow } from '../lib/api'
import { useApi } from '../lib/useApi'

const NAV = [
  { group: 'ANALYZE', items: [
    { to: '/', label: 'Overview' },
    { to: '/compare', label: 'Compare months' },
    { to: '/heatmap', label: 'Heatmap' },
    { to: '/competitors', label: 'Competitors' },
    { to: '/citations', label: 'Citations' },
    { to: '/sites', label: 'Site actions' },
    { to: '/responses', label: 'Response explorer' },
  ] },
  { group: 'OPERATE', items: [
    { to: '/run', label: 'Run survey' },
    { to: '/questions', label: 'Questions' },
    { to: '/reports', label: 'Reports' },
    { to: '/settings', label: 'Settings' },
  ] },
] as const

function NextRunCard() {
  const ais = useApi(() => getJSON<AITarget[]>('/settings/ai-targets'), 'ai-targets')
  const qs = useApi(() => getJSON<QuestionRow[]>('/questions'), 'questions')
  const nAis = ais.data?.length
  const nQs = qs.data?.filter((q) => q.active).length
  return (
    <div className="mt-auto rounded-card border border-line p-3 text-xs leading-normal text-ink-3">
      <div className="font-semibold text-ink">Next run</div>
      <div>Not scheduled · start it from Run survey</div>
      <div className="tabular">
        {nAis == null || nQs == null ? 'Loading…' : `${nAis} AIs · ${nQs} active questions`}
      </div>
    </div>
  )
}

export function Sidebar() {
  return (
    <aside className="flex w-full flex-col gap-5 border-b border-line bg-surface px-3.5 py-5 md:sticky md:top-0 md:h-screen md:w-62 md:shrink-0 md:border-r md:border-b-0">
      <div className="flex items-center gap-2.5 px-1.5">
        <div className="flex size-7.5 items-center justify-center rounded-[7px] bg-accent" aria-hidden="true">
          <svg width="16" height="16" viewBox="0 0 16 16"><path d="M2 12l4-4 3 3 5-6" stroke="#fff" strokeWidth="1.8" fill="none" strokeLinecap="round" strokeLinejoin="round" /></svg>
        </div>
        <div>
          <div className="text-sm font-bold">AI Rec Monitor</div>
          <div className="text-xs text-muted">GALLERIA · Thirdwave</div>
        </div>
      </div>
      <nav aria-label="Main" className="flex flex-col gap-0.5 max-md:flex-row max-md:flex-wrap">
        {NAV.map((g, i) => (
          <div key={g.group} className="contents">
            <div className={clsx('px-2.5 pb-1 text-[11px] font-semibold tracking-[.06em] text-muted max-md:hidden', i ? 'pt-3.5' : 'pt-1')}>{g.group}</div>
            {g.items.map((item) => (
              <NavLink key={item.to} to={item.to} end={item.to === '/'}
                className={({ isActive }) => clsx(
                  'rounded-md px-2.5 py-2 text-sm outline-none focus-visible:ring-2 focus-visible:ring-accent',
                  isActive ? 'bg-accent-tint font-semibold text-accent' : 'text-ink-3 hover:bg-line-soft hover:text-ink',
                )}>
                {item.label}
              </NavLink>
            ))}
          </div>
        ))}
      </nav>
      <div className="max-md:hidden contents"><NextRunCard /></div>
    </aside>
  )
}
