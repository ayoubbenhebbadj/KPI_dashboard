// Transforme les données DÉJÀ CALCULÉES par le backend en figures Plotly.
// Aucun calcul métier ici : on ne fait que mettre en forme (couleurs, axes, survols).

export const PALETTE = ['#2563eb', '#0ea5e9', '#14b8a6', '#f59e0b', '#8b5cf6', '#ef4444', '#64748b', '#84cc16', '#ec4899', '#06b6d4']
const GREY = '#cbd5e1'
const COUNT_LIKE = new Set(['count', 'count_values', 'distinct', 'missing'])

const isSpecial = (g) => g.key === null || g.key === '__autres__'
export const colorFor = (g, i) => (isSpecial(g) ? GREY : PALETTE[i % PALETTE.length])

export function yAxisTitle(chart, meta) {
  const label = meta?.aggregations?.[chart.aggregation] ?? chart.aggregation_label ?? ''
  return chart.aggregation === 'count' ? label : `${label} · ${chart.y}`
}

export function baseLayout() {
  return {
    margin: { l: 56, r: 16, t: 8, b: 48 },
    paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)',
    font: { family: 'Inter, system-ui, sans-serif', size: 12, color: '#334155' },
    separators: ', ',                                   // décimale « , » et milliers « espace »
    hovermode: 'closest', showlegend: false,
    xaxis: { automargin: true, gridcolor: '#f1f5f9', zeroline: false },
    yaxis: { automargin: true, gridcolor: '#f1f5f9', zeroline: false },
  }
}

const valueFormat = (agg) => (COUNT_LIKE.has(agg) ? ',.0f' : ',.2f')

export function buildFigure(chart, meta) {
  const layout = baseLayout()
  const fmt = valueFormat(chart.aggregation)

  if (['bar', 'line', 'area'].includes(chart.type)) {
    const groups = chart.groups || []
    const labels = groups.map((g) => g.label)
    const values = groups.map((g) => g.value)
    const colors = groups.map(colorFor)
    if (chart.type === 'bar') {
      const horizontal = groups.length > 8 || labels.some((l) => String(l).length > 18)
      if (horizontal) {
        layout.margin.l = 8
        layout.yaxis = { ...layout.yaxis, autorange: 'reversed', automargin: true, type: 'category' }
        layout.xaxis = { ...layout.xaxis, title: { text: yAxisTitle(chart, meta) } }
        return { data: [{ type: 'bar', orientation: 'h', x: values, y: labels, marker: { color: colors },
                          hovertemplate: `%{y}<br>%{x:${fmt}}<extra></extra>` }], layout }
      }
      layout.xaxis = { ...layout.xaxis, type: 'category', title: { text: chart.x } }
      layout.yaxis = { ...layout.yaxis, title: { text: yAxisTitle(chart, meta) } }
      return { data: [{ type: 'bar', x: labels, y: values, marker: { color: colors },
                        hovertemplate: `%{x}<br>%{y:${fmt}}<extra></extra>` }], layout }
    }
    layout.xaxis = { ...layout.xaxis, type: 'category', categoryorder: 'array', categoryarray: labels, title: { text: chart.x } }
    layout.yaxis = { ...layout.yaxis, title: { text: yAxisTitle(chart, meta) } }
    return { data: [{ type: 'scatter', mode: 'lines+markers', x: labels, y: values, connectgaps: false,
                      line: { color: PALETTE[0], width: 2 }, marker: { size: 6 },
                      ...(chart.type === 'area' ? { fill: 'tozeroy', fillcolor: 'rgba(37,99,235,.12)' } : {}),
                      hovertemplate: `%{x}<br>%{y:${fmt}}<extra></extra>` }], layout }
  }

  if (chart.type === 'pie' || chart.type === 'donut') {
    const groups = chart.groups || []
    layout.margin = { l: 8, r: 8, t: 8, b: 8 }
    layout.showlegend = true
    layout.legend = { orientation: 'v', font: { size: 11 } }
    return { data: [{ type: 'pie', labels: groups.map((g) => g.label), values: groups.map((g) => g.value),
                      hole: chart.type === 'donut' ? 0.55 : 0, sort: false, direction: 'clockwise',
                      marker: { colors: groups.map(colorFor) }, textinfo: 'percent', textposition: 'inside',
                      hovertemplate: `%{label}<br>%{value:${fmt}} (%{percent})<extra></extra>` }], layout }
  }

  if (chart.type === 'histogram') {
    const bins = chart.bins || []
    layout.bargap = 0.04
    layout.xaxis = { ...layout.xaxis, title: { text: chart.x } }
    layout.yaxis = { ...layout.yaxis, title: { text: 'Nombre de lignes' } }
    return { data: [{ type: 'bar', x: bins.map((b) => (b.start + b.end) / 2),
                      width: bins.map((b) => (b.end - b.start) || undefined),
                      y: bins.map((b) => b.count), marker: { color: PALETTE[0] },
                      customdata: bins.map((b) => [b.start, b.end]),
                      hovertemplate: 'De %{customdata[0]:,.2f} à %{customdata[1]:,.2f}<br>%{y:,.0f} ligne(s)<extra></extra>' }], layout }
  }

  if (chart.type === 'scatter') {
    const pts = chart.points || []
    layout.xaxis = { ...layout.xaxis, title: { text: chart.x } }
    layout.yaxis = { ...layout.yaxis, title: { text: chart.y } }
    return { data: [{ type: 'scattergl', mode: 'markers', x: pts.map((p) => p[0]), y: pts.map((p) => p[1]),
                      marker: { color: PALETTE[0], size: 6, opacity: 0.55 },
                      hovertemplate: `${chart.x} : %{x:,.2f}<br>${chart.y} : %{y:,.2f}<extra></extra>` }], layout }
  }
  return { data: [], layout }
}

/** Le graphique a-t-il quelque chose à afficher ? */
export function isEmptyChart(chart) {
  if (['bar', 'line', 'area', 'pie', 'donut'].includes(chart.type)) return !(chart.groups || []).length
  if (chart.type === 'histogram') return !(chart.bins || []).length
  if (chart.type === 'scatter') return !(chart.points || []).length
  return false
}
