import { useOutletContext } from "react-router-dom"
import type { FilterState } from "../components/FilterBar"

export type LayoutContext = { filters: FilterState }

export function useFilters(): FilterState {
  return useOutletContext<LayoutContext>().filters
}
