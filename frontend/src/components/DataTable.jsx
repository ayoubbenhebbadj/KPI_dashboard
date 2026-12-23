import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight } from 'lucide-react'
import { formatCell, formatNumberFr } from '../utils/format.js'

/** Tableau de données. Le tri et la pagination sont délégués au backend (callbacks). */
export default function DataTable({ columns, rows, kinds = {}, maxHeight = '24rem',
                                    sortBy, descending, onSort, total, offset = 0, limit, onPage }) {
  const numeric = (c) => kinds[c] === 'numeric'
  return (
    <div>
      <div className="overflow-auto rounded-lg border border-slate-200" style={{ maxHeight }}>
        <table className="min-w-full text-sm">
          <thead className="sticky top-0 bg-slate-50">
            <tr>
              {columns.map((c) => (
                <th key={c} className={`whitespace-nowrap px-3 py-2 font-medium text-slate-600 ${numeric(c) ? 'text-right' : 'text-left'}`}>
                  {onSort ? (
                    <button className="inline-flex items-center gap-1 hover:text-slate-900" onClick={() => onSort(c)}>
                      {c}
                      {sortBy === c && (descending ? <ArrowDown className="h-3 w-3" /> : <ArrowUp className="h-3 w-3" />)}
                    </button>
                  ) : c}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 && (
              <tr><td colSpan={columns.length} className="px-3 py-8 text-center text-slate-400">Aucune donnée à afficher.</td></tr>
            )}
            {rows.map((r, i) => (
              <tr key={i} className="border-t border-slate-100 hover:bg-slate-50/60">
                {columns.map((c) => (
                  <td key={c} className={`whitespace-nowrap px-3 py-1.5 ${numeric(c) ? 'text-right tabular-nums' : ''} ${r[c] == null ? 'text-slate-300' : ''}`}>
                    {r[c] == null ? '—' : formatCell(r[c], kinds[c])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {onPage && total != null && (
        <div className="mt-2 flex items-center justify-between text-xs text-slate-500">
          <span>
            {total === 0 ? '0 ligne' : `Lignes ${formatNumberFr(offset + 1, 0)} à ${formatNumberFr(Math.min(offset + limit, total), 0)} sur ${formatNumberFr(total, 0)}`}
          </span>
          <div className="flex gap-1">
            <button className="btn-ghost px-2 py-1" disabled={offset === 0} onClick={() => onPage(Math.max(0, offset - limit))} aria-label="Page précédente"><ChevronLeft className="h-4 w-4" /></button>
            <button className="btn-ghost px-2 py-1" disabled={offset + limit >= total} onClick={() => onPage(offset + limit)} aria-label="Page suivante"><ChevronRight className="h-4 w-4" /></button>
          </div>
        </div>
      )}
    </div>
  )
}
