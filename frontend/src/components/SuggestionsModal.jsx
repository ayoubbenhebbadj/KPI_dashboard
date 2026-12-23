import { useEffect, useState } from 'react'
import { Plus } from 'lucide-react'
import { api } from '../services/api.js'
import { ErrorBanner, Modal, Spinner } from './ui.jsx'

/** Propositions automatiques (fondées sur les types de colonnes) non encore présentes dans le tableau de bord. */
export default function SuggestionsModal({ dashboardId, config, meta, onAddKpi, onAddChart, onClose }) {
  const [s, setS] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => { api.suggestions(dashboardId).then(setS).catch((e) => setError(e.message)) }, [dashboardId])

  const have = new Set([...config.kpis.map((k) => k.title), ...config.charts.map((c) => c.title)])
  const kpis = (s?.kpis || []).filter((k) => !have.has(k.title))
  const charts = (s?.charts || []).filter((c) => !have.has(c.title))
  const Row = ({ title, sub, onAdd }) => (
    <li className="flex items-center gap-3 py-2">
      <div className="min-w-0 flex-1"><p className="truncate text-sm">{title}</p><p className="text-xs text-slate-400">{sub}</p></div>
      <button className="btn-ghost px-2.5 py-1" onClick={onAdd}><Plus className="h-4 w-4" /> Ajouter</button>
    </li>
  )
  return (
    <Modal wide title="Suggestions" onClose={onClose}>
      <ErrorBanner message={error} />
      {!s && !error && <Spinner />}
      {s && (
        <div className="space-y-5">
          <section>
            <h3 className="mb-1 text-sm font-semibold">Indicateurs</h3>
            {kpis.length === 0 ? <p className="text-sm text-slate-400">Toutes les suggestions sont déjà ajoutées.</p> :
              <ul className="divide-y divide-slate-100">{kpis.map((k) => <Row key={k.id} title={k.title} sub={meta.aggregations[k.aggregation]} onAdd={() => onAddKpi(k)} />)}</ul>}
          </section>
          <section>
            <h3 className="mb-1 text-sm font-semibold">Graphiques</h3>
            {charts.length === 0 ? <p className="text-sm text-slate-400">Toutes les suggestions sont déjà ajoutées.</p> :
              <ul className="divide-y divide-slate-100">{charts.map((c) => <Row key={c.id} title={c.title} sub={meta.chart_types[c.type]} onAdd={() => onAddChart(c)} />)}</ul>}
          </section>
        </div>
      )}
    </Modal>
  )
}
