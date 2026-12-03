import { Route, Routes } from 'react-router-dom'
import { Layout } from './components/Layout'
import { Overview } from './pages/Overview'
import { Planned } from './pages/Planned'

const SCREENS: { path: string; title: string; task: string; filters?: boolean }[] = [
  { path: '/compare', title: 'Compare months', task: 'T-025' },
  { path: '/heatmap', title: 'Heatmap', task: 'T-023' },
  { path: '/competitors', title: 'Competitors', task: 'T-026' },
  { path: '/citations', title: 'Citations', task: 'T-024' },
  { path: '/sites', title: 'Site actions', task: 'T-024' },
  { path: '/responses', title: 'Response explorer', task: 'T-022' },
  { path: '/run', title: 'Run survey', task: 'T-020', filters: false },
  { path: '/questions', title: 'Questions', task: 'T-021', filters: false },
  { path: '/reports', title: 'Reports', task: 'T-027', filters: false },
  { path: '/settings', title: 'Settings', task: 'T-028', filters: false },
]

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<Overview />} />
        {SCREENS.map((s) => <Route key={s.path} path={s.path} element={<Planned {...s} />} />)}
        <Route path="*" element={<Planned title="Page not found" task="check the address" filters={false} />} />
      </Route>
    </Routes>
  )
}
