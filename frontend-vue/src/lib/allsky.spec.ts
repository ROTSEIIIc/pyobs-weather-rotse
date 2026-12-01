import { describe, expect, it } from 'vitest'
import { ALLSKY_STALE_MS, ageText, isStale, refreshStamp, stepIndex } from './allsky'

describe('ageText', () => {
  const now = Date.parse('2026-11-13T12:00:00Z')
  it('uses seconds, minutes, hours, days', () => {
    expect(ageText(now - 30_000, now)).toBe('30 s ago')
    expect(ageText(now - 12 * 60_000, now)).toBe('12 min ago')
    expect(ageText(now - 3.5 * 3600_000, now)).toBe('3.5 h ago')
    expect(ageText(now - 3 * 86400_000, now)).toBe('3.0 d ago')
  })
  it('never goes negative for timestamps slightly in the future', () => {
    expect(ageText(now + 5000, now)).toBe('0 s ago')
  })
})

describe('isStale', () => {
  const now = Date.parse('2026-11-13T12:00:00Z')
  it('is stale without a time or when old', () => {
    expect(isStale(null, now)).toBe(true)
    expect(isStale(new Date(now - ALLSKY_STALE_MS - 1000).toISOString(), now)).toBe(true)
  })
  it('is fresh when recent', () => {
    expect(isStale(new Date(now - 60_000).toISOString(), now)).toBe(false)
  })
})

describe('refreshStamp', () => {
  it('changes once per refresh period', () => {
    expect(refreshStamp(59_999, 60)).toBe(refreshStamp(0, 60))
    expect(refreshStamp(60_000, 60)).toBe(refreshStamp(0, 60) + 1)
  })
})

describe('stepIndex', () => {
  it('wraps around in both directions', () => {
    expect(stepIndex(0, 1, 3)).toBe(1)
    expect(stepIndex(2, 1, 3)).toBe(0)
    expect(stepIndex(0, -1, 3)).toBe(2)
  })
  it('copes with an empty list', () => {
    expect(stepIndex(0, 1, 0)).toBe(0)
  })
})
