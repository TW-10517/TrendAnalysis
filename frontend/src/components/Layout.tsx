import { Outlet } from 'react-router-dom'
import { Sidebar } from './Sidebar'

export function Layout() {
  return (
    <div className="flex min-h-full flex-col bg-page text-ink md:flex-row">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:m-2 focus:rounded focus:bg-surface focus:p-2">Skip to content</a>
      <Sidebar />
      <main id="main" className="flex min-w-0 flex-1 flex-col gap-5 px-4 pt-6 pb-10 md:px-8">
        <Outlet />
      </main>
    </div>
  )
}
