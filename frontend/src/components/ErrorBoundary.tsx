import { Component, type ReactNode } from 'react'

/** Keeps the sidebar usable when one screen fails, and says what to do. */
/** Mount it with a key per screen so moving to another screen starts fresh. */
export class ErrorBoundary extends Component<{ children: ReactNode }, { error: Error | null }> {
  state = { error: null as Error | null }
  static getDerivedStateFromError(error: Error) { return { error } }
  render() {
    if (!this.state.error) return this.props.children
    return (
      <div role="alert" className="rounded-card border border-alert/30 bg-alert-tint px-4 py-3 text-[13px] text-alert">
        This screen stopped working ({this.state.error.message}). Reload the page; if it happens again, copy this message to the developer.
        <button className="ml-3 font-semibold underline" onClick={() => window.location.reload()}>Reload</button>
      </div>
    )
  }
}
