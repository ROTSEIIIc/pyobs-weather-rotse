import { describe, expect, it } from 'vitest'
import { sensorIcon } from './sensorIcon'

describe('sensorIcon', () => {
  it('has icons for cloud cover and the sky', () => {
    expect(sensorIcon('clouds')).toBe('bi-clouds')
    expect(sensorIcon('clouds_zen')).toBe('bi-cloud')
    expect(sensorIcon('lim_mag')).toBe('bi-stars')
    expect(sensorIcon('skymag')).toBe('bi-moon-stars')
  })
  it('falls back to a question mark for unknown codes', () => {
    expect(sensorIcon('nope')).toBe('bi-question-circle')
  })
})
