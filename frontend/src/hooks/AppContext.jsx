import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api } from '../services/api.js'

const Ctx = createContext(null)
export const useApp = () => useContext(Ctx)

/** Libellés français (backend) + liste des tableaux de bord partagée entre la barre latérale et les pages. */
export function AppProvider({ children }) {
  const [meta, setMeta] = useState(null)
  const [dashboards, setDashboards] = useState([])
  const [error, setError] = useState(null)

  const reload = useCallback(async () => {
    try { setDashboards(await api.list()); setError(null) } catch (e) { setError(e.message) }
  }, [])

  useEffect(() => {
    api.meta().then(setMeta).catch((e) => setError(e.message))
    reload()
  }, [reload])

  return <Ctx.Provider value={{ meta, dashboards, reload, error }}>{children}</Ctx.Provider>
}
