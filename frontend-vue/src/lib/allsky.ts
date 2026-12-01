/** Helpers for the Allsky page. */

/** An image or sensor value older than this counts as stale (the image age is highlighted, the sensor value
 * hidden): allsky cameras and their analysis update every few minutes at most, and not at all for some of the day
 * (e.g. a cloud cover in twilight). */
export const ALLSKY_STALE_MS = 15 * 60_000

/** Human-readable age of a timestamp, e.g. "45 s ago", "12 min ago", "3.5 h ago". */
export function ageText(timeMs: number, nowMs: number): string {
  const s = Math.max(0, (nowMs - timeMs) / 1000)
  if (s < 90) return `${s.toFixed(0)} s ago`
  if (s < 5400) return `${(s / 60).toFixed(0)} min ago`
  if (s < 2 * 86400) return `${(s / 3600).toFixed(1)} h ago`
  return `${(s / 86400).toFixed(1)} d ago`
}

export function isStale(time: string | null | undefined, nowMs: number): boolean {
  if (!time) return true
  return nowMs - new Date(time).getTime() > ALLSKY_STALE_MS
}

/** Cache-busting counter that changes once per refresh period, so images reload together with the list. */
export function refreshStamp(nowMs: number, refreshSeconds: number): number {
  return Math.floor(nowMs / (Math.max(1, refreshSeconds) * 1000))
}

/** Index of the next (step 1) or previous (step -1) image in a list of ``count``, wrapping around. */
export function stepIndex(index: number, step: number, count: number): number {
  if (count <= 0) return 0
  return (((index + step) % count) + count) % count
}
