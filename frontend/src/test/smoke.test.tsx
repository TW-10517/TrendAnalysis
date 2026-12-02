import { expect, test } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import App from '../App'

test('app renders the shell with the Overview heading', () => {
  render(
    <MemoryRouter>
      <App />
    </MemoryRouter>,
  )
  expect(screen.getByText('AI Recommendation')).toBeTruthy()
  expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('Overview')
})
