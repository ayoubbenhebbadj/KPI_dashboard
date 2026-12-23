import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { FileSpreadsheet, Pencil, Plus, Trash2, Upload } from 'lucide-react'
import { useApp } from '../hooks/AppContext.jsx'
import { api } from '../services/api.js'
import { ConfirmDialog, EmptyState, ErrorBanner, Modal } from '../components/ui.jsx'
import { formatDateTimeFr, formatNumberFr } from '../utils/format.js'

export default function LibraryPage() {
  const { dashboards, reload, error: loadError } = useApp()
  const navigate = useNavigate()
  const [renaming, setRenaming] = useState(null)
  const [deleting, setDeleting] = useState(null)
  const [error, setError] = useState(null)

  const doRename = async () => {
    try { await api.rename(renaming.id, renaming.name); setRenaming(null); await reload() } catch (e) { setError(e.message) }
  }
  const doDelete = async () => {
    try { await api.remove(deleting.id); setDeleting(null); await reload() } catch (e) { setError(e.message); setDeleting(null) }
  }

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Bibliothèque</h1>
          <p className="text-sm text-slate-500">Chaque fichier Excel possède son propre tableau de bord, indépendant des autres.</p>
        </div>
        <button className="btn-primary" onClick={() => navigate('/nouveau')}><Plus className="h-4 w-4" /> Nouveau fichier</button>
      </div>

      <ErrorBanner message={error || loadError} onClose={() => setError(null)} />

      {dashboards.length === 0 ? (
        <EmptyState icon={FileSpreadsheet} title="Aucun tableau de bord"
                    action={<Link to="/nouveau" className="btn-primary"><Upload className="h-4 w-4" /> Téléverser un fichier Excel</Link>}>
          Téléversez un fichier Excel (.xlsx ou .xls) pour générer automatiquement des indicateurs et des graphiques interactifs.
        </EmptyState>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {dashboards.map((d) => {
            const cur = d.versions.find((v) => v.is_current)
            return (
              <div key={d.id} className="card fade-in flex flex-col p-5 transition-shadow hover:shadow-md">
                <Link to={`/tableaux/${d.id}`} className="flex-1">
                  <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-lg bg-brand-50 text-brand-600"><FileSpreadsheet className="h-5 w-5" /></div>
                  <h2 className="truncate text-base font-semibold" title={d.name}>{d.name}</h2>
                  <p className="truncate text-xs text-slate-500" title={d.file_name}>{d.file_name}</p>
                  {cur && <p className="mt-2 text-xs text-slate-500">{formatNumberFr(cur.n_rows, 0)} lignes · {formatNumberFr(cur.n_columns, 0)} colonnes · {d.versions.length} version{d.versions.length > 1 ? 's' : ''}</p>}
                  <p className="mt-1 text-xs text-slate-400">Dernière mise à jour : {formatDateTimeFr(d.updated_at)}</p>
                </Link>
                <div className="mt-4 flex gap-2 border-t border-slate-100 pt-3">
                  <Link to={`/tableaux/${d.id}`} className="btn-ghost flex-1">Ouvrir</Link>
                  <button className="btn-ghost px-2.5" aria-label={`Renommer ${d.name}`} onClick={() => setRenaming({ id: d.id, name: d.name })}><Pencil className="h-4 w-4" /></button>
                  <button className="btn-ghost px-2.5 text-red-600" aria-label={`Supprimer ${d.name}`} onClick={() => setDeleting(d)}><Trash2 className="h-4 w-4" /></button>
                </div>
              </div>
            )
          })}
        </div>
      )}

      {renaming && (
        <Modal title="Renommer le tableau de bord" onClose={() => setRenaming(null)}
               footer={<><button className="btn-ghost" onClick={() => setRenaming(null)}>Annuler</button>
                 <button className="btn-primary" disabled={!renaming.name.trim()} onClick={doRename}>Enregistrer</button></>}>
          <input className="input" autoFocus value={renaming.name} maxLength={200}
                 onChange={(e) => setRenaming({ ...renaming, name: e.target.value })}
                 onKeyDown={(e) => e.key === 'Enter' && renaming.name.trim() && doRename()} />
        </Modal>
      )}
      {deleting && (
        <ConfirmDialog danger title="Supprimer le tableau de bord" confirmLabel="Supprimer"
                       message={`« ${deleting.name} » et toutes ses versions de fichier seront supprimés définitivement.`}
                       onConfirm={doDelete} onCancel={() => setDeleting(null)} />
      )}
    </div>
  )
}
