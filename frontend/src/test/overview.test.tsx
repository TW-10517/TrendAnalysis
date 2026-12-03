import { afterEach, expect, test, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import App from '../App'
import type { OverviewData } from '../pages/Overview'

const rate = (k: number, n: number) => ({ k, n, value: n ? k / n : null, low: 0.1, high: 0.4 })
const DATA: OverviewData = {
  empty: false, months: ['2026-12', '2026-11'], month: '2026-12', compare_month: '2026-11',
  runs: [{ id: 2, label: '', started_at: null, ended_at: null }], n_rows: 63, n_collected: 50,
  kpis: { mention_rate: rate(11, 50), first_place_rate: rate(6, 50), gpu_reading_rate: rate(16, 20) },
  diff: { mention_rate: { change: 0.06, notable: true }, first_place_rate: { change: -0.02, notable: false } },
  own_cited_named: { k: 10, n: 18 },
  own_family_rank: { rank: 2, answers: 14, leader: { family: 'Mouse (G-Tune, NEXTGEAR, DAIV)', answers: 16, own: false } },
  by_ai: [{ ai_id: 'A1', n: 17, mention_rate: rate(6, 17), first_place_rate: rate(4, 17) },
          { ai_id: 'A4', n: 17, mention_rate: rate(1, 17), first_place_rate: rate(0, 17) }],
  brand_families: [{ family: 'Mouse (G-Tune, NEXTGEAR, DAIV)', answers: 16, own: false, rank: 1 },
                   { family: 'GALLERIA / Dospara / Thirdwave', answers: 14, own: true, rank: 2 }],
  heatmap: [{ question_id: 'Q08', cells: { A1: { rank: 2, named: true, answers: 1 }, A4: { rank: null, named: false, answers: 1 } } },
            { question_id: 'Q10', cells: { A1: { rank: null, named: false, answers: 1 } } }],
  own_citations: [{ ai_id: 'A1', citing: 5, named: 5 }],
  risks: { alerts: [1, 2, 3, 4].map((i) => ({ ai: 'A3', question: `N0${i}`, kind: 'outdated', quote: `alert ${i}` })), notes: [] },
  ai_names: { A1: 'ChatGPT', A4: 'Perplexity' }, question_text: { Q08: '画像生成AI', Q10: 'ローカルLLM' },
}

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

test('overview shows KPIs with changes, findings as titles, heatmap and risks', async () => {
  const fetch = vi.fn(async (url: string) => ({ ok: true, status: 200,
    json: async () => (url.startsWith('/api/overview') ? DATA : []) }))
  vi.stubGlobal('fetch', fetch)
  render(<MemoryRouter initialEntries={['/?months=2026-12&compare_month=2026-11']}><App /></MemoryRouter>)
  expect(await screen.findByText('22%')).toBeTruthy()
  expect(fetch.mock.calls.some(([u]) => u === '/api/overview?months=2026-12&compare_month=2026-11')).toBe(true)
  expect(screen.getByText('+6.0 pt')).toBeTruthy()
  expect(screen.getByText('-2.0 pt · not significant')).toBeTruthy()
  expect(screen.getByText('#2')).toBeTruthy()
  expect(screen.getByText('GALLERIA is 2nd, 2 answers behind Mouse')).toBeTruthy()
  expect(screen.getByText('ChatGPT names GALLERIA most often')).toBeTruthy()
  expect(screen.getByText('Use-case questions: 1 of 2 have no GALLERIA mention')).toBeTruthy()
  const cell = screen.getByText('2nd')
  expect(cell.getAttribute('href')).toBe('/responses?months=2026-12&question=Q08&ai=A1')
  expect(screen.getByText('n/a')).toBeTruthy()  // Perplexity was not asked Q10
  const risks = screen.getByText('Risk alerts').closest('section')!
  expect(within(risks).queryByText('alert 4')).toBeNull()
  fireEvent.click(within(risks).getByText('View all 4'))
  expect(within(risks).getByText('alert 4')).toBeTruthy()
})

test('empty database explains how to start', async () => {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => ({ ok: true, status: 200,
    json: async () => (url.startsWith('/api/overview') ? { empty: true, months: [] } : []) })))
  render(<MemoryRouter><App /></MemoryRouter>)
  expect(await screen.findByText(/No survey data yet/)).toBeTruthy()
})
