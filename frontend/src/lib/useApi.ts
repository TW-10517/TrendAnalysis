import { useEffect, useState } from 'react'

export type Loadable<T> = { data: T | null; error: string | null; loading: boolean }

/** Loads once per key; the key should change whenever the request changes. */
export function useApi<T>(load: () => Promise<T>, key: string): Loadable<T> {
  const [state, setState] = useState<{ key: string | null; data: T | null; error: string | null }>(
    { key: null, data: null, error: null })
  useEffect(() => {
    let live = true
    load()
      .then((data) => live && setState({ key, data, error: null }))
      .catch((e: unknown) => live && setState({ key, data: null, error: e instanceof Error ? e.message : String(e) }))
    return () => { live = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key])
  // Keep showing the previous data while the next key loads, so filters don't flash empty.
  return { data: state.data, error: state.key === key ? state.error : null, loading: state.key !== key }
}
