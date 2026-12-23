import test from 'node:test'
import assert from 'node:assert/strict'
import { formatNumberFr, formatDateFr, formatAuto, formatCell } from './format.js'
import { packLayout, orderedIds, moveItem, nextId } from './layout.js'

test('nombres au format français', () => {
  assert.equal(formatNumberFr(1250.5), '1 250,50')
  assert.equal(formatNumberFr(1234567.891, 0), '1 234 568')
  assert.equal(formatNumberFr(null), '—')
  assert.equal(formatAuto(3), '3')
  assert.equal(formatAuto(3.5), '3,50')
})

test('dates au format JJ/MM/AAAA sans décalage de fuseau', () => {
  assert.equal(formatDateFr('2026-12-20'), '20/12/2026')
  assert.equal(formatDateFr('2026-01-01'), '01/01/2026')
  assert.equal(formatCell('2026-12-20', 'date'), '20/12/2026')
  assert.equal(formatCell('2026-12-20', 'text'), '2026-12-20')
})

test('packLayout fait passer à la ligne à 12 colonnes', () => {
  const out = packLayout([{ id: 'a', w: 6, h: 5 }, { id: 'b', w: 6, h: 5 }, { id: 'c', w: 12, h: 7 }, { id: 'd', w: 3, h: 2 }])
  assert.deepEqual(out.map((o) => [o.id, o.x, o.y]), [['a', 0, 0], ['b', 6, 0], ['c', 0, 5], ['d', 0, 12]])
})

test('un KPI et un graphique ne partagent pas la même ligne', () => {
  const out = packLayout([
    { id: 'k1', w: 3, h: 2, kind: 'kpi' }, { id: 'k2', w: 3, h: 2, kind: 'kpi' },
    { id: 'c1', w: 6, h: 5, kind: 'chart' }, { id: 'c2', w: 6, h: 5, kind: 'chart' }])
  assert.deepEqual(out.map((o) => [o.id, o.x, o.y]), [['k1', 0, 0], ['k2', 3, 0], ['c1', 0, 2], ['c2', 6, 2]])
})

test('ordre et déplacement', () => {
  const layout = [{ id: 'b', x: 6, y: 0 }, { id: 'a', x: 0, y: 0 }, { id: 'c', x: 0, y: 5 }]
  assert.deepEqual(orderedIds(['a', 'b', 'c', 'z'], layout), ['a', 'b', 'c', 'z'])
  assert.deepEqual(moveItem(['a', 'b', 'c'], 'c', 'a'), ['c', 'a', 'b'])
  assert.deepEqual(moveItem(['a', 'b'], 'a', 'zzz'), ['a', 'b'])
  assert.equal(nextId('kpi', ['kpi-1', 'kpi-3']), 'kpi-4')   // jamais un identifiant déjà utilisé
  assert.equal(nextId('kpi', []), 'kpi-1')
})

import { buildFigure, isEmptyChart } from './figures.js'

test('barres : étiquettes et valeurs viennent telles quelles du backend', () => {
  const chart = { type: 'bar', x: 'Région', y: 'Qté', aggregation: 'sum',
    groups: [{ key: 'A', label: 'A', value: 10 }, { key: null, label: '(Non renseigné)', value: 2 }] }
  const { data, layout } = buildFigure(chart, { aggregations: { sum: 'Somme' } })
  assert.deepEqual(data[0].x, ['A', '(Non renseigné)'])
  assert.deepEqual(data[0].y, [10, 2])
  assert.equal(data[0].marker.color[1], '#cbd5e1')          // groupe vide en gris
  assert.equal(layout.separators, ', ')
  assert.equal(layout.yaxis.title.text, 'Somme · Qté')
})

test('beaucoup de catégories -> barres horizontales, ordre conservé', () => {
  const groups = Array.from({ length: 12 }, (_, i) => ({ key: `c${i}`, label: `c${i}`, value: 12 - i }))
  const { data, layout } = buildFigure({ type: 'bar', x: 'x', y: 'y', aggregation: 'sum', groups }, {})
  assert.equal(data[0].orientation, 'h')
  assert.equal(layout.yaxis.autorange, 'reversed')
})

test('anneau, histogramme et vide', () => {
  const donut = buildFigure({ type: 'donut', aggregation: 'count', groups: [{ key: 'a', label: 'a', value: 3 }, { key: '__autres__', label: 'Autres', value: 1 }] }, {})
  assert.equal(donut.data[0].hole, 0.55)
  assert.equal(donut.data[0].marker.colors[1], '#cbd5e1')
  const hist = buildFigure({ type: 'histogram', x: 'q', bins: [{ start: 0, end: 10, count: 4 }, { start: 10, end: 20, count: 1 }] }, {})
  assert.deepEqual(hist.data[0].x, [5, 15])
  assert.deepEqual(hist.data[0].y, [4, 1])
  assert.equal(isEmptyChart({ type: 'bar', groups: [] }), true)
  assert.equal(isEmptyChart({ type: 'table' }), false)
})
