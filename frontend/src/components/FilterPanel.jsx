import { useEffect, useState } from 'react'
import { ChevronDown, ChevronRight, Plus, RotateCcw, X } from 'lucide-react'
import { api } from '../services/api.js'
import { formatDateFr, formatNumberFr } from '../utils/format.js'

/** Type de filtre proposé selon le type de colonne détecté par le backend. */
export function defaultFilterKind(col) {
  if (col.kind === 'numeric') return col.low_cardinality ? 'values' : 'range'
  if (col.kind === 'date') return 'date_range'
  if (col.kind === 'text') return 'text'
  return 'values'
}

export const isActive = (f) =>
  (f.kind === 'values' && f.values.length > 0) || (f.kind === 'range' && (f.min != null || f.max != null)) ||
  (f.kind === 'date_range' && (f.start || f.end)) || (f.kind === 'text' && (f.text || '').trim() !== '')

function summary(f) {
  if (!isActive(f)) return 'Aucun filtre'
  if (f.kind === 'values') return f.values.length === 1 ? String(f.values[0]) : `${f.values.length} valeurs`
  if (f.kind === 'range') return `${f.min != null ? formatNumberFr(f.min, 0) : '…'} → ${f.max != null ? formatNumberFr(f.max, 0) : '…'}`
  if (f.kind === 'date_range') return `${f.start ? formatDateFr(f.start) : '…'} → ${f.end ? formatDateFr(f.end) : '…'}`
  return `« ${f.text} »`
}

function ValuesControl({ dashboardId, filter, onChange }) {
  const [domain, setDomain] = useState(null)
  const [search, setSearch] = useState('')
  const [err, setErr] = useState(null)
  useEffect(() => {
    let alive = true
    const t = setTimeout(() => api.domain(dashboardId, filter.column, search || undefined)
      .then((d) => alive && setDomain(d)).catch((e) => alive && setErr(e.message)), search ? 250 : 0)
    return () => { alive = false; clearTimeout(t) }
  }, [dashboardId, filter.column, search])

  const toggle = (v) => {
    const has = filter.values.some((x) => String(x) === String(v))
    onChange({ ...filter, values: has ? filter.values.filter((x) => String(x) !== String(v)) : [...filter.values, v] })
  }
  if (err) return <p className="text-xs text-red-600">{err}</p>
  if (!domain) return <p className="text-xs text-slate-400">Chargement…</p>
  return (
    <div className="space-y-2">
      {(domain.n_distinct > 8 || search) && <input className="input py-1.5" placeholder="Rechercher…" value={search} onChange={(e) => setSearch(e.target.value)} />}
      <div className="max-h-48 space-y-0.5 overflow-y-auto pr-1">
        {domain.values.map((v) => (
          <label key={String(v.value)} className="flex cursor-pointer items-center gap-2 rounded px-1 py-0.5 text-sm hover:bg-slate-50">
            <input type="checkbox" className="rounded border-slate-300" checked={filter.values.some((x) => String(x) === String(v.value))} onChange={() => toggle(v.value)} />
            <span className="flex-1 truncate" title={String(v.value)}>{typeof v.value === 'number' ? formatNumberFr(v.value, Number.isInteger(v.value) ? 0 : 2) : v.value}</span>
            <span className="text-xs tabular-nums text-slate-400">{formatNumberFr(v.count, 0)}</span>
          </label>
        ))}
        {domain.values.length === 0 && <p className="text-xs text-slate-400">Aucune valeur.</p>}
      </div>
      {domain.truncated && <p className="text-xs text-slate-400">Liste tronquée : affinez la recherche.</p>}
      {filter.values.length > 0 && <button className="text-xs text-brand-600 hover:underline" onClick={() => onChange({ ...filter, values: [] })}>Tout désélectionner</button>}
      {domain.n_missing > 0 && (
        <label className="flex items-center gap-2 text-xs text-slate-500">
          <input type="checkbox" checked={filter.include_missing} onChange={(e) => onChange({ ...filter, include_missing: e.target.checked })} />
          Inclure les valeurs manquantes ({formatNumberFr(domain.n_missing, 0)})
        </label>
      )}
    </div>
  )
}

function RangeControl({ dashboardId, filter, onChange }) {
  const [domain, setDomain] = useState(null)
  useEffect(() => { api.domain(dashboardId, filter.column).then(setDomain).catch(() => {}) }, [dashboardId, filter.column])
  const num = (v) => (v === '' ? null : Number(v))
  return (
    <div className="space-y-2">
      <div className="grid grid-cols-2 gap-2">
        <input type="number" step="any" className="input py-1.5" placeholder={domain?.min != null ? `Min ${formatNumberFr(domain.min, 0)}` : 'Min'}
               value={filter.min ?? ''} onChange={(e) => onChange({ ...filter, min: num(e.target.value) })} aria-label="Minimum" />
        <input type="number" step="any" className="input py-1.5" placeholder={domain?.max != null ? `Max ${formatNumberFr(domain.max, 0)}` : 'Max'}
               value={filter.max ?? ''} onChange={(e) => onChange({ ...filter, max: num(e.target.value) })} aria-label="Maximum" />
      </div>
      {domain?.n_missing > 0 && (
        <label className="flex items-center gap-2 text-xs text-slate-500">
          <input type="checkbox" checked={filter.include_missing} onChange={(e) => onChange({ ...filter, include_missing: e.target.checked })} />
          Inclure les valeurs manquantes ({formatNumberFr(domain.n_missing, 0)})
        </label>
      )}
    </div>
  )
}

function DateControl({ dashboardId, filter, onChange }) {
  const [domain, setDomain] = useState(null)
  useEffect(() => { api.domain(dashboardId, filter.column).then(setDomain).catch(() => {}) }, [dashboardId, filter.column])
  return (
    <div className="space-y-2">
      <div className="grid grid-cols-2 gap-2">
        <label><span className="label">Du</span><input type="date" className="input py-1.5" min={domain?.min} max={domain?.max} value={filter.start || ''} onChange={(e) => onChange({ ...filter, start: e.target.value || null })} /></label>
        <label><span className="label">Au</span><input type="date" className="input py-1.5" min={domain?.min} max={domain?.max} value={filter.end || ''} onChange={(e) => onChange({ ...filter, end: e.target.value || null })} /></label>
      </div>
      {domain?.min && <p className="text-xs text-slate-400">Données du {formatDateFr(domain.min)} au {formatDateFr(domain.max)}.</p>}
      {domain?.n_missing > 0 && (
        <label className="flex items-center gap-2 text-xs text-slate-500">
          <input type="checkbox" checked={filter.include_missing} onChange={(e) => onChange({ ...filter, include_missing: e.target.checked })} />
          Inclure les dates manquantes ({formatNumberFr(domain.n_missing, 0)})
        </label>
      )}
    </div>
  )
}

function FilterBox({ dashboardId, filter, onChange, onRemove }) {
  const [open, setOpen] = useState(true)
  const Control = { values: ValuesControl, range: RangeControl, date_range: DateControl }[filter.kind]
  return (
    <div className="rounded-lg border border-slate-200 bg-white">
      <div className="flex items-center gap-1 px-3 py-2">
        <button className="flex flex-1 items-center gap-1 text-left" onClick={() => setOpen(!open)} aria-expanded={open}>
          {open ? <ChevronDown className="h-4 w-4 text-slate-400" /> : <ChevronRight className="h-4 w-4 text-slate-400" />}
          <span className="min-w-0 flex-1">
            <span className="block truncate text-sm font-medium">{filter.column}</span>
            <span className={`block truncate text-xs ${isActive(filter) ? 'text-brand-600' : 'text-slate-400'}`}>{summary(filter)}</span>
          </span>
        </button>
        <button onClick={onRemove} aria-label={`Retirer le filtre ${filter.column}`} className="text-slate-400 hover:text-red-500"><X className="h-4 w-4" /></button>
      </div>
      {open && (
        <div className="border-t border-slate-100 px-3 py-2">
          {filter.kind === 'text'
            ? <input className="input py-1.5" placeholder="Contient…" value={filter.text || ''} onChange={(e) => onChange({ ...filter, text: e.target.value })} />
            : <Control dashboardId={dashboardId} filter={filter} onChange={onChange} />}
        </div>
      )}
    </div>
  )
}

export default function FilterPanel({ dashboardId, columns, filters, onChange }) {
  const used = new Set(filters.map((f) => f.column))
  const available = columns.filter((c) => c.kind !== 'empty' && !used.has(c.name))
  const add = (name) => {
    const col = columns.find((c) => c.name === name)
    onChange([...filters, { column: name, kind: defaultFilterKind(col), values: [], min: null, max: null, start: null, end: null, text: null, include_missing: false }])
  }
  const active = filters.filter(isActive).length
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold">Filtres {active > 0 && <span className="ml-1 rounded-full bg-brand-600 px-1.5 text-xs text-white">{active}</span>}</h2>
        <button className="flex items-center gap-1 text-xs text-slate-500 hover:text-brand-600 disabled:opacity-40" disabled={active === 0}
                onClick={() => onChange(filters.map((f) => ({ ...f, values: [], min: null, max: null, start: null, end: null, text: null, include_missing: false })))}>
          <RotateCcw className="h-3.5 w-3.5" /> Réinitialiser
        </button>
      </div>
      {filters.map((f) => (
        <FilterBox key={f.column} dashboardId={dashboardId} filter={f}
                   onChange={(nf) => onChange(filters.map((x) => (x.column === f.column ? nf : x)))}
                   onRemove={() => onChange(filters.filter((x) => x.column !== f.column))} />
      ))}
      {filters.length === 0 && <p className="text-xs text-slate-400">Ajoutez un filtre : il s'applique à tous les indicateurs et graphiques.</p>}
      {available.length > 0 && (
        <label className="relative block">
          <span className="btn-ghost w-full cursor-pointer"><Plus className="h-4 w-4" /> Ajouter un filtre</span>
          <select className="absolute inset-0 w-full cursor-pointer opacity-0" value="" onChange={(e) => e.target.value && add(e.target.value)} aria-label="Ajouter un filtre">
            <option value="">Choisir une colonne…</option>
            {available.map((c) => <option key={c.name} value={c.name}>{c.name} ({c.kind_label})</option>)}
          </select>
        </label>
      )}
    </div>
  )
}
