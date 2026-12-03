import { afterEach, expect, test, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import App from '../App'

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

const STATE = (done: number, failed: { key: string; ai_id: string; question_id: string; attempt: number; status: string; status_reason: string }[] = []) => ({
  run_id: 7, modes: { A1: 'assisted' }, running: false, current: null, failed,
  per_ai: { A1: { total: 2, done, failed: failed.length } },
  next: { A1: done < 2 ? { key: 'A1-Q08-1', question_id: 'Q08', question_text: '画像生成AIにおすすめのPCは？', attempt: 1, remaining: 2 - done } : null },
})

function stub(runs: unknown[]) {
  const calls: { url: string; body?: unknown }[] = []
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const body = init?.body ? JSON.parse(String(init.body)) : undefined
    calls.push({ url, body })
    const data: unknown =
      url === '/api/runs' ? runs
      : url === '/api/settings/ai-targets' ? [{ id: 'A1', name: 'ChatGPT', kind: 'chat', allowed_modes: ['assisted'], display_order: 1 }]
      : url.startsWith('/api/questions') ? [{ id: 'Q08', group: 'B', tags: [], active: true, text: '画像生成AIにおすすめのPCは？', version: 1 },
                                            { id: 'Q99', group: 'B', tags: [], active: false, text: 'retired', version: 1 }]
      : url === '/api/collect/runs' ? STATE(0)
      : url.endsWith('/assisted/capture') ? STATE(1, [{ key: 'A1-Q08-1', ai_id: 'A1', question_id: 'Q08', attempt: 1, status: 'login_wall', status_reason: 'marked' }])
      : url.startsWith('/api/collect/runs/7') ? STATE(0)
      : { state: 'idle' }
    return { ok: true, status: 200, json: async () => data }
  }))
  return calls
}

test('new run form offers only allowed modes and active questions, then shows the next question', async () => {
  const calls = stub([])
  render(<MemoryRouter initialEntries={['/run']}><App /></MemoryRouter>)
  const ai = await screen.findByLabelText('ChatGPT')
  expect(screen.queryByText('retired')).toBeNull()
  fireEvent.click(ai)
  const mode = screen.getByLabelText('ChatGPT collection mode') as HTMLSelectElement
  expect([...mode.options].map((o) => o.value)).toEqual(['assisted'])
  expect(screen.getByText('2 answers to collect')).toBeTruthy()
  fireEvent.click(screen.getByText('Create run'))
  expect(await screen.findByText('画像生成AIにおすすめのPCは？', { selector: 'p' })).toBeTruthy()
  const create = calls.find((c) => c.url === '/api/collect/runs')!
  expect(create.body).toMatchObject({ question_ids: ['Q08'], modes: { A1: 'assisted' } })
})

test('a collecting run resumes; recording a problem lists it with retry', async () => {
  const calls = stub([{ id: 7, month: '2026-12', label: '', status: 'collecting', collector_modes: { A1: 'assisted' },
                        started_at: null, ended_at: null, responses: 0, ok: 0 }])
  render(<MemoryRouter initialEntries={['/run']}><App /></MemoryRouter>)
  fireEvent.change(await screen.findByLabelText('Record a problem instead'), { target: { value: 'login_wall' } })
  expect(await screen.findByText('1 answer not collected')).toBeTruthy()
  expect(calls.find((c) => c.url.endsWith('/assisted/capture'))!.body).toMatchObject({ ai_id: 'A1', status: 'login_wall' })
  fireEvent.click(screen.getByText('Retry all'))
  expect(calls.some((c) => c.url === '/api/collect/runs/7/retry')).toBe(true)
})
