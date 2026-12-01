<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import Chart from '../lib/chart'
import { fetchJson } from '../api/client'
import { useRangePolling } from '../composables/useRangePolling'
import { rangeQuery, useTimeRange } from '../composables/useTimeRange'
import { useTheme } from '../composables/useTheme'
import { chartChromeColors } from '../lib/chartTheme'
import { localClock, timeScale, utcStamp, zoomOptions } from '../lib/plot'
import type { GoodWeatherResponse } from '../api/types'

// [ROTSE patch] follows the shared time range, zoom/pan, UT axis
const canvasRef = ref<HTMLCanvasElement | null>(null)
const { currentRange } = useTimeRange()
let lastRange = currentRange()
const { data } = useRangePolling<GoodWeatherResponse>((r) => {
  lastRange = r
  return fetchJson(`history/goodweather/?${rangeQuery(r)}`)
}, 60000)
const { theme } = useTheme()

let chart: Chart | null = null

function render(resp: GoodWeatherResponse | null) {
  if (!canvasRef.value || !resp) return

  const chrome = chartChromeColors()
  const sun = resp.sun.time.map((t, i) => ({ x: new Date(t).getTime(), y: resp.sun.alt[i] }))

  const annotations: Record<string, unknown>[] = []
  const changes = resp.changes
  changes.forEach((change, i) => {
    if (i === 0) {
      annotations.push({
        type: 'box',
        display: true,
        xScaleID: 'x',
        yScaleID: 'y',
        drawTime: 'beforeDatasetsDraw',
        borderWidth: 0,
        xMax: new Date(change.time).getTime(),
        backgroundColor: change.good ? 'rgba(255, 0, 0, 0.5)' : 'rgba(0, 255, 0, 0.5)',
      })
    }
    const ann: Record<string, unknown> = {
      type: 'box',
      display: true,
      xScaleID: 'x',
      yScaleID: 'y',
      drawTime: 'beforeDatasetsDraw',
      borderWidth: 0,
      xMin: new Date(change.time).getTime(),
      backgroundColor: change.good ? 'rgba(0, 255, 0, 0.5)' : 'rgba(255, 0, 0, 0.5)',
    }
    if (i + 1 < changes.length) ann.xMax = new Date(changes[i + 1].time).getTime()
    annotations.push(ann)
  })
  annotations.push({
    type: 'line',
    scaleID: 'y',
    value: 0,
    borderColor: chrome.muted,
    borderWidth: 1,
  })

  const { start, end } = lastRange
  const datasets = [
    {
      label: '',
      data: sun,
      backgroundColor: 'rgba(255, 255, 100, 0.5)',
      borderColor: 'rgba(255, 255, 100, 1)',
      pointRadius: 0,
      fill: false,
      tension: 0.2,
    },
  ]

  if (!chart) {
    chart = new Chart(canvasRef.value, {
      type: 'line',
      data: { datasets },
      options: {
        animation: false,
        maintainAspectRatio: false,
        interaction: { mode: 'nearest', axis: 'x', intersect: false },
        plugins: {
          legend: { display: false },
          tooltip: {
            ...chrome.tooltip,
            callbacks: {
              title: (items) => (items.length ? `${utcStamp(items[0].parsed.x ?? 0)} UT  (${localClock(items[0].parsed.x ?? 0)} local)` : ''),
              label: (item) => `Sun altitude: ${item.parsed.y?.toFixed(1)}°`,
            },
          },
          annotation: { annotations },
          zoom: zoomOptions(),
        },
        scales: {
          x: timeScale(start, end, chrome),
          y: {
            title: { display: true, text: 'Sun alt [°] / good', color: chrome.muted },
            grid: { color: chrome.grid },
            ticks: { color: chrome.muted },
          },
        },
      },
    })
  } else {
    chart.data.datasets = datasets
    chart.options.plugins!.annotation!.annotations = annotations as never
    chart.options.scales!.x = timeScale(start, end, chrome) as never
    chart.update('none')
  }
}

watch(data, (v) => render(v), { immediate: true })

// theme change alone doesn't touch `data`, and scale/plugin colors are baked in at chart
// creation — simplest correct fix is to recreate the chart rather than patch every option
watch(theme, () => {
  chart?.destroy()
  chart = null
  render(data.value)
})

onBeforeUnmount(() => {
  chart?.destroy()
  chart = null
})
</script>

<template>
  <div class="chart-wrapper">
    <canvas ref="canvasRef"></canvas>
  </div>
</template>
