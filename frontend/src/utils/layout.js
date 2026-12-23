// Disposition en grille de 12 colonnes. Le backend stocke {id,x,y,w,h} ; le frontend ne manipule
// que l'ORDRE et la LARGEUR, puis recalcule x/y par "flux" (comme du texte qui passe à la ligne).

export const COLS = 12
export const KPI_H = 2

export function defaultSize(kind, type) {
  if (kind === 'kpi') return { w: 3, h: KPI_H }
  if (type === 'table') return { w: 12, h: 7 }
  return { w: 6, h: 5 }
}

/** items: [{id,w,h,kind?}] dans l'ordre d'affichage -> [{id,x,y,w,h}].
 *  Un indicateur (kpi) et un graphique ne partagent jamais la même ligne : sinon une carte KPI
 *  s'étirerait à la hauteur du graphique voisin. */
export function packLayout(items) {
  const out = []
  let x = 0, y = 0, rowH = 0, prevKind = null
  for (const it of items) {
    const w = Math.min(COLS, Math.max(1, it.w))
    const kindChange = prevKind !== null && it.kind && prevKind !== it.kind
    if (x > 0 && (x + w > COLS || kindChange)) { x = 0; y += rowH; rowH = 0 }
    prevKind = it.kind || prevKind
    out.push({ id: it.id, x, y, w, h: it.h })
    x += w
    rowH = Math.max(rowH, it.h)
  }
  return out
}

/** Ordre d'affichage = tri par (y, x) de la disposition enregistrée ; les visuels sans position vont à la fin. */
export function orderedIds(ids, layout) {
  const pos = new Map((layout || []).map((l) => [l.id, l]))
  return [...ids].sort((a, b) => {
    const pa = pos.get(a), pb = pos.get(b)
    if (!pa && !pb) return 0
    if (!pa) return 1
    if (!pb) return -1
    return pa.y - pb.y || pa.x - pb.x
  })
}

export function moveItem(list, fromId, toId) {
  const from = list.indexOf(fromId), to = list.indexOf(toId)
  if (from < 0 || to < 0 || from === to) return list
  const next = [...list]
  next.splice(from, 1)
  next.splice(to, 0, fromId)
  return next
}

export function nextId(prefix, existing) {
  let n = existing.length + 1
  while (existing.includes(`${prefix}-${n}`)) n++
  return `${prefix}-${n}`
}
