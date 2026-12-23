import { useRef, useState } from 'react'
import { Check, Trash2, Upload } from 'lucide-react'
import { api } from '../services/api.js'
import { Badge, ConfirmDialog, ErrorBanner, Modal } from './ui.jsx'
import { formatDateTimeFr, formatNumberFr } from '../utils/format.js'

/** Versions du fichier : remplacer les données (la configuration est conservée) ou garder l'historique. */
export default function VersionsPanel({ dashboard, onChanged, onClose }) {
  const inputRef = useRef(null)
  const [mode, setMode] = useState(dashboard.update_mode || 'replace')
  const [keepPrevious, setKeepPrevious] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [deleting, setDeleting] = useState(null)

  const run = async (fn) => {
    setBusy(true); setError(null)
    try { const res = await fn(); await onChanged(res?.config_issues || []) } catch (e) { setError(e.message) } finally { setBusy(false) }
  }

  return (
    <Modal wide title="Versions du fichier" onClose={onClose}>
      <ErrorBanner message={error} />
      <div className="mb-5 overflow-hidden rounded-lg border border-slate-200">
        {[...dashboard.versions].reverse().map((v) => (
          <div key={v.id} className="flex items-center gap-3 border-b border-slate-100 px-4 py-3 last:border-0">
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2"><span className="truncate text-sm font-medium">{v.original_filename}</span>{v.is_current && <Badge tone="green">Version affichée</Badge>}</div>
              <p className="text-xs text-slate-500">Ajoutée le {formatDateTimeFr(v.uploaded_at)} · {formatNumberFr(v.n_rows, 0)} lignes · feuille « {v.sheet_name} »</p>
            </div>
            {!v.is_current && <button className="btn-ghost" disabled={busy} onClick={() => run(() => api.setCurrentVersion(dashboard.id, v.id))}><Check className="h-4 w-4" /> Utiliser</button>}
            {dashboard.versions.length > 1 && <button className="btn-ghost px-2.5 text-red-600" aria-label="Supprimer cette version" disabled={busy} onClick={() => setDeleting(v)}><Trash2 className="h-4 w-4" /></button>}
          </div>
        ))}
      </div>

      <div className="space-y-3 rounded-lg bg-slate-50 p-4">
        <h3 className="text-sm font-semibold">Mettre à jour avec un nouveau fichier</h3>
        <label className="flex items-start gap-2 text-sm">
          <input type="radio" className="mt-1" checked={mode === 'replace'} onChange={() => setMode('replace')} />
          <span><b>Remplacer et actualiser</b> — le tableau de bord affiche les nouvelles données, sa configuration est conservée.</span>
        </label>
        {mode === 'replace' && (
          <label className="ml-6 flex items-center gap-2 text-sm text-slate-600">
            <input type="checkbox" checked={keepPrevious} onChange={(e) => setKeepPrevious(e.target.checked)} /> Conserver l'ancienne version
          </label>
        )}
        <label className="flex items-start gap-2 text-sm">
          <input type="radio" className="mt-1" checked={mode === 'history'} onChange={() => setMode('history')} />
          <span><b>Conserver l'historique</b> — toutes les versions sont gardées et vous pouvez passer de l'une à l'autre.</span>
        </label>
        <button className="btn-primary" disabled={busy} onClick={() => inputRef.current?.click()}><Upload className="h-4 w-4" /> {busy ? 'Envoi…' : 'Choisir le nouveau fichier'}</button>
        <input ref={inputRef} type="file" accept=".xlsx,.xlsm,.xls" className="hidden"
               onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ''; if (f) run(() => api.addVersion(dashboard.id, f, { mode, keepPrevious })) }} />
      </div>

      {deleting && <ConfirmDialog danger title="Supprimer cette version" confirmLabel="Supprimer"
        message={`La version « ${deleting.original_filename} » du ${formatDateTimeFr(deleting.uploaded_at)} sera supprimée définitivement.`}
        onCancel={() => setDeleting(null)}
        onConfirm={() => { const v = deleting; setDeleting(null); run(() => api.deleteVersion(dashboard.id, v.id)) }} />}
    </Modal>
  )
}
