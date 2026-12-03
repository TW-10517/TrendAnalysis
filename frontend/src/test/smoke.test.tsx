import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import App from '../App'
import { KpiCard } from '../components/Cards'
import { exportHref, filtersToQuery } from '../lib/api'

const API: Record<string, unknown> = {
  '/api/runs': [{ id: 2, month: '2026-12', label: '', status: 'done', collector_modes: {}, started_at: null, ended_at: null, responses: 4, ok: 4 },
                { id: 1, month: '2026-11', label: '', status: 'done', collector_modes: {}, started_at: null, ended_at: null, responses: 4, ok: 3 }],
  '/api/settings/ai-targets': [{ id: 'A1', name: 'ChatGPT', kind: 'chat', allowed_modes: ['assisted'], display_order: 1 },
                               { id: 'A4', name: 'Perplexity', kind: 'chat', allowed_modes: ['assisted'], display_order: 4 }],
  '/api/questions': [{ id: 'A01', group: 'A', tags: [], active: true, text: 'AI PC?', version: 1 },
                     { id: 'B01', group: 'B', tags: [], active: false, text: 'x', version: 1 }],
}

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const body = API[url.split('?')[0]]
    return { ok: body !== undefined, status: body ? 200 : 404, json: async () => body }
  }))
})
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

const at = (path: string) => render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>)

test('sidebar has the mockup groups, screens and the active page', async () => {
  at('/questions')
  const nav = screen.getByRole('navigation', { name: 'Main' })
  for (const label of ['ANALYZE', 'OPERATE', 'Overview', 'Compare months', 'Site actions', 'Run survey', 'Settings'])
    expect(within(nav).getByText(label)).toBeTruthy()
  expect(within(nav).getByText('Questions').getAttribute('aria-current')).toBe('page')
  expect(await screen.findByText('2 AIs · 1 active questions')).toBeTruthy()
})

test('filter bar lists months newest first and offers a compare month', async () => {
  at('/')
  const month = await screen.findByLabelText('Month') as HTMLSelectElement
  await screen.findByText('Dec 2026')
  expect([...month.options].map((o) => o.value)).toEqual(['2026-12', '2026-11'])
  const compare = screen.getByLabelText('Compare to') as HTMLSelectElement
  expect([...compare.options].map((o) => o.value)).toEqual(['', '2026-11'])
  fireEvent.change(compare, { target: { value: '2026-11' } })
  expect(compare.value).toBe('2026-11')
})

test('KPI card shows baseline, change, range and n', () => {
  render(<>
    <KpiCard label="GALLERIA mention rate" value="22%" change={null} note="11 of 50 answers" range="13–35%" />
    <KpiCard label="Rank" value="#2" />
    <KpiCard label="First-place rate" value="12%" change={{ pts: -4.2, notable: true }} />
  </>)
  expect(screen.getAllByText('Baseline')).toHaveLength(1)  // a KPI with no comparison shows no badge
  expect(screen.getByText('-4.2 pt')).toBeTruthy()
  expect(screen.getByText('95% range 13–35%')).toBeTruthy()
})

test('filters map to the API parameter names, including exports', () => {
  const f = { months: ['2026-12'], compare_month: '2026-11', ai: ['A1', 'A4'], group: ['A'] }
  expect(filtersToQuery(f).toString()).toBe('months=2026-12&compare_month=2026-11&ai=A1&ai=A4&group=A')
  expect(exportHref('responses', 'csv', f)).toBe('/api/export/responses.csv?months=2026-12&compare_month=2026-11&ai=A1&ai=A4&group=A')
})
