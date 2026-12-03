import type { ReactNode } from 'react'

/** Highlights brand words as <mark> elements. The answer is shown as text; its HTML is never rendered. */
export function highlight(text: string, words: string[]): ReactNode[] {
  if (!words.length) return [text]
  const esc = words.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
  return text.split(new RegExp(`(${esc.join('|')})`, 'g')).map((part, i) =>
    i % 2 ? <mark key={i} className="rounded bg-accent-tint px-0.5 text-accent">{part}</mark> : part)
}
