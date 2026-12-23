// Client HTTP. Toute erreur est transformée en message français affichable tel quel.

// En production sur Vercel : VITE_API_URL=https://votre-api.onrender.com (sans « / » final).
// Vide = même domaine (développement avec proxy, ou tout servi par FastAPI).
const BASE = (import.meta.env.VITE_API_URL || '').replace(/\/+$/, '')

export class ApiError extends Error {}

async function request(method, url, { json, form, signal } = {}) {
  const opts = { method, signal, headers: {} }
  if (json !== undefined) {
    opts.headers['Content-Type'] = 'application/json'
    opts.body = JSON.stringify(json)
  } else if (form) {
    opts.body = form
  }
  let res
  try {
    res = await fetch(BASE + url, opts)
  } catch (e) {
    if (e.name === 'AbortError') throw e
    throw new ApiError('Impossible de joindre le serveur. Vérifiez que le backend est démarré.')
  }
  if (res.status === 204) return null
  let data = null
  try { data = await res.json() } catch { /* corps vide */ }
  if (!res.ok) {
    const detail = data?.detail
    const extra = Array.isArray(data?.erreurs) && data.erreurs.length ? ` ${data.erreurs.join(' ; ')}` : ''
    throw new ApiError((typeof detail === 'string' ? detail : `Erreur ${res.status}`) + extra)
  }
  return data
}

const d = (id) => `/api/dashboards/${id}`

export const api = {
  meta: () => request('GET', '/api/meta'),
  // fichiers (étape de prévisualisation)
  upload: (file) => { const f = new FormData(); f.append('file', file); return request('POST', '/api/fichiers', { form: f }) },
  reanalyse: (stagingId, body) => request('POST', `/api/fichiers/${stagingId}/analyser`, { json: body }),
  // tableaux de bord
  list: () => request('GET', '/api/dashboards'),
  create: (body) => request('POST', '/api/dashboards', { json: body }),
  get: (id) => request('GET', d(id)),
  rename: (id, name) => request('PATCH', d(id), { json: { name } }),
  saveConfig: (id, config) => request('PUT', `${d(id)}/config`, { json: config }),
  remove: (id) => request('DELETE', d(id)),
  // analyse / données
  analyse: (id, versionId) => request('GET', `${d(id)}/analyse${versionId ? `?version_id=${versionId}` : ''}`),
  preview: (id, { offset = 0, limit = 50, sortBy, descending = false } = {}) => {
    const q = new URLSearchParams({ offset, limit, descending })
    if (sortBy) q.set('sort_by', sortBy)
    return request('GET', `${d(id)}/apercu?${q}`)
  },
  suggestions: (id) => request('GET', `${d(id)}/suggestions`),
  domain: (id, column, search) => {
    // Le nom de colonne voyage en paramètre de requête : il peut contenir « / », « ? », « # »...
    const q = new URLSearchParams({ column })
    if (search) q.set('search', search)
    return request('GET', `${d(id)}/colonnes/domaine?${q}`)
  },
  // calculs (le backend est l'unique source des chiffres)
  compute: (id, body, signal) => request('POST', `${d(id)}/calculer`, { json: body, signal }),
  computeCharts: (id, body, signal) => request('POST', `${d(id)}/charts/calculer`, { json: body, signal }),
  computeKpis: (id, body, signal) => request('POST', `${d(id)}/kpis/calculer`, { json: body, signal }),
  validateFormula: (id, formula) => request('POST', `${d(id)}/formules/valider`, { json: { formula } }),
  // versions
  addVersion: (id, file, { mode, keepPrevious }) => {
    const f = new FormData()
    f.append('file', file); f.append('mode', mode); f.append('keep_previous', String(keepPrevious))
    return request('POST', `${d(id)}/versions`, { form: f })
  },
  setCurrentVersion: (id, versionId) => request('PUT', `${d(id)}/versions/courante`, { json: { version_id: versionId } }),
  deleteVersion: (id, versionId) => request('DELETE', `${d(id)}/versions/${versionId}`),
}
