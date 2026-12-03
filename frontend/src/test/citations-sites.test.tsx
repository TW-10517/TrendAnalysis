import { afterEach, expect, test, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import App from '../App'

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

test('citations show top URLs, new/dropped and cited-not-named links', async () => {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => ({ ok: true, status: 200, json: async () => (url.startsWith('/api/citations/summary') ? {
    months: ['2026-12', '2026-11'], month: '2026-12', compare_month: '2026-11', n_answers: 10, answers_with_citations: 8,
    top_urls: [{ url: 'https://www.dospara.co.jp/ai', domain: 'dospara.co.jp', type: 'own', count: 5, ais: ['A1'], questions: ['Q08'] }],
    by_citation_type: { own: 5, third_party: 3 }, by_site_category: { major_media: 2 },
    cited_not_named: [{ response_id: 42, ai_id: 'A1', question_id: 'Q10' }], new_urls: ['https://new.example/'], dropped_urls: [],
  } : url.startsWith('/api/settings') ? [{ id: 'A1', name: 'ChatGPT' }] : []) })))
  render(<MemoryRouter initialEntries={['/citations']}><App /></MemoryRouter>)
  expect(await screen.findByText('dospara.co.jp is the most cited page')).toBeTruthy()
  expect(screen.getByText('1 / 0')).toBeTruthy()
  expect(screen.getByText('https://new.example/').getAttribute('rel')).toBe('noopener noreferrer')
  expect((await screen.findByText('ChatGPT · Q10')).getAttribute('href')).toBe('/responses?months=2026-12&id=42')
})

test('site actions default to the driving list and save a status', async () => {
  const calls: { url: string; body?: unknown }[] = []
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    calls.push({ url, body: init?.body ? JSON.parse(String(init.body)) : undefined })
    const site = { id: 1, url_canonical: 'https://media.jp/ai', domain: 'media.jp', site_category: 'major_media', category_reason: '',
      galleria_listed: false, galleria_position: null, competitors_listed: ['DAIV'], matched_competitors: ['DAIV'], contribution: 'strong',
      next_action: '掲載依頼', priority: 1, consecutive_months: 2, citation_count: 4, fetch_status: 'ok', owner: '', action_status: 'todo', note: '' }
    const data = url.startsWith('/api/sites/driving') ? [site] : url === '/api/sites/action' ? { status: 'done' } : []
    return { ok: true, status: 200, json: async () => data }
  }))
  render(<MemoryRouter initialEntries={['/sites']}><App /></MemoryRouter>)
  expect(await screen.findByText('Not listed')).toBeTruthy()
  fireEvent.change(screen.getByLabelText('Status for media.jp'), { target: { value: 'done' } })
  await waitFor(() => expect(calls.some((c) => c.url === '/api/sites/action')).toBe(true))
  expect(calls.find((c) => c.url === '/api/sites/action')!.body).toEqual({ url: 'https://media.jp/ai', status: 'done' })
})
