import { Route, Routes } from "react-router-dom"
import { Layout } from "./components/Layout"
import { Placeholder } from "./pages/Placeholder"
import { Overview } from "./pages/Overview"
import { Ask } from "./pages/Ask"
import { Questions } from "./pages/Questions"
import { Responses } from "./pages/Responses"
import { RunSurvey } from "./pages/RunSurvey"
import { Settings } from "./pages/Settings"

// BrowserRouter is in main.tsx; nesting another one here would crash the app.
export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Overview />} />
        <Route path="heatmap" element={<Placeholder name="Heatmap" task="T-023" />} />
        <Route path="responses" element={<Responses />} />
        <Route path="citations" element={<Placeholder name="Citations" task="T-024" />} />
        <Route path="sites" element={<Placeholder name="Site actions" task="T-024" />} />
        <Route path="compare" element={<Placeholder name="Compare months" task="T-025" />} />
        <Route path="competitors" element={<Placeholder name="Competitors" task="T-026" />} />
        <Route path="ask" element={<Ask />} />
        <Route path="run" element={<RunSurvey />} />
        <Route path="questions" element={<Questions />} />
        <Route path="reports" element={<Placeholder name="Reports" task="T-027" />} />
        <Route path="settings" element={<Settings />} />
      </Route>
    </Routes>
  )
}
