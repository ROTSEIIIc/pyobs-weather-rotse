import { computed, ref } from 'vue'

/** [ROTSE patch] One time range shared by every plot on the overview page.
 *
 * A preset ("last 24h") is "live": its end follows the clock, so polling keeps the plots current.
 * Zooming/panning a plot or entering dates switches to a fixed custom range, and the previous
 * ranges are kept on a small stack for "Back". */

export interface Preset {
  key: string
  label: string
  hours: number
}

export const PRESETS: Preset[] = [
  { key: '6h', label: '6 h', hours: 6 },
  { key: '24h', label: '24 h', hours: 24 },
  { key: '3d', label: '3 d', hours: 72 },
  { key: '7d', label: '7 d', hours: 168 },
  { key: '30d', label: '30 d', hours: 720 },
]

interface RangeState {
  preset: string | null // null = custom
  start: number // ms, only used when custom
  end: number
}

const STORAGE_KEY = 'pyobs-weather-range-preset'

function storedPreset(): string {
  try {
    const v = localStorage.getItem(STORAGE_KEY)
    if (v && PRESETS.some((p) => p.key === v)) return v
  } catch {
    /* storage unavailable */
  }
  return '24h'
}

const state = ref<RangeState>({ preset: storedPreset(), start: 0, end: 0 })
const history = ref<RangeState[]>([])
// bumped on every change so plots can refetch immediately instead of waiting for the next poll
const version = ref(0)

function push(next: RangeState) {
  history.value = [...history.value.slice(-19), { ...state.value }]
  state.value = next
  version.value++
}

/** Current [start, end] in ms. For a live preset this is evaluated against "now" on each call. */
function currentRange(): { start: number; end: number } {
  const s = state.value
  if (s.preset) {
    const p = PRESETS.find((x) => x.key === s.preset) ?? PRESETS[1]
    const end = Date.now()
    return { start: end - p.hours * 3600_000, end }
  }
  return { start: s.start, end: s.end }
}

export function useTimeRange() {
  return {
    state,
    version,
    canGoBack: computed(() => history.value.length > 0),
    isLive: computed(() => state.value.preset !== null),
    currentRange,
    setPreset(key: string) {
      try {
        localStorage.setItem(STORAGE_KEY, key)
      } catch {
        /* ignore */
      }
      push({ preset: key, start: 0, end: 0 })
    },
    setCustom(start: number, end: number) {
      if (!(end > start)) return
      // don't zoom below 10 minutes, the data is 1-minute averages
      if (end - start < 600_000) {
        const mid = (start + end) / 2
        start = mid - 300_000
        end = mid + 300_000
      }
      push({ preset: null, start: Math.round(start), end: Math.round(end) })
    },
    back() {
      const prev = history.value[history.value.length - 1]
      if (!prev) return
      history.value = history.value.slice(0, -1)
      state.value = prev
      version.value++
    },
  }
}

/** Query string for the history/goodweather endpoints. */
export function rangeQuery(r: { start: number; end: number }): string {
  const iso = (ms: number) => new Date(ms).toISOString().replace(/\.\d{3}Z$/, 'Z')
  return new URLSearchParams({ start: iso(r.start), end: iso(r.end) }).toString()
}
