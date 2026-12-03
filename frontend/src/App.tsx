import { Route, Routes } from "react-router-dom"
import { Layout } from "./components/Layout"
import { Overview } from "./pages/Overview"
import { Ask } from "./pages/Ask"
import { Questions } from "./pages/Questions"
import { Citations } from "./pages/Citations"
import { Compare } from "./pages/Compare"
import { Competitors } from "./pages/Competitors"
import { Heatmap } from "./pages/Heatmap"
import { Reports } from "./pages/Reports"
import { Responses } from "./pages/Responses"
import { RunSurvey } from "./pages/RunSurvey"
import { Settings } from "./pages/Settings"
import { Sites } from "./pages/Sites"

// BrowserRouter is in main.tsx; nesting another one here would crash the app.
export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Overview />} />
        <Route path="heatmap" element={<Heatmap />} />
        <Route path="responses" element={<Responses />} />
        <Route path="citations" element={<Citations />} />
        <Route path="sites" element={<Sites />} />
        <Route path="compare" element={<Compare />} />
        <Route path="competitors" element={<Competitors />} />
        <Route path="ask" element={<Ask />} />
        <Route path="run" element={<RunSurvey />} />
        <Route path="questions" element={<Questions />} />
        <Route path="reports" element={<Reports />} />
        <Route path="settings" element={<Settings />} />
      </Route>
    </Routes>
  )
}
