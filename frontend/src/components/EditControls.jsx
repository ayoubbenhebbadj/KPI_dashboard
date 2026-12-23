import { ArrowLeftRight, GripVertical, Pencil, Trash2 } from 'lucide-react'

/** Barre d'outils d'un visuel en mode personnalisation : glisser, largeur, modifier, supprimer. */
export default function EditControls({ widths, w, onWidth, onEdit, onDelete }) {
  return (
    <div className="flex items-center gap-1">
      <span className="cursor-grab text-slate-400" title="Glisser pour déplacer"><GripVertical className="h-4 w-4" /></span>
      <label className="flex items-center gap-1 text-xs text-slate-500" title="Largeur">
        <ArrowLeftRight className="h-3.5 w-3.5" />
        <select value={w} onChange={(e) => onWidth(Number(e.target.value))} className="rounded border border-slate-200 bg-white px-1 py-0.5 text-xs">
          {widths.map((x) => <option key={x} value={x}>{Math.round((x / 12) * 100)} %</option>)}
        </select>
      </label>
      <button onClick={onEdit} aria-label="Modifier" className="rounded p-1 text-slate-500 hover:bg-slate-100"><Pencil className="h-4 w-4" /></button>
      <button onClick={onDelete} aria-label="Supprimer" className="rounded p-1 text-red-500 hover:bg-red-50"><Trash2 className="h-4 w-4" /></button>
    </div>
  )
}
