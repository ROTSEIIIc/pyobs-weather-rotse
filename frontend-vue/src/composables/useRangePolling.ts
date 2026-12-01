import { onUnmounted, ref, watch, type Ref } from 'vue'
import { useTimeRange } from './useTimeRange'

/** [ROTSE patch] Like usePolling, but the fetcher gets the shared time range, a range change
 * refetches immediately (one timer at a time), and responses to superseded requests are
 * dropped so a slow 30-day query can't overwrite a newer zoomed one. */
export function useRangePolling<T>(
  fetcher: (r: { start: number; end: number }) => Promise<T>,
  intervalMs: number,
): { data: Ref<T | null>; error: Ref<Error | null>; loading: Ref<boolean> } {
  const { version, currentRange } = useTimeRange()
  const data = ref<T | null>(null) as Ref<T | null>
  const error = ref<Error | null>(null)
  const loading = ref(false)
  let timer: ReturnType<typeof setTimeout> | null = null
  let stopped = false
  let seq = 0

  async function refresh() {
    if (timer) clearTimeout(timer)
    timer = null
    const mine = ++seq
    loading.value = true
    try {
      const result = await fetcher(currentRange())
      if (mine !== seq) return
      data.value = result
      error.value = null
    } catch (e) {
      if (mine !== seq) return
      error.value = e as Error
    } finally {
      if (mine === seq) {
        loading.value = false
        if (!stopped) timer = setTimeout(refresh, intervalMs)
      }
    }
  }

  refresh()
  watch(version, () => refresh())

  onUnmounted(() => {
    stopped = true
    if (timer) clearTimeout(timer)
  })

  return { data, error, loading }
}
