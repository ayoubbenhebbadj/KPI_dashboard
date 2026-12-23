import { lazy, Suspense, useMemo } from 'react'
import { buildFigure, isEmptyChart } from '../utils/figures.js'
import { useApp } from '../hooks/AppContext.jsx'
import { Spinner } from './ui.jsx'

const Plot = lazy(() => import('./PlotlyLib.jsx'))   // Plotly est volumineux : chargé à la demande

export default function PlotlyChart({ chart, height = 300 }) {
  const { meta } = useApp()
  const fig = useMemo(() => buildFigure(chart, meta), [chart, meta])
  if (isEmptyChart(chart)) {
    return <div className="flex items-center justify-center text-sm text-slate-400" style={{ height }}>Aucune donnée pour les filtres actuels.</div>
  }
  return (
    <Suspense fallback={<Spinner />}>
      <Plot data={fig.data} layout={{ ...fig.layout, autosize: true }} useResizeHandler
            style={{ width: '100%', height }} config={{ displaylogo: false, responsive: true,
              modeBarButtonsToRemove: ['lasso2d', 'select2d', 'autoScale2d'] }} />
    </Suspense>
  )
}
