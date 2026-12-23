import createPlotlyComponent from 'react-plotly.js/factory'
import Plotly from 'plotly.js-basic-dist-min'

// Compatibilité ESM/CJS selon le bundler.
const factory = createPlotlyComponent.default || createPlotlyComponent
export default factory(Plotly.default || Plotly)
