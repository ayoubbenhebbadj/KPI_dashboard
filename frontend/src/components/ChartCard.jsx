import { useEffect, useRef, useState } from 'react'
import { AlertTriangle } from 'lucide-react'
import PlotlyChart from './PlotlyChart.jsx'
import DataTable from './DataTable.jsx'
import EditControls from './EditControls.jsx'

export default function ChartCard({ spec, chart, kinds, editing, w, onWidth, onEdit, onDelete, fetchTable }) {
  const isTable = spec.type === 'table'
  const [page, setPage] = useState({ offset: 0, sortBy: spec.sort_by || null, descending: !!spec.descending })
  const [pageData, setPageData] = useState(null)
  const [pageError, setPageError] = useState(null)
  const first = useRef(true)

  // Nouvelles données (filtres modifiés...) : on revient à la première page.
  useEffect(() => { setPage({ offset: 0, sortBy: spec.sort_by || null, descending: !!spec.descending }); setPageData(null); setPageError(null); first.current = true }, [chart, spec.sort_by, spec.descending])

  useEffect(() => {
    if (!isTable || first.current) { first.current = false; return }
    let alive = true
    fetchTable({ ...spec, offset: page.offset, sort_by: page.sortBy, descending: page.descending })
      .then((c) => { if (alive) { setPageData(c); setPageError(null) } })
      .catch((e) => alive && setPageError(e.message))
    return () => { alive = false }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page])

  const shown = isTable ? (pageData || chart) : chart
  const onSort = (c) => setPage((p) => ({ offset: 0, sortBy: c, descending: p.sortBy === c ? !p.descending : false }))

  return (
    <div className="card flex h-full flex-col p-4">
      <div className="mb-2 flex items-start justify-between gap-2">
        <h3 className="text-sm font-semibold text-slate-700">{spec.title}</h3>
        {editing && <EditControls widths={[4, 6, 8, 12]} w={w} onWidth={onWidth} onEdit={onEdit} onDelete={onDelete} />}
      </div>
      {!chart ? <div className="h-64 animate-pulse rounded bg-slate-100" /> : chart.error ? (
        <p className="flex items-start gap-2 rounded-lg bg-red-50 p-3 text-sm text-red-700"><AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />{chart.error}</p>
      ) : isTable ? (
        <>
          {pageError && <p className="mb-2 text-xs text-red-600">{pageError}</p>}
          <DataTable columns={shown.columns} rows={shown.rows} kinds={kinds} maxHeight="22rem"
                     sortBy={page.sortBy} descending={page.descending} onSort={onSort}
                     total={shown.total_rows} offset={page.offset} limit={shown.limit}
                     onPage={(offset) => setPage((p) => ({ ...p, offset }))} />
        </>
      ) : (
        <>
          <PlotlyChart chart={chart} />
          {chart.truncated && <p className="mt-1 text-xs text-slate-400">Affichage limité aux {chart.groups.filter((g) => g.key !== null && g.key !== '__autres__').length} premiers sur {chart.n_groups_total} groupes.</p>}
          {chart.sampled && <p className="mt-1 text-xs text-amber-600">Échantillon de 2 000 points affiché sur {chart.n_points_total.toLocaleString('fr-FR')}.</p>}
        </>
      )}
    </div>
  )
}
