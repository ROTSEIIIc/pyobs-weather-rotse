import { describe, expect, it } from 'vitest'
import { utcTicks, utcTickLabel, withGaps } from './plot'

const H = 3600_000

describe('utcTicks', () => {
  it('puts 24 h ticks on round UT hours', () => {
    const min = Date.UTC(2026, 10, 8, 10, 3)
    const ticks = utcTicks(min, min + 24 * H)
    expect(ticks.length).toBeGreaterThan(6)
    expect(ticks.length).toBeLessThanOrEqual(12)
    for (const t of ticks) expect(new Date(t.value).getUTCMinutes()).toBe(0)
    expect(ticks[0].value).toBeGreaterThanOrEqual(min)
  })
  it('puts 30 d ticks on UT midnights', () => {
    const min = Date.UTC(2026, 9, 10, 10, 3)
    for (const t of utcTicks(min, min + 30 * 24 * H)) {
      expect(new Date(t.value).getUTCHours()).toBe(0)
    }
  })
})

describe('utcTickLabel', () => {
  it('formats in UT regardless of browser zone', () => {
    expect(utcTickLabel(Date.UTC(2026, 10, 9, 8, 0), 24 * H)).toBe('08:00')
    expect(utcTickLabel(Date.UTC(2026, 10, 9, 8, 0), 3 * 24 * H)).toBe('11-09 08:00')
  })
})

describe('withGaps', () => {
  it('breaks the line where points are too far apart', () => {
    const pts = [{ x: 0, y: 1 }, { x: 60_000, y: 2 }, { x: 600_000, y: 3 }]
    const out = withGaps(pts, 180_000)
    expect(out).toHaveLength(4)
    expect(out[2].y).toBeNull()
  })
})
