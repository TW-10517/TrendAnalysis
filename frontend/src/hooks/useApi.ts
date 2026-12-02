import { useEffect, useRef, useState } from "react"

export type ApiState<T> = {
  data: T | null
  error: string | null
  loading: boolean
}

export function useApi<T>(fetcher: () => Promise<T>, deps: readonly unknown[]): ApiState<T> {
  const [state, setState] = useState<ApiState<T>>({ data: null, error: null, loading: true })
  const latest = useRef(0)
  useEffect(() => {
    const id = ++latest.current
    setState((s) => ({ ...s, loading: true, error: null }))
    fetcher()
      .then((data) => {
        if (id === latest.current) setState({ data, error: null, loading: false })
      })
      .catch((e: unknown) => {
        if (id === latest.current) {
          setState({ data: null, error: e instanceof Error ? e.message : String(e), loading: false })
        }
      })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)
  return state
}
