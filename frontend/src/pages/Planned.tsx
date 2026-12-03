import { Notice } from '../components/Cards'
import { FilterBar } from '../components/FilterBar'
import { PageHeader } from '../components/PageHeader'

/** Screen whose content arrives in a later task; keeps navigation and filters working meanwhile. */
export function Planned({ title, task, filters = true }: { title: string; task: string; filters?: boolean }) {
  return (
    <>
      <PageHeader title={title} />
      {filters && <FilterBar />}
      <Notice>This screen is being built ({task}). Navigation and filters already work, and the filters stay in the address so you can bookmark a view.</Notice>
    </>
  )
}
