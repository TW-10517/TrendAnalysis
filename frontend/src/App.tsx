import { Route, Routes } from 'react-router-dom'
import { Layout } from './components/Layout'
import { Citations } from './pages/Citations'
import { Heatmap } from './pages/Heatmap'
import { Overview } from './pages/Overview'
import { Planned } from './pages/Planned'
import { Questions } from './pages/Questions'
import { Responses } from './pages/Responses'
import { RunSurvey } from './pages/RunSurvey'
import { Sites } from './pages/Sites'

const SCREENS: { path: string; title: string; task: string; filters?: boolean }[] = [
  { path: '/compare', title: 'Compare months', task: 'T-025' },
  { path: '/competitors', title: 'Competitors', task: 'T-026' },
  { path: '/reports', title: 'Reports', task: 'T-027', filters: false },
  { path: '/settings', title: 'Settings', task: 'T-028', filters: false },
]

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<Overview />} />
        <Route path="/run" element={<RunSurvey />} />
        <Route path="/questions" element={<Questions />} />
        <Route path="/responses" element={<Responses />} />
        <Route path="/heatmap" element={<Heatmap />} />
        <Route path="/citations" element={<Citations />} />
        <Route path="/sites" element={<Sites />} />
        {SCREENS.map((s) => <Route key={s.path} path={s.path} element={<Planned {...s} />} />)}
        <Route path="*" element={<Planned title="Page not found" task="check the address" filters={false} />} />
      </Route>
    </Routes>
  )
}
