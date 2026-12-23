import { useMemo, useState } from 'react'
import { Modal, Field, ErrorBanner } from './ui.jsx'
import { api } from '../services/api.js'

/** Ajout / modification d'une carte KPI : colonne source, agrégation, formule, format d'affichage. */
export default function KpiEditor({ dashboardId, initial, columns, meta, onSave, onClose }) {
  const [k, setK] = useState(initial)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const [formulaOk, setFormulaOk] = useState(null)
  const col = columns.find((c) => c.name === k.column)

  const aggOptions = useMemo(() => {
    const fromColumn = (col?.allowed_aggregations || []).filter((a) => a !== 'count')
    return ['count', ...fromColumn, 'formula']
  }, [col])

  const setColumn = (name) => {
    if (!name) return setK({ ...k, column: null, aggregation: k.aggregation === 'formula' ? 'formula' : 'count' })
    const c = columns.find((x) => x.name === name)
    const allowed = c?.allowed_aggregations || []
    setK({ ...k, column: name, aggregation: allowed.includes(k.aggregation) && k.aggregation !== 'count' ? k.aggregation : (allowed.includes('sum') ? 'sum' : 'distinct') })
  }
  const setAgg = (a) => setK({ ...k, aggregation: a, ...(a === 'count' || a === 'formula' ? { column: null } : {}) })
  const needsColumn = k.aggregation !== 'count' && k.aggregation !== 'formula'
  const fmt = k.format || {}
  const setFmt = (patch) => setK({ ...k, format: { ...fmt, ...patch } })

  const checkFormula = async () => {
    setBusy(true); setError(null)
    try { const r = await api.validateFormula(dashboardId, k.formula || ''); setFormulaOk(r.colonnes) } catch (e) { setError(e.message); setFormulaOk(null) } finally { setBusy(false) }
  }
  const save = async () => {
    setError(null)
    if (!k.title.trim()) return setError('Donnez un titre à la carte.')
    if (needsColumn && !k.column) return setError('Choisissez une colonne source.')
    if (k.aggregation === 'formula') {
      setBusy(true)
      try { await api.validateFormula(dashboardId, k.formula || '') } catch (e) { setBusy(false); return setError(e.message) }
      setBusy(false)
    }
    onSave({ ...k, title: k.title.trim(), formula: k.aggregation === 'formula' ? k.formula : null })
  }

  return (
    <Modal title={initial.__new ? 'Ajouter un indicateur' : 'Modifier l\'indicateur'} onClose={onClose}
           footer={<><button className="btn-ghost" onClick={onClose}>Annuler</button><button className="btn-primary" disabled={busy} onClick={save}>Enregistrer</button></>}>
      <div className="space-y-4">
        <ErrorBanner message={error} />
        <Field label="Titre"><input className="input" value={k.title} maxLength={120} onChange={(e) => setK({ ...k, title: e.target.value })} /></Field>
        {k.aggregation !== 'formula' && (
          <Field label="Colonne source" hint="Choisissez d'abord la colonne : seuls les calculs applicables à son type sont proposés.">
            <select className="input" value={k.column || ''} onChange={(e) => setColumn(e.target.value)}>
              <option value="">Aucune (nombre de lignes)</option>
              {columns.filter((c) => c.kind !== 'empty').map((c) => <option key={c.name} value={c.name}>{c.name} ({c.kind_label})</option>)}
            </select>
          </Field>
        )}
        <Field label="Calcul">
          <select className="input" value={k.aggregation} onChange={(e) => setAgg(e.target.value)}>
            {aggOptions.map((a) => <option key={a} value={a}>{meta.aggregations[a]}</option>)}
          </select>
        </Field>
        {k.aggregation === 'formula' && (
          <div className="space-y-2">
            <Field label="Formule" hint="Colonnes entre crochets. Fonctions : SOMME, MOYENNE, MEDIANE, MIN, MAX, NB(), NBVALEURS, NBDISTINCT, NBVIDES.">
              <textarea className="input font-mono" rows={3} value={k.formula || ''} placeholder="SOMME([Prix] * [Quantité]) / NBDISTINCT([Produit])"
                        onChange={(e) => { setK({ ...k, formula: e.target.value }); setFormulaOk(null) }} />
            </Field>
            <button className="btn-ghost" disabled={busy || !k.formula} onClick={checkFormula}>Vérifier la formule</button>
            {formulaOk && <p className="text-xs text-emerald-700">Formule valide{formulaOk.length ? ` — colonnes utilisées : ${formulaOk.join(', ')}` : ''}.</p>}
          </div>
        )}
        <div className="grid grid-cols-3 gap-3">
          <Field label="Décimales">
            <select className="input" value={fmt.decimals ?? ''} onChange={(e) => setFmt({ decimals: e.target.value === '' ? null : Number(e.target.value) })}>
              <option value="">Auto</option>{[0, 1, 2, 3, 4].map((n) => <option key={n} value={n}>{n}</option>)}
            </select>
          </Field>
          <Field label="Préfixe"><input className="input" maxLength={10} value={fmt.prefix || ''} onChange={(e) => setFmt({ prefix: e.target.value })} /></Field>
          <Field label="Unité / suffixe"><input className="input" maxLength={10} placeholder="DA, kg…" value={fmt.suffix || ''} onChange={(e) => setFmt({ suffix: e.target.value })} /></Field>
        </div>
      </div>
    </Modal>
  )
}
