import { useCallback, useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'
import type { Filters } from './api'

/** Filters live in the URL so a filtered view can be bookmarked, shared and survives reloads. */
export function useFilters(): [Filters, (patch: Partial<Filters>) => void] {
  const [params, setParams] = useSearchParams()
  const filters = useMemo<Filters>(() => ({
    months: params.getAll('months'),
    compare_month: params.get('compare_month'),
    ai: params.getAll('ai'),
    group: params.getAll('group'),
    question: params.getAll('question'),
  }), [params])

  const update = useCallback((patch: Partial<Filters>) => {
    setParams((prev) => {
      const next = new URLSearchParams(prev)
      for (const [key, value] of Object.entries(patch)) {
        next.delete(key)
        if (Array.isArray(value)) value.forEach((v) => next.append(key, v))
        else if (value) next.set(key, value)
      }
      return next
    }, { replace: true })
  }, [setParams])

  return [filters, update]
}
