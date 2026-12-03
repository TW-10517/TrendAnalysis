const base = 'inline-flex h-9 items-center rounded-md px-3.5 text-sm outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-1'
export const buttonClass = {
  primary: `${base} bg-accent font-semibold text-white hover:bg-accent-hover`,
  secondary: `${base} border border-[#D0D5DD] bg-surface font-medium text-ink-2 hover:bg-line-soft`,
}

export function monthLabel(m: string): string {
  const [y, mo] = m.split('-').map(Number)
  return new Date(y, mo - 1, 1).toLocaleString('en-GB', { month: 'short', year: 'numeric' })
}

export const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`
