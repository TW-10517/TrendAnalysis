import { afterEach, expect, test, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import App from '../App'

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

test('toggle switches the measure and cells open the answers', async () => {
  const cell = (g: number, o: number, ids: number[], rank: number | null = null) =>
    ({ galleria: g, own_group: o, rank, collected: ids.length, answers: ids.length, response_ids: ids, statuses: ['ok'] })
  vi.stubGlobal('fetch', vi.fn(async (url: string) => ({ ok: true, status: 200, json: async () => (url.startsWith('/api/heatmap') ? {
    months: ['2026-11'], month: '2026-11', ais: ['A1', 'A4'], ai_names: { A1: 'ChatGPT', A4: 'Perplexity' },
    rows: [{ question_id: 'Q08', group: 'B', text: '画像生成AI', cells: { A1: cell(2, 3, [11, 12], 2), A4: cell(0, 1, [13]) } }],
  } : []) })))
  render(<MemoryRouter initialEntries={['/heatmap']}><App /></MemoryRouter>)
  const two = await screen.findByText('2')
  expect(two.closest('a')!.getAttribute('href')).toBe('/responses?months=2026-11&question=Q08&ai=A1')
  expect(screen.getByText('0').closest('a')!.getAttribute('href')).toBe('/responses?months=2026-11&id=13')
  fireEvent.click(screen.getByRole('radio', { name: /Own group/ }))
  expect(await screen.findByText('3')).toBeTruthy()
  expect(screen.getByText('Where any own-group brand is recommended')).toBeTruthy()
})
