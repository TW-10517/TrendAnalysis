import { BrowserRouter, Route, Routes } from "react-router-dom"
import { Layout } from "./components/Layout"
import { Placeholder } from "./pages/Placeholder"

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Placeholder name="Overview" task="T-019" />} />
          <Route path="heatmap" element={<Placeholder name="Heatmap" task="T-023" />} />
          <Route path="responses" element={<Placeholder name="Responses" task="T-022" />} />
          <Route path="citations" element={<Placeholder name="Citations" task="T-024" />} />
          <Route path="sites" element={<Placeholder name="Site actions" task="T-024" />} />
          <Route path="compare" element={<Placeholder name="Compare months" task="T-025" />} />
          <Route path="competitors" element={<Placeholder name="Competitors" task="T-026" />} />
          <Route path="run" element={<Placeholder name="Run survey" task="T-020" />} />
          <Route path="questions" element={<Placeholder name="Questions" task="T-021" />} />
          <Route path="reports" element={<Placeholder name="Reports" task="T-027" />} />
          <Route path="settings" element={<Placeholder name="Settings" task="T-028" />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
