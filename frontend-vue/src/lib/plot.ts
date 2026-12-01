// [ROTSE patch] Shared bits for the time-series plots: UT tick labels, zoom/pan wired to the
// shared time range, and gap detection.
import type { Chart as ChartType } from 'chart.js'
import { useTimeRange } from '../composables/useTimeRange'

function pad(n: number): string {
  return String(n).padStart(2, '0')
}

/** "2026-11-09 08:23:30" in UT. */
export function utcStamp(ms: number, seconds = false): string {
  const d = new Date(ms)
  const s = `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())} ${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}`
  return seconds ? `${s}:${pad(d.getUTCSeconds())}` : s
}

/** "10:23" in the browser's local time zone. */
export function localClock(ms: number): string {
  const d = new Date(ms)
  return `${pad(d.getHours())}:${pad(d.getMinutes())}`
}

/** Tick label in UT. chartjs-adapter-date-fns formats in the browser's zone, which made the old
 * "Time [UT]" axis show local time; format the tick value ourselves instead. */
export function utcTickLabel(ms: number, spanMs: number): string {
  const d = new Date(ms)
  const hm = `${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}`
  if (spanMs <= 36 * 3600_000) return hm
  const md = `${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}`
  return spanMs <= 10 * 86400_000 ? `${md} ${hm}` : md
}

/** "12 s ago", "3 min ago", "2.5 h ago". */
export function ago(ms: number, now: number): string {
  const s = Math.max(0, (now - ms) / 1000)
  if (s < 90) return `${s.toFixed(0)} s ago`
  if (s < 5400) return `${(s / 60).toFixed(0)} min ago`
  if (s < 2 * 86400) return `${(s / 3600).toFixed(1)} h ago`
  return `${(s / 86400).toFixed(1)} d ago`
}

export function formatWindow(s: number): string {
  if (s < 3600) return `${s / 60} min`
  if (s < 86400) return `${s / 3600} h`
  return `${s / 86400} d`
}

/** Insert a null point wherever consecutive points are further apart than `maxGapMs`, so the line
 * breaks at missing data instead of drawing straight across it. */
export function withGaps<T extends { x: number }>(points: T[], maxGapMs: number): (T | { x: number; y: null })[] {
  const out: (T | { x: number; y: null })[] = []
  for (let i = 0; i < points.length; i++) {
    if (i > 0 && points[i].x - points[i - 1].x > maxGapMs) {
      out.push({ x: points[i - 1].x + 1, y: null })
    }
    out.push(points[i])
  }
  return out
}

const TICK_STEPS_MIN = [5, 10, 15, 30, 60, 120, 180, 360, 720, 1440, 2880, 4320, 10080]

/** Ticks on round UT times (every 5 min … 1 week), aiming for about `target` ticks. Chart.js'
 * own time ticks start at the axis minimum and so landed on odd times like 10:03, 10:59. */
export function utcTicks(min: number, max: number, target = 12): { value: number }[] {
  const spanMin = (max - min) / 60_000
  const step = TICK_STEPS_MIN.find((s) => spanMin / s <= target) ?? TICK_STEPS_MIN[TICK_STEPS_MIN.length - 1]
  const stepMs = step * 60_000
  // weeks: align to Monday 00:00 UT (epoch was a Thursday)
  const offset = step === 10080 ? 4 * 86400_000 : 0
  const ticks: { value: number }[] = []
  for (let t = Math.ceil((min - offset) / stepMs) * stepMs + offset; t <= max; t += stepMs) ticks.push({ value: t })
  return ticks
}

/** Time x-axis for [start, end] with UT labels. */
export function timeScale(start: number, end: number, chrome: { muted: string; grid: string }) {
  return {
    type: 'time' as const,
    min: start,
    max: end,
    title: { display: true, text: 'Time [UT]', color: chrome.muted },
    grid: { color: chrome.grid },
    afterBuildTicks: (scale: { min: number; max: number; ticks: { value: number }[] }) => {
      scale.ticks = utcTicks(scale.min, scale.max)
    },
    ticks: {
      color: chrome.muted,
      maxRotation: 0,
      autoSkip: false,
      callback: (value: string | number) => utcTickLabel(Number(value), end - start),
    },
  }
}

/** chartjs-plugin-zoom options: drag a box to zoom, ctrl+wheel / pinch to zoom, shift+drag to
 * pan. Every finished gesture becomes the new shared range (debounced for wheel/pinch, which
 * fire continuously), and the plots refetch at a resolution matching the new range. */
export function zoomOptions() {
  const range = useTimeRange()
  let timer: ReturnType<typeof setTimeout> | null = null

  function commit(chart: ChartType, delay: number) {
    if (timer) clearTimeout(timer)
    timer = setTimeout(() => {
      const x = chart.scales.x
      range.setCustom(x.min, x.max)
    }, delay)
  }

  return {
    limits: { x: { minRange: 600_000 } },
    zoom: {
      mode: 'x' as const,
      drag: { enabled: true, threshold: 8, backgroundColor: 'rgba(54, 162, 235, 0.15)', borderColor: 'rgba(54, 162, 235, 0.6)', borderWidth: 1 },
      wheel: { enabled: true, modifierKey: 'ctrl' as const },
      pinch: { enabled: true },
      onZoomComplete: ({ chart }: { chart: ChartType }) => commit(chart, 400),
    },
    pan: {
      enabled: true,
      mode: 'x' as const,
      modifierKey: 'shift' as const,
      onPanComplete: ({ chart }: { chart: ChartType }) => commit(chart, 0),
    },
  }
}
