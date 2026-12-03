import { afterEach, expect, test, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import App from '../App'

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

test('one Collect button starts everything and shows live progress, then the summary link', async () => {
  let phase = 'idle'
  const calls: string[] = []
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    calls.push(`${init?.method ?? 'GET'} ${url}`)
    if (url === '/api/collect/start') phase = 'collecting'
    const status = phase === 'idle' ? { phase } : {
      phase, run_id: 3, month: '2026-12', note: '', analysis: { done: 0, total: 0 },
      per_ai: { A1: { total: 4, done: 1, failed: 0 } },
      current: { ai_id: 'A1', question_id: 'Q08', question_text: '画像生成AIにおすすめのPCは？' }, failed: [] }
    const data = url === '/api/settings/ai-targets' ? [{ id: 'A1', name: 'ChatGPT', kind: 'chat', allowed_modes: ['automatic'], display_order: 1 }]
      : url === '/api/questions' ? [{ id: 'Q01', group: 'A', tags: [], active: true, text: 'x', version: 1 },
                                    { id: 'Q08', group: 'B', tags: [], active: true, text: 'y', version: 1 }]
      : status
    return { ok: true, status: 200, json: async () => data }
  }))
  render(<MemoryRouter initialEntries={['/run']}><App /></MemoryRouter>)
  expect(await screen.findByText(/2 active questions × ChatGPT · about 4 answers/)).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Collect' }))
  await waitFor(() => expect(calls).toContain('POST /api/collect/start'))
  expect(await screen.findByText('Asking 2 of 4')).toBeTruthy()
  expect(screen.getByText('ChatGPT · Q08 · 画像生成AIにおすすめのPCは？')).toBeTruthy()
  expect(screen.getByRole('button', { name: 'Stop' })).toBeTruthy()
  expect(screen.queryByText(/Capture|Import|Finish/)).toBeNull()  // nothing manual left
})
