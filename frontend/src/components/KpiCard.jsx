import { AlertTriangle, Info } from 'lucide-react'
import { useApp } from '../hooks/AppContext.jsx'
import EditControls from './EditControls.jsx'

export default function KpiCard({ spec, result, editing, w, onWidth, onEdit, onDelete }) {
  const { meta } = useApp()
  const subtitle = spec.aggregation === 'formula' ? 'Formule personnalisée'
    : [meta?.aggregations?.[spec.aggregation], spec.column].filter(Boolean).join(' · ')
  return (
    <div className="card flex h-full flex-col justify-between p-4">
      <div className="flex items-start justify-between gap-2">
        <h3 className="text-sm font-medium text-slate-600">{spec.title}</h3>
        {editing && <EditControls widths={[2, 3, 4, 6]} w={w} onWidth={onWidth} onEdit={onEdit} onDelete={onDelete} />}
      </div>
      {!result ? <div className="mt-2 h-8 w-24 animate-pulse rounded bg-slate-100" /> : result.error ? (
        <p className="mt-2 flex items-start gap-1 text-xs text-red-600"><AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />{result.error}</p>
      ) : (
        <div className="mt-2 text-2xl font-semibold tabular-nums tracking-tight">{result.display}</div>
      )}
      <div className="mt-1 flex items-center gap-1 text-xs text-slate-400">
        <span className="truncate">{subtitle}</span>
        {result?.messages?.length > 0 && (
          <span title={result.messages.join('\n')} className="text-amber-500"><Info className="h-3.5 w-3.5" /></span>
        )}
      </div>
    </div>
  )
}
