import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { BarChart3, Filter, History, Lightbulb, Pencil, ShieldCheck, Table2, Plus, Check } from 'lucide-react'
import { api } from '../services/api.js'
import { useApp } from '../hooks/AppContext.jsx'
import { Badge, ErrorBanner, InfoBanner, Modal, Spinner } from '../components/ui.jsx'
import KpiCard from '../components/KpiCard.jsx'
import ChartCard from '../components/ChartCard.jsx'
import FilterPanel from '../components/FilterPanel.jsx'
import KpiEditor from '../components/KpiEditor.jsx'
import ChartEditor from '../components/ChartEditor.jsx'
import VersionsPanel from '../components/VersionsPanel.jsx'
import SuggestionsModal from '../components/SuggestionsModal.jsx'
import QualityPanel from '../components/QualityPanel.jsx'
import DataPreview from '../components/DataPreview.jsx'
import { defaultSize, moveItem, nextId, orderedIds, packLayout } from '../utils/layout.js'
import { formatDateTimeFr, formatNumberFr } from '../utils/format.js'

const SPAN = { 1: 'lg:col-span-1', 2: 'lg:col-span-2', 3: 'lg:col-span-3', 4: 'lg:col-span-4', 5: 'lg:col-span-5', 6: 'lg:col-span-6', 7: 'lg:col-span-7', 8: 'lg:col-span-8', 9: 'lg:col-span-9', 10: 'lg:col-span-10', 11: 'lg:col-span-11', 12: 'lg:col-span-12' }

const normalize = (c) => ({ schema_version: 1, kpis: c?.kpis || [], charts: c?.charts || [], filters: c?.filters || [], layout: c?.layout || [] })
const NEW_KPI = { __new: true, title: 'Nouvel indicateur', aggregation: 'count', column: null, formula: null, format: { decimals: null, prefix: '', suffix: '' } }
const NEW_CHART = { __new: true, type: 'bar', title: 'Nouveau graphique', x: null, y: null, aggregation: 'count', sort: 'value_desc', bins: 20, granularity: null, top_n: null, table_columns: null, limit: 100 }
const strip = ({ __new, ...rest }) => rest

export default function DashboardPage() {
  const { id } = useParams()
  const dashboardId = Number(id)
  const { meta, reload } = useApp()
  const [dash, setDash] = useState(null)
  const [report, setReport] = useState(null)
  const [config, setConfig] = useState(null)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [editing, setEditing] = useState(false)
  const [tab, setTab] = useState('visuals')
  const [modal, setModal] = useState(null)
  const [saveState, setSaveState] = useState('saved')
  const [showFilters, setShowFilters] = useState(false)
  const [issuesHidden, setIssuesHidden] = useState(false)
  const [dragId, setDragId] = useState(null)
  const dirty = useRef(false)

  // ---------------------------------------------------------------- chargement
  const load = useCallback(async () => {
    const [d, r] = await Promise.all([api.get(dashboardId), api.analyse(dashboardId)])
    setDash(d); setReport(r); setConfig(normalize(d.config)); dirty.current = false
  }, [dashboardId])

  useEffect(() => {
    setDash(null); setReport(null); setConfig(null); setResult(null); setError(null); setEditing(false); setTab('visuals')
    load().catch((e) => setError(e.message))
  }, [load])

  const columns = report?.columns || []
  const colNames = useMemo(() => new Set(columns.map((c) => c.name)), [columns])
  const kinds = useMemo(() => Object.fromEntries(columns.map((c) => [c.name, c.kind])), [columns])
  // Un filtre sur une colonne absente de la version affichée est ignoré (et signalé par config_issues).
  const usableFilters = useMemo(() => (config?.filters || []).filter((f) => colNames.has(f.column)), [config?.filters, colNames])

  // ----------------------------------------------------- éléments à afficher (ordre + largeur)
  const items = useMemo(() => {
    if (!config) return []
    const all = [...config.kpis.map((s) => ({ kind: 'kpi', id: s.id, spec: s })), ...config.charts.map((s) => ({ kind: 'chart', id: s.id, spec: s }))]
    const pos = new Map(config.layout.map((l) => [l.id, l]))
    const byId = new Map(all.map((a) => [a.id, a]))
    return orderedIds(all.map((a) => a.id), config.layout).map((vid) => {
      const a = byId.get(vid), l = pos.get(vid), d = defaultSize(a.kind, a.spec.type)
      return { ...a, w: l?.w ?? d.w, h: l?.h ?? d.h }
    })
  }, [config])

  // Lignes d'affichage : un indicateur et un graphique ne partagent jamais la même ligne.
  const rows = useMemo(() => {
    const packed = packLayout(items.map(({ id, w, h, kind }) => ({ id, w, h, kind })))
    return [...new Set(packed.map((p) => p.y))].map((y) => items.filter((_, i) => packed[i].y === y))
  }, [items])

  const updateConfig = (fn) => { dirty.current = true; setConfig((c) => fn(c)) }
  const setItems = (next) => updateConfig((c) => ({ ...c, layout: packLayout(next.map(({ id, w, h, kind }) => ({ id, w, h, kind }))) }))
  const withLayout = (c) => ({ ...c, layout: packLayout(items.map(({ id, w, h, kind }) => ({ id, w, h, kind }))) })

  // ----------------------------------------------------------- calcul (backend) à chaque changement
  useEffect(() => {
    if (!config || !dash) return
    const ctl = new AbortController()
    const t = setTimeout(async () => {
      try {
        const res = await api.compute(dashboardId, { filters: usableFilters, kpis: config.kpis, charts: config.charts, version_id: dash.current_version_id }, ctl.signal)
        setResult(res); setError(null)
      } catch (e) { if (e.name !== 'AbortError') setError(e.message) }
    }, 250)
    return () => { clearTimeout(t); ctl.abort() }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [config?.kpis, config?.charts, usableFilters, dash?.current_version_id])

  // ------------------------------------------------------------ enregistrement automatique
  useEffect(() => {
    if (!config || !dirty.current) return
    setSaveState('saving')
    const t = setTimeout(async () => {
      try { await api.saveConfig(dashboardId, withLayout(config)); dirty.current = false; setSaveState('saved'); reload() }
      catch (e) { setSaveState('error'); setError(e.message) }
    }, 700)
    return () => clearTimeout(t)
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [config])

  const fetchTable = useCallback((spec) =>
    api.computeCharts(dashboardId, { filters: usableFilters, charts: [spec], version_id: dash?.current_version_id }).then((r) => r.charts[0]),
  [dashboardId, usableFilters, dash?.current_version_id])

  // --------------------------------------------------------------------- actions d'édition
  const saveKpi = (k) => {
    updateConfig((c) => {
      const spec = strip(k)
      if (k.__new) return { ...c, kpis: [...c.kpis, { ...spec, id: nextId('kpi', [...c.kpis, ...c.charts].map((v) => v.id)) }] }
      return { ...c, kpis: c.kpis.map((x) => (x.id === spec.id ? spec : x)) }
    })
    setModal(null)
  }
  const saveChart = (ch) => {
    updateConfig((c) => {
      const spec = strip(ch)
      if (ch.__new) return { ...c, charts: [...c.charts, { ...spec, id: nextId('chart', [...c.kpis, ...c.charts].map((v) => v.id)) }] }
      return { ...c, charts: c.charts.map((x) => (x.id === spec.id ? spec : x)) }
    })
    setModal(null)
  }
  const addSuggestedKpi = (k) => updateConfig((c) => ({ ...c, kpis: [...c.kpis, { ...k, id: nextId('kpi', [...c.kpis, ...c.charts].map((v) => v.id)) }] }))
  const addSuggestedChart = (k) => updateConfig((c) => ({ ...c, charts: [...c.charts, { ...k, id: nextId('chart', [...c.kpis, ...c.charts].map((v) => v.id)) }] }))
  const remove = (item) => updateConfig((c) => ({
    ...c, kpis: c.kpis.filter((k) => k.id !== item.id), charts: c.charts.filter((k) => k.id !== item.id),
    layout: c.layout.filter((l) => l.id !== item.id),
  }))
  const setWidth = (item, w) => setItems(items.map((x) => (x.id === item.id ? { ...x, w } : x)))
  const onDrop = (targetId) => {
    if (!dragId || dragId === targetId) return
    const order = moveItem(items.map((x) => x.id), dragId, targetId)
    const byId = new Map(items.map((x) => [x.id, x]))
    setItems(order.map((vid) => byId.get(vid)))
    setDragId(null)
  }

  const onVersionChanged = async () => { await load(); await reload(); setModal(null); setResult(null) }

  // ------------------------------------------------------------------------------ rendu
  if (error && !dash) return <div className="mx-auto max-w-3xl"><ErrorBanner message={error} /><Link to="/" className="btn-ghost">Retour à la bibliothèque</Link></div>
  if (!dash || !report || !config || !meta) return <Spinner />

  const cur = dash.versions.find((v) => v.is_current)
  const issues = issuesHidden ? [] : (result?.config_issues || [])
  const kpiRes = Object.fromEntries((result?.kpis || []).map((k) => [k.id, k]))
  const chartRes = Object.fromEntries((result?.charts || []).map((c) => [c.id, c]))

  return (
    <div className="mx-auto max-w-[1500px]">
      <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h1 className="truncate text-2xl font-semibold">{dash.name}</h1>
          <p className="text-xs text-slate-500">
            {cur?.original_filename} · mis à jour le {formatDateTimeFr(dash.updated_at)}
            {result && <> · <Badge tone={result.n_rows_filtered < result.n_rows_total ? 'blue' : 'slate'}>{formatNumberFr(result.n_rows_filtered, 0)} / {formatNumberFr(result.n_rows_total, 0)} lignes</Badge></>}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs text-slate-400" aria-live="polite">
            {saveState === 'saving' ? 'Enregistrement…' : saveState === 'error' ? 'Échec de l\'enregistrement' : <span className="flex items-center gap-1"><Check className="h-3.5 w-3.5" /> Enregistré</span>}
          </span>
          <button className="btn-ghost lg:hidden" onClick={() => setShowFilters(!showFilters)}><Filter className="h-4 w-4" /> Filtres</button>
          <button className="btn-ghost" onClick={() => setModal({ type: 'quality' })}><ShieldCheck className="h-4 w-4" /> Qualité des données{report.warnings.some((w) => w.severity === 'warning') && <span className="h-2 w-2 rounded-full bg-amber-400" />}</button>
          <button className="btn-ghost" onClick={() => setModal({ type: 'versions' })}><History className="h-4 w-4" /> Versions ({dash.versions.length})</button>
          <button className={editing ? 'btn-primary' : 'btn-ghost'} onClick={() => { setEditing(!editing); setTab('visuals') }}><Pencil className="h-4 w-4" /> {editing ? 'Terminer' : 'Personnaliser'}</button>
        </div>
      </div>

      <ErrorBanner message={error} onClose={() => setError(null)} />
      {issues.length > 0 && (
        <InfoBanner onClose={() => setIssuesHidden(true)}>
          <p className="font-medium">Certains éléments ne correspondent plus aux colonnes de cette version du fichier :</p>
          <ul className="mt-1 list-disc pl-5">{issues.map((i, k) => <li key={k}>{i.message}</li>)}</ul>
          <p className="mt-1 text-xs">Rien n'a été supprimé : modifiez ou retirez ces éléments en mode « Personnaliser ».</p>
        </InfoBanner>
      )}

      <div className="mb-4 flex gap-1 border-b border-slate-200 text-sm">
        {[['visuals', 'Tableau de bord', BarChart3], ['data', 'Données nettoyées', Table2]].map(([k, label, Icon]) => (
          <button key={k} onClick={() => setTab(k)} className={`-mb-px flex items-center gap-1.5 border-b-2 px-3 py-2 ${tab === k ? 'border-brand-600 font-medium text-brand-700' : 'border-transparent text-slate-500 hover:text-slate-700'}`}><Icon className="h-4 w-4" />{label}</button>
        ))}
      </div>

      <div className="flex flex-col gap-6 lg:flex-row">
        <aside className={`${showFilters ? 'block' : 'hidden'} w-full shrink-0 lg:block lg:w-72`}>
          <div className="card p-4 lg:sticky lg:top-6">
            <FilterPanel dashboardId={dashboardId} columns={columns} filters={config.filters}
                         onChange={(filters) => updateConfig((c) => ({ ...c, filters }))} />
          </div>
        </aside>

        <div className="min-w-0 flex-1">
          {tab === 'data' ? <DataPreview dashboardId={dashboardId} versionKey={dash.current_version_id} kinds={kinds} /> : (
            <>
              {editing && (
                <div className="fade-in mb-4 flex flex-wrap items-center gap-2 rounded-lg border border-brand-100 bg-brand-50 px-4 py-3 text-sm text-brand-700">
                  <span className="mr-auto">Mode personnalisation : glissez les cartes pour les réorganiser, ajustez leur largeur, modifiez-les ou supprimez-les.</span>
                  <button className="btn-ghost" onClick={() => setModal({ type: 'kpi', value: NEW_KPI })}><Plus className="h-4 w-4" /> Indicateur</button>
                  <button className="btn-ghost" onClick={() => setModal({ type: 'chart', value: NEW_CHART })}><Plus className="h-4 w-4" /> Graphique</button>
                  <button className="btn-ghost" onClick={() => setModal({ type: 'suggestions' })}><Lightbulb className="h-4 w-4" /> Suggestions</button>
                </div>
              )}
              {items.length === 0 ? (
                <div className="card px-6 py-14 text-center text-sm text-slate-500">
                  Ce tableau de bord est vide. Cliquez sur « Personnaliser » puis ajoutez un indicateur ou un graphique.
                </div>
              ) : (
                <div className="space-y-4">
                  {rows.map((row, ri) => (
                    <div key={ri} className="grid grid-cols-12 gap-4">
                  {row.map((it) => (
                    <div key={it.id} className={`col-span-12 ${SPAN[it.w]} ${dragId === it.id ? 'opacity-40' : ''} ${editing ? 'cursor-move' : ''}`}
                         draggable={editing} onDragStart={() => setDragId(it.id)} onDragEnd={() => setDragId(null)}
                         onDragOver={(e) => editing && e.preventDefault()} onDrop={() => editing && onDrop(it.id)}>
                      {it.kind === 'kpi'
                        ? <KpiCard spec={it.spec} result={kpiRes[it.id]} editing={editing} w={it.w} onWidth={(w) => setWidth(it, w)}
                                   onEdit={() => setModal({ type: 'kpi', value: it.spec })} onDelete={() => remove(it)} />
                        : <ChartCard spec={it.spec} chart={chartRes[it.id]} kinds={kinds} editing={editing} w={it.w} onWidth={(w) => setWidth(it, w)}
                                     onEdit={() => setModal({ type: 'chart', value: it.spec })} onDelete={() => remove(it)} fetchTable={fetchTable} />}
                    </div>
                  ))}
                    </div>
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      </div>

      {modal?.type === 'kpi' && <KpiEditor dashboardId={dashboardId} initial={modal.value} columns={columns} meta={meta} onSave={saveKpi} onClose={() => setModal(null)} />}
      {modal?.type === 'chart' && <ChartEditor initial={modal.value} columns={columns} meta={meta} onSave={saveChart} onClose={() => setModal(null)} />}
      {modal?.type === 'suggestions' && <SuggestionsModal dashboardId={dashboardId} config={config} meta={meta} onAddKpi={addSuggestedKpi} onAddChart={addSuggestedChart} onClose={() => setModal(null)} />}
      {modal?.type === 'versions' && <VersionsPanel dashboard={dash} onChanged={onVersionChanged} onClose={() => setModal(null)} />}
      {modal?.type === 'quality' && <Modal wide title="Qualité des données" onClose={() => setModal(null)}><QualityPanel report={report} /></Modal>}
    </div>
  )
}
