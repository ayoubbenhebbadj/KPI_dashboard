import { useCallback, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { FileSpreadsheet, Upload } from 'lucide-react'
import { api } from '../services/api.js'
import { useApp } from '../hooks/AppContext.jsx'
import { ErrorBanner, Field, Spinner } from '../components/ui.jsx'
import QualityPanel from '../components/QualityPanel.jsx'
import DataTable from '../components/DataTable.jsx'

/** Étape 1 : choisir le fichier. Étape 2 : vérifier l'analyse et l'aperçu AVANT de générer le tableau de bord. */
export default function UploadPage() {
  const navigate = useNavigate()
  const { reload } = useApp()
  const inputRef = useRef(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [drag, setDrag] = useState(false)
  const [state, setState] = useState(null)     // { staging_id, original_filename, report, preview }
  const [name, setName] = useState('')
  const [headerRow, setHeaderRow] = useState('auto')

  const onFile = useCallback(async (file) => {
    if (!file) return
    setBusy(true); setError(null)
    try {
      const res = await api.upload(file)
      setState(res); setHeaderRow('auto')
      setName(res.original_filename.replace(/\.[^.]+$/, ''))
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }, [])

  const reanalyse = async (sheet, header) => {
    setBusy(true); setError(null)
    try {
      const res = await api.reanalyse(state.staging_id, { sheet, header_row: header === 'auto' ? null : Number(header) - 1 })
      setState(res)
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }

  const generate = async () => {
    setBusy(true); setError(null)
    try {
      const m = state.report.meta
      const d = await api.create({
        staging_id: state.staging_id, name: name.trim() || null, sheet: m.sheet,
        header_row: headerRow === 'auto' ? null : Number(headerRow) - 1,
      })
      await reload()
      navigate(`/tableaux/${d.id}`)
    } catch (e) { setError(e.message); setBusy(false) }
  }

  if (!state) {
    return (
      <div className="mx-auto max-w-2xl">
        <h1 className="mb-1 text-2xl font-semibold">Nouveau fichier</h1>
        <p className="mb-6 text-sm text-slate-500">Le fichier est analysé et vous pourrez vérifier les données avant de créer le tableau de bord.</p>
        <ErrorBanner message={error} onClose={() => setError(null)} />
        <div
          onDragOver={(e) => { e.preventDefault(); setDrag(true) }} onDragLeave={() => setDrag(false)}
          onDrop={(e) => { e.preventDefault(); setDrag(false); onFile(e.dataTransfer.files?.[0]) }}
          onClick={() => inputRef.current?.click()} role="button" tabIndex={0}
          onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && inputRef.current?.click()}
          className={`card flex cursor-pointer flex-col items-center gap-3 border-2 border-dashed px-6 py-16 text-center transition-colors ${drag ? 'border-brand-500 bg-brand-50' : 'border-slate-300 hover:border-brand-500'}`}>
          {busy ? <Spinner label="Analyse du fichier en cours…" /> : (
            <>
              <Upload className="h-10 w-10 text-slate-300" />
              <p className="font-medium">Glissez votre fichier Excel ici ou cliquez pour le choisir</p>
              <p className="text-xs text-slate-400">Formats acceptés : .xlsx, .xlsm, .xls</p>
            </>
          )}
          <input ref={inputRef} type="file" accept=".xlsx,.xlsm,.xls" className="hidden"
                 onChange={(e) => { onFile(e.target.files?.[0]); e.target.value = '' }} />
        </div>
      </div>
    )
  }

  const { report, preview } = state
  const kinds = Object.fromEntries(report.columns.map((c) => [c.name, c.kind]))
  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Vérification des données</h1>
          <p className="flex items-center gap-1 text-sm text-slate-500"><FileSpreadsheet className="h-4 w-4" /> {state.original_filename}</p>
        </div>
        <div className="flex gap-2">
          <button className="btn-ghost" onClick={() => setState(null)} disabled={busy}>Changer de fichier</button>
          <button className="btn-primary" onClick={generate} disabled={busy}>{busy ? 'Génération…' : 'Générer le tableau de bord'}</button>
        </div>
      </div>
      <ErrorBanner message={error} onClose={() => setError(null)} />

      <div className="card grid gap-4 p-5 sm:grid-cols-3">
        <Field label="Nom du tableau de bord"><input className="input" value={name} maxLength={200} onChange={(e) => setName(e.target.value)} /></Field>
        <Field label="Feuille à utiliser">
          <select className="input" value={report.meta.sheet} disabled={busy || report.meta.sheets.length < 2}
                  onChange={(e) => { setHeaderRow('auto'); reanalyse(e.target.value, 'auto') }}>
            {report.meta.sheets.map((s) => <option key={s}>{s}</option>)}
          </select>
        </Field>
        <Field label="Ligne des en-têtes" hint={headerRow === 'auto' ? `Détectée : ligne ${report.meta.header_row + 1}` : undefined}>
          <select className="input" value={headerRow} disabled={busy}
                  onChange={(e) => { setHeaderRow(e.target.value); reanalyse(report.meta.sheet, e.target.value) }}>
            <option value="auto">Automatique</option>
            {Array.from({ length: 20 }, (_, i) => <option key={i + 1} value={i + 1}>Ligne {i + 1}</option>)}
          </select>
        </Field>
      </div>

      <div className="card p-5"><QualityPanel report={report} /></div>

      <div className="card p-5">
        <h3 className="mb-1 text-sm font-semibold">Aperçu des données nettoyées</h3>
        <p className="mb-3 text-xs text-slate-500">Les {preview.rows.length} premières lignes sur {report.meta.n_rows}.</p>
        <DataTable columns={preview.columns} rows={preview.rows} kinds={kinds} />
      </div>
    </div>
  )
}
