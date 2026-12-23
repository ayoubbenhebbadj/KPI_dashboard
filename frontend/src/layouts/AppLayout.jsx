import { useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { BarChart3, FileSpreadsheet, LayoutGrid, Menu, Plus } from 'lucide-react'
import { useApp } from '../hooks/AppContext.jsx'

const linkCls = ({ isActive }) =>
  `flex items-center gap-2 rounded-lg px-3 py-2 text-sm transition-colors ${
    isActive ? 'bg-brand-50 font-medium text-brand-700' : 'text-slate-600 hover:bg-slate-100'}`

export default function AppLayout() {
  const { dashboards } = useApp()
  const [open, setOpen] = useState(false)

  return (
    <div className="flex min-h-screen">
      <aside className={`${open ? 'translate-x-0' : '-translate-x-full'} fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-slate-200 bg-white transition-transform lg:static lg:translate-x-0`}>
        <div className="flex items-center gap-2 border-b border-slate-200 px-5 py-4">
          <BarChart3 className="h-6 w-6 text-brand-600" />
          <span className="font-semibold">Tableaux de bord KPI</span>
        </div>
        <nav className="flex-1 space-y-1 overflow-y-auto p-3" onClick={() => setOpen(false)}>
          <NavLink to="/" end className={linkCls}><LayoutGrid className="h-4 w-4" /> Bibliothèque</NavLink>
          <NavLink to="/nouveau" className={linkCls}><Plus className="h-4 w-4" /> Nouveau fichier</NavLink>
          <div className="px-3 pb-1 pt-5 text-xs font-semibold uppercase tracking-wide text-slate-400">Mes tableaux de bord</div>
          {dashboards.length === 0 && <p className="px-3 text-xs text-slate-400">Aucun pour le moment.</p>}
          {dashboards.map((d) => (
            <NavLink key={d.id} to={`/tableaux/${d.id}`} className={linkCls} title={d.name}>
              <FileSpreadsheet className="h-4 w-4 shrink-0" /><span className="truncate">{d.name}</span>
            </NavLink>
          ))}
        </nav>
      </aside>
      {open && <div className="fixed inset-0 z-30 bg-slate-900/30 lg:hidden" onClick={() => setOpen(false)} />}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-3 border-b border-slate-200 bg-white px-4 py-3 lg:hidden">
          <button onClick={() => setOpen(true)} aria-label="Ouvrir le menu"><Menu className="h-5 w-5" /></button>
          <span className="font-semibold">Tableaux de bord KPI</span>
        </header>
        <main className="min-w-0 flex-1 p-4 lg:p-8"><Outlet /></main>
      </div>
    </div>
  )
}
