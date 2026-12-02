import { expect, test } from 'vitest'
import { render, screen } from '@testing-library/react'
import App from '../App'

test('app renders its title', () => {
  render(<App />)
  expect(screen.getByText('AI Recommendation Monitor')).toBeTruthy()
})
