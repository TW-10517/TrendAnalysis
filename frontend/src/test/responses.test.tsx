import { afterEach, expect, test, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import App from '../App'
import { highlight } from '../lib/highlight'

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

test('highlight marks brand words and never interprets HTML', () => {
  const { container } = render(<div>{highlight('<b>x</b> GALLERIAとガレリア', ['GALLERIA', 'ガレリア'])}</div>)
  expect(container.querySelectorAll('mark')).toHaveLength(2)
  expect(container.querySelector('b')).toBeNull()
  expect(container.textContent).toContain('<b>x</b>')
})

test('queue tab filters, opening a row shows the answer, and a correction posts an override', async () => {
  const calls: { url: string; body?: unknown }[] = []
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    calls.push({ url, body: init?.body ? JSON.parse(String(init.body)) : undefined })
    const row = { id: 5, run_id: 1, ai_id: 'A1', question_id: 'Q08', question_group: 'B', question_text: '画像生成AI', attempt: 1,
                  status: 'ok', collector_mode: 'assisted', interpretation: 'gpu', galleria_score: 2, own_group_score: 2,
                  galleria_rank: 2, sentiment: 'neutral', needs_review: true }
    const data = url.startsWith('/api/responses/5') ? { ...row, text: 'おすすめはGALLERIAです', status_reason: '', model_name: 'gpt-5',
        has_screenshot: false, highlights: ['GALLERIA'], overrides: {}, citations: [],
        label: { interpretation: 'gpu', galleria_score: 2, own_group_score: 2, galleria_rank: 2, reasons: { GALLERIA: 'VRAM 16GB' }, specs: {}, sentiment: 'neutral', needs_review: true },
        brands: [{ brand: 'GALLERIA', rank: 2, recommended: true, score: 2, products: [] }] }
      : url.startsWith('/api/responses') ? { total: 1, items: [row] }
      : url.startsWith('/api/settings/ai-targets') ? [{ id: 'A1', name: 'ChatGPT' }] : []
    return { ok: true, status: 200, json: async () => data }
  }))
  render(<MemoryRouter initialEntries={['/responses?months=2026-11']}><App /></MemoryRouter>)
  fireEvent.click(await screen.findByRole('tab', { name: 'Needs review' }))
  await waitFor(() => expect(calls.some((c) => c.url.includes('queue=needs_review'))).toBe(true))
  fireEvent.click((await screen.findAllByText('画像生成AI'))[0])
  const panel = await screen.findByRole('complementary', { name: 'Answer detail' })
  expect(await within(panel).findByText('VRAM 16GB')).toBeTruthy()
  expect(within(panel).getByText('GALLERIA', { selector: 'mark' })).toBeTruthy()
  fireEvent.change(within(panel).getByLabelText('GALLERIA score'), { target: { value: '3' } })
  await waitFor(() => expect(calls.some((c) => c.url === '/api/overrides')).toBe(true))
  expect(calls.find((c) => c.url === '/api/overrides')!.body).toEqual({ target: 'response_label', natural_key: 'response:5', field: 'galleria_score', value: 3 })
})
