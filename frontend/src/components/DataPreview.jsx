import { useEffect, useState } from 'react'
import { api } from '../services/api.js'
import DataTable from './DataTable.jsx'
import { ErrorBanner, Spinner } from './ui.jsx'

/** Données nettoyées (toutes les lignes, non filtrées), paginées et triables par le backend. */
export default function DataPreview({ dashboardId, versionKey, kinds }) {
  const [q, setQ] = useState({ offset: 0, sortBy: null, descending: false })
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => { setQ({ offset: 0, sortBy: null, descending: false }) }, [versionKey])
  useEffect(() => {
    let alive = true
    api.preview(dashboardId, { offset: q.offset, limit: 50, sortBy: q.sortBy, descending: q.descending })
      .then((d) => alive && (setData(d), setError(null))).catch((e) => alive && setError(e.message))
    return () => { alive = false }
  }, [dashboardId, versionKey, q])
  if (error) return <ErrorBanner message={error} />
  if (!data) return <Spinner />
  return (
    <div className="card p-4">
      <p className="mb-3 text-xs text-slate-500">Données nettoyées de la version affichée (sans filtres). Le fichier d'origine n'est pas modifié.</p>
      <DataTable columns={data.columns} rows={data.rows} kinds={kinds} maxHeight="65vh"
                 sortBy={q.sortBy} descending={q.descending}
                 onSort={(c) => setQ((p) => ({ offset: 0, sortBy: c, descending: p.sortBy === c ? !p.descending : false }))}
                 total={data.total_rows} offset={q.offset} limit={data.limit} onPage={(offset) => setQ((p) => ({ ...p, offset }))} />
    </div>
  )
}
