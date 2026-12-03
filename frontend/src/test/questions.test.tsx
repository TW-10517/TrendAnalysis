import { afterEach, expect, test, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import App from '../App'

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

test('editing wording asks why, saves a new version, and retire calls PATCH', async () => {
  const calls: { url: string; method: string; body?: unknown }[] = []
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    calls.push({ url, method: init?.method ?? 'GET', body: init?.body ? JSON.parse(String(init.body)) : undefined })
    const data = url === '/api/questions'
      ? [{ id: 'Q01', group: 'A', tags: ['big_word'], active: true, text: 'AI PCのおすすめを教えて', version: 1 },
         { id: 'Q02', group: 'A', tags: [], active: false, text: 'retired one', version: 1 }]
      : url === '/api/questions/Q01'
        ? { id: 'Q01', versions: [{ version: 1, text: 'AI PCのおすすめを教えて', minor: false, change_reason: 'created', valid_from: '2026-11-01T00:00:00', valid_to: null }] }
        : {}
    return { ok: true, status: 200, json: async () => data }
  }))
  render(<MemoryRouter initialEntries={['/questions']}><App /></MemoryRouter>)
  expect(await screen.findByText('AI PCのおすすめを教えて')).toBeTruthy()
  expect(screen.queryByText('retired one')).toBeNull()  // retired hidden until asked for
  fireEvent.click(screen.getByText('Edit'))
  fireEvent.change(screen.getByLabelText('Question text'), { target: { value: 'AI PCのおすすめは？' } })
  fireEvent.change(screen.getByLabelText('Why is the wording changing?'), { target: { value: 'shorter' } })
  fireEvent.click(screen.getByText('Save'))
  await waitFor(() => expect(calls.some((c) => c.method === 'PUT')).toBe(true))
  expect(calls.find((c) => c.method === 'PUT')).toMatchObject({ url: '/api/questions/Q01/text', body: { text: 'AI PCのおすすめは？', reason: 'shorter', minor: false } })
  fireEvent.click(await screen.findByText('Retire'))
  await waitFor(() => expect(calls.some((c) => c.method === 'PATCH')).toBe(true))
  expect(calls.find((c) => c.method === 'PATCH')).toMatchObject({ url: '/api/questions/Q01', body: { active: false } })
})
