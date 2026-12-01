<script setup lang="ts">
// [ROTSE patch] shared time range, zoom/pan, UT axis, tooltips with timestamps and min/max,
// gaps shown as breaks, and a status line per station (latest value, its time, age, good/bad).
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import Chart from '../lib/chart'
import { fetchJson } from '../api/client'
import { useRangePolling } from '../composables/useRangePolling'
import { rangeQuery, useTimeRange } from '../composables/useTimeRange'
import { useTheme } from '../composables/useTheme'
import { adaptToSurface, cssVar, withAlpha } from '../lib/color'
import { chartChromeColors } from '../lib/chartTheme'
import { formatValue, goodClass } from '../lib/format'
import { ago, formatWindow, localClock, timeScale, utcStamp, withGaps, zoomOptions } from '../lib/plot'
import type { HistoryResponse, SensorRow } from '../api/types'

const props = defineProps<{ typeCode: string; label: string; unit: string; status: SensorRow[]; now: number }>()

const STALE_MS = 3 * 60_000

const canvasRef = ref<HTMLCanvasElement | null>(null)
const { currentRange } = useTimeRange()
const { data, error, loading } = useRangePolling<HistoryResponse>(
  (r) => fetchJson(`history/${props.typeCode}/?${rangeQuery(r)}`),
  60000,
)
const { theme } = useTheme()

let chart: Chart | null = null

interface Pt {
  x: number
  y: number | null
  min: number | null
  max: number | null
}

const unitSuffix = computed(() => (props.unit ? ` ${props.unit}` : ''))

const stationStatus = computed(() =>
  props.status
    .filter((s) => s.type_code === props.typeCode && s.station_code !== 'average')
    .map((s) => {
      const t = s.time ? new Date(s.time).getTime() : null
      const stale = t === null || props.now - t > STALE_MS
      return { row: s, t, stale }
    }),
)

const windowLabel = computed(() => {
  const w = data.value?.window_s
  return w ? formatWindow(w) : ''
})

function fmtNum(v: number | null | undefined): string {
  return v === null || v === undefined ? '–' : String(Number(v.toFixed(2)))
}

function render(resp: HistoryResponse | null) {
  if (!canvasRef.value || !resp) return

  const surfaceBg = cssVar('--pyobs-surface-bg', '#ffffff')
  const chrome = chartChromeColors()
  const start = resp.start ? new Date(resp.start).getTime() : currentRange().start
  const end = resp.end ? new Date(resp.end).getTime() : currentRange().end
  const windowMs = (resp.window_s ?? 60) * 1000
  const maxGap = Math.max(3 * 60_000, 2.5 * windowMs)

  const datasets = resp.stations.flatMap((station) => {
    const pts: Pt[] = station.data.map((p) => ({ x: new Date(p.time).getTime(), y: p.value, min: p.min, max: p.max }))
    const mean = withGaps(pts, maxGap)
    const min = withGaps(pts.map((p) => ({ x: p.x, y: p.min })), maxGap)
    const max = withGaps(pts.map((p) => ({ x: p.x, y: p.max })), maxGap)
    const color = adaptToSurface(station.color, surfaceBg)
    const few = pts.length < 150
    return [
      { label: '', data: min, borderWidth: 0, backgroundColor: 'transparent', pointRadius: 0, pointHitRadius: 0, fill: false, spanGaps: false },
      { label: '', data: max, borderWidth: 0, backgroundColor: withAlpha(color, 0.12), pointRadius: 0, pointHitRadius: 0, fill: '-1', spanGaps: false },
      {
        label: station.name,
        data: mean,
        borderColor: withAlpha(color, 0.8),
        backgroundColor: color,
        borderWidth: 1.5,
        pointRadius: few ? 2 : 0,
        pointHoverRadius: 4,
        pointHitRadius: 6,
        fill: false,
        tension: 0,
        spanGaps: false,
      },
    ]
  })

  const annotations = resp.areas.map((area) => {
    const ann: Record<string, unknown> = {
      type: 'box',
      display: true,
      yScaleID: 'y',
      drawTime: 'beforeDatasetsDraw',
      borderWidth: 0,
      backgroundColor: area.type === 'danger' ? 'rgba(255, 0, 0, 0.1)' : 'rgba(255, 255, 0, 0.1)',
    }
    if (area.min !== undefined) ann.yMin = area.min
    if (area.max !== undefined) ann.yMax = area.max
    return ann
  })

  const unit = unitSuffix.value
  const winS = resp.window_s ?? 60

  if (!chart) {
    chart = new Chart(canvasRef.value, {
      type: 'line',
      data: { datasets: datasets as never },
      options: {
        animation: false,
        maintainAspectRatio: false,
        parsing: false,
        normalized: true,
        interaction: { mode: 'nearest', axis: 'x', intersect: false },
        plugins: {
          legend: {
            position: 'top',
            align: 'end',
            labels: { filter: (item) => item.text !== '', color: chrome.text },
          },
          tooltip: {
            ...chrome.tooltip,
            filter: (item) => item.dataset.label !== '' && item.parsed.y !== null,
            callbacks: {
              title: (items) => {
                if (!items.length) return ''
                const x = items[0].parsed.x ?? 0
                return `${utcStamp(x)} UT  (${localClock(x)} local)`
              },
              label: (item) => `${item.dataset.label}: ${fmtNum(item.parsed.y)}${unit}`,
              afterLabel: (item) => {
                const raw = item.raw as Pt
                const span = winS > 60 ? `${formatWindow(winS)} window` : '1 min average'
                if (raw.min === null || raw.max === null) return span
                return `min ${fmtNum(raw.min)} / max ${fmtNum(raw.max)}${unit}  (${span})`
              },
            },
          },
          annotation: { annotations },
          zoom: zoomOptions(),
        },
        scales: {
          x: timeScale(start, end, chrome),
          y: {
            title: { display: true, text: props.unit ? `${props.label} [${props.unit}]` : props.label, color: chrome.muted },
            grid: { color: chrome.grid },
            ticks: { color: chrome.muted },
          },
        },
      },
    })
  } else {
    chart.data.datasets = datasets as never
    chart.options.plugins!.annotation!.annotations = annotations as never
    chart.options.scales!.x = timeScale(start, end, chrome) as never
    chart.update('none')
  }
}

watch(data, (v) => render(v), { immediate: true })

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
  <div class="plot-card">
    <div class="d-flex flex-wrap align-items-baseline gap-2 mb-1">
      <span class="fw-semibold">{{ label }}</span>
      <span v-if="unit" class="text-muted small">[{{ unit }}]</span>
      <span v-if="loading" class="spinner-border spinner-border-sm text-secondary" role="status" style="width: 0.8rem; height: 0.8rem"></span>
      <span v-if="windowLabel" class="text-muted small ms-auto" title="Each plotted point averages this much time; zoom in for finer resolution">
        resolution {{ windowLabel }}
      </span>
    </div>
    <div v-for="s in stationStatus" :key="s.row.station_code" class="plot-status small d-flex flex-wrap gap-2">
      <span class="text-muted">{{ s.row.station_name }}</span>
      <span class="fw-semibold" :class="s.stale ? 'sensor-unknown' : goodClass(s.row.good)">
        {{ formatValue(s.row.value) }}{{ unitSuffix }}
      </span>
      <span v-if="s.t !== null" :class="s.stale ? 'text-danger fw-semibold' : 'text-muted'">
        {{ utcStamp(s.t, true) }} UT · {{ ago(s.t, now) }}<template v-if="s.stale"> · STALE</template>
      </span>
      <span v-else class="text-danger fw-semibold">no data in last 5 min</span>
      <span class="text-muted">
        · status:
        <span :class="goodClass(s.row.good)">{{ s.row.good === null ? 'not evaluated' : s.row.good ? 'good' : 'bad' }}</span>
      </span>
    </div>
    <div v-if="error" class="small text-danger">Failed to load: {{ error.message }}</div>
    <div class="chart-wrapper">
      <canvas ref="canvasRef"></canvas>
    </div>
  </div>
</template>
