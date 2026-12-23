// Formatage d'AFFICHAGE uniquement (jamais de calcul métier : le backend est la source de vérité).

const NBSP_RE = /[\u00a0\u202f]/g

/** 1250.5 -> "1 250,50" (séparateur de milliers : espace, décimale : virgule). */
export function formatNumberFr(value, decimals = 2) {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  const fixed = Number(value).toLocaleString('fr-FR', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  })
  return fixed.replace(NBSP_RE, ' ')
}

/** Nombre entier ou décimal selon la valeur : 3 -> "3", 3.5 -> "3,5" (aperçus de données). */
export function formatAuto(value) {
  if (value === null || value === undefined) return ''
  if (typeof value !== 'number') return String(value)
  const decimals = Number.isInteger(value) ? 0 : 2
  return formatNumberFr(value, decimals)
}

/** "2026-12-20" -> "20/12/2026" (sans passer par Date : pas de décalage de fuseau). */
export function formatDateFr(iso) {
  if (!iso) return ''
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso))
  return m ? `${m[3]}/${m[2]}/${m[1]}` : String(iso)
}

/** Horodatage ISO -> "20/12/2026 14:05" (heure locale). */
export function formatDateTimeFr(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  const p = (n) => String(n).padStart(2, '0')
  return `${p(d.getDate())}/${p(d.getMonth() + 1)}/${d.getFullYear()} ${p(d.getHours())}:${p(d.getMinutes())}`
}

/** Valeur d'une cellule d'aperçu, selon le type de colonne détecté par le backend. */
export function formatCell(value, kind) {
  if (value === null || value === undefined) return ''
  if (kind === 'date') return formatDateFr(value)
  return formatAuto(value)
}

export function pluralize(n, one, many) {
  return `${formatNumberFr(n, 0)} ${n > 1 ? many : one}`
}
