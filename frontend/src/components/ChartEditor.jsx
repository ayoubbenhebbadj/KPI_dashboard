import { useState } from 'react'
import { Modal, Field, ErrorBanner } from './ui.jsx'

// Aide d'interface : les secteurs/anneaux ne représentent que des totaux. Le backend reste l'autorité
// (il refuse toute autre combinaison avec un message explicite).
const PIE_AGGS = ['sum', 'count', 'count_values', 'missing']
const GROUPED = ['bar', 'line', 'area', 'pie', 'donut']

export default function ChartEditor({ initial, columns, meta, onSave, onClose }) {
  const [c, setC] = useState(initial)
  const [error, setError] = useState(null)
  const usable = columns.filter((x) => x.kind !== 'empty')
  const numeric = usable.filter((x) => x.kind === 'numeric')
  const byName = (n) => columns.find((x) => x.name === n)
  const isGrouped = GROUPED.includes(c.type)
  const xCol = byName(c.x)
  const yCol = byName(c.y)

  const xOptions = c.type === 'histogram' || c.type === 'scatter' ? numeric : usable
  let aggOptions = ['count', ...((yCol?.allowed_aggregations || ['sum', 'mean', 'median', 'min', 'max', 'distinct']).filter((a) => a !== 'count'))]
  if (c.type === 'pie' || c.type === 'donut') aggOptions = aggOptions.filter((a) => PIE_AGGS.includes(a))
  const set = (patch) => setC({ ...c, ...patch })

  const changeType = (type) => {
    const next = { ...c, type }
    if (type === 'histogram' || type === 'scatter') {
      if (!byName(next.x) || byName(next.x).kind !== 'numeric') next.x = numeric[0]?.name || null
      if (type === 'scatter' && (!byName(next.y) || byName(next.y).kind !== 'numeric')) next.y = numeric.find((n) => n.name !== next.x)?.name || null
    }
    if ((type === 'pie' || type === 'donut') && !PIE_AGGS.includes(next.aggregation)) next.aggregation = 'count'
    setC(next)
  }

  const save = () => {
    setError(null)
    if (!c.title.trim()) return setError('Donnez un titre au graphique.')
    if (c.type !== 'table' && !c.x) return setError('Choisissez la colonne de l\'axe X.')
    if (c.type === 'scatter' && !c.y) return setError('Un nuage de points nécessite deux colonnes numériques.')
    if (isGrouped && c.aggregation !== 'count' && !c.y) return setError('Choisissez la colonne de valeurs (axe Y) ou le calcul « Nombre de lignes ».')
    onSave({ ...c, title: c.title.trim() })
  }

  return (
    <Modal wide title={initial.__new ? 'Ajouter un graphique' : 'Modifier le graphique'} onClose={onClose}
           footer={<><button className="btn-ghost" onClick={onClose}>Annuler</button><button className="btn-primary" onClick={save}>Enregistrer</button></>}>
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="sm:col-span-2"><ErrorBanner message={error} /></div>
        <Field label="Type de graphique">
          <select className="input" value={c.type} onChange={(e) => changeType(e.target.value)}>
            {Object.entries(meta.chart_types).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </Field>
        <Field label="Titre"><input className="input" value={c.title} maxLength={150} onChange={(e) => set({ title: e.target.value })} /></Field>

        {c.type !== 'table' && (
          <Field label={isGrouped ? 'Axe X (regroupement)' : c.type === 'histogram' ? 'Colonne numérique' : 'Axe X'}>
            <select className="input" value={c.x || ''} onChange={(e) => set({ x: e.target.value, granularity: byName(e.target.value)?.kind === 'date' ? (c.granularity || 'mois') : null })}>
              <option value="">Choisir…</option>
              {xOptions.map((x) => <option key={x.name} value={x.name}>{x.name} ({x.kind_label})</option>)}
            </select>
          </Field>
        )}
        {isGrouped && xCol?.kind === 'date' && (
          <Field label="Regrouper par">
            <select className="input" value={c.granularity || 'mois'} onChange={(e) => set({ granularity: e.target.value })}>
              {Object.entries(meta.granularities).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </Field>
        )}
        {isGrouped && (
          <>
            <Field label="Calcul">
              <select className="input" value={c.aggregation} onChange={(e) => set({ aggregation: e.target.value })}>
                {aggOptions.map((a) => <option key={a} value={a}>{meta.aggregations[a]}</option>)}
              </select>
            </Field>
            {c.aggregation !== 'count' && (
              <Field label="Axe Y (valeurs)">
                <select className="input" value={c.y || ''} onChange={(e) => set({ y: e.target.value })}>
                  <option value="">Choisir…</option>
                  {usable.map((x) => <option key={x.name} value={x.name}>{x.name} ({x.kind_label})</option>)}
                </select>
              </Field>
            )}
            <Field label="Nombre maximum de groupes" hint="Vide = tous les groupes.">
              <input type="number" min={1} max={500} className="input" value={c.top_n ?? ''} onChange={(e) => set({ top_n: e.target.value ? Number(e.target.value) : null })} />
            </Field>
            {xCol?.kind !== 'date' && (
              <Field label="Tri">
                <select className="input" value={c.sort} onChange={(e) => set({ sort: e.target.value })}>
                  <option value="value_desc">Valeur décroissante</option><option value="value_asc">Valeur croissante</option><option value="label">Ordre alphabétique</option>
                </select>
              </Field>
            )}
          </>
        )}
        {c.type === 'scatter' && (
          <Field label="Axe Y">
            <select className="input" value={c.y || ''} onChange={(e) => set({ y: e.target.value })}>
              <option value="">Choisir…</option>{numeric.map((x) => <option key={x.name} value={x.name}>{x.name}</option>)}
            </select>
          </Field>
        )}
        {c.type === 'histogram' && (
          <Field label="Nombre d'intervalles"><input type="number" min={2} max={100} className="input" value={c.bins} onChange={(e) => set({ bins: Math.min(100, Math.max(2, Number(e.target.value) || 20)) })} /></Field>
        )}
        {c.type === 'table' && (
          <div className="sm:col-span-2">
            <span className="label">Colonnes affichées (aucune = toutes)</span>
            <div className="grid max-h-48 gap-1 overflow-y-auto rounded-lg border border-slate-200 p-2 sm:grid-cols-2">
              {usable.map((x) => (
                <label key={x.name} className="flex items-center gap-2 text-sm">
                  <input type="checkbox" checked={(c.table_columns || []).includes(x.name)}
                         onChange={(e) => { const cur = c.table_columns || []; set({ table_columns: e.target.checked ? [...cur, x.name] : cur.filter((n) => n !== x.name) }) }} />
                  {x.name}
                </label>
              ))}
            </div>
          </div>
        )}
      </div>
    </Modal>
  )
}
