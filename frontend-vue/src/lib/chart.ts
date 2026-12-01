import Chart from 'chart.js/auto'
import annotationPlugin from 'chartjs-plugin-annotation'
import zoomPlugin from 'chartjs-plugin-zoom' // [ROTSE patch]
import 'chartjs-adapter-date-fns'

Chart.register(annotationPlugin, zoomPlugin)

export default Chart
