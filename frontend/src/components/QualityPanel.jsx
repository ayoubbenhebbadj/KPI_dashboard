import { AlertTriangle, CheckCircle2, Info } from 'lucide-react'
import { Badge } from './ui.jsx'
import { formatNumberFr } from '../utils/format.js'

const sevIcon = {
  warning: <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-500" />,
  info: <Info className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />,
}

/** Rapport d'analyse : avertissements de qualité, opérations de nettoyage, colonnes détectées. */
export default function QualityPanel({ report }) {
  const { warnings, operations, columns, meta } = report
  const nWarn = warnings.filter((w) => w.severity === 'warning').length
  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[['Lignes', meta.n_rows], ['Colonnes', meta.n_columns], ['Lignes en double', meta.duplicate_rows], ['Avertissements', nWarn]].map(([k, v]) => (
          <div key={k} className="rounded-lg bg-slate-50 px-4 py-3">
            <div className="text-xs text-slate-500">{k}</div>
            <div className="text-xl font-semibold tabular-nums">{formatNumberFr(v, 0)}</div>
          </div>
        ))}
      </div>

      <section>
        <h3 className="mb-2 text-sm font-semibold">Qualité des données</h3>
        {warnings.length === 0 ? (
          <p className="flex items-center gap-2 text-sm text-emerald-700"><CheckCircle2 className="h-4 w-4" /> Aucun problème détecté.</p>
        ) : (
          <ul className="space-y-2">
            {warnings.map((w, i) => (
              <li key={i} className="flex gap-2 text-sm">
                {sevIcon[w.severity]}
                <div>
                  <span>{w.message}</span>
                  {w.details?.length > 0 && (
                    <ul className="mt-1 list-disc pl-5 text-xs text-slate-500">{w.details.map((d, j) => <li key={j}>{d}</li>)}</ul>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section>
        <h3 className="mb-2 text-sm font-semibold">Nettoyage appliqué</h3>
        <p className="mb-2 text-xs text-slate-500">Le fichier d'origine n'est jamais modifié. Aucune ligne n'est supprimée.</p>
        {operations.length === 0 ? <p className="text-sm text-slate-500">Aucune modification nécessaire.</p> : (
          <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">{operations.map((o, i) => <li key={i}>{o.message}</li>)}</ul>
        )}
      </section>

      <section>
        <h3 className="mb-2 text-sm font-semibold">Colonnes détectées</h3>
        <div className="overflow-auto rounded-lg border border-slate-200">
          <table className="min-w-full text-sm">
            <thead className="bg-slate-50 text-left text-slate-600">
              <tr><th className="px-3 py-2">Colonne</th><th className="px-3 py-2">Type</th><th className="px-3 py-2 text-right">Valeurs distinctes</th><th className="px-3 py-2 text-right">Manquantes</th></tr>
            </thead>
            <tbody>
              {columns.map((c) => (
                <tr key={c.name} className="border-t border-slate-100">
                  <td className="px-3 py-1.5 font-medium">{c.name}</td>
                  <td className="px-3 py-1.5"><Badge tone={c.kind === 'numeric' ? 'blue' : c.kind === 'date' ? 'green' : 'slate'}>{c.kind_label}</Badge></td>
                  <td className="px-3 py-1.5 text-right tabular-nums">{formatNumberFr(c.n_distinct, 0)}</td>
                  <td className="px-3 py-1.5 text-right tabular-nums">{c.n_missing ? `${formatNumberFr(c.n_missing, 0)} (${formatNumberFr(c.missing_pct, 1)} %)` : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  )
}
