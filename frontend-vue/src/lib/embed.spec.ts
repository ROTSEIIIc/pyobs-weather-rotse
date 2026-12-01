import { describe, expect, it } from 'vitest'
import { embedHost, frameHeight, isEmbeddable } from './embed'

describe('embedHost', () => {
  it('returns the host of a URL', () => {
    expect(embedHost('https://embed.windy.com/embed.html?lat=-23')).toBe('embed.windy.com')
  })
  it('is empty for an invalid URL', () => {
    expect(embedHost('not a url')).toBe('')
  })
})

describe('frameHeight', () => {
  it('keeps heights in range', () => {
    expect(frameHeight(600)).toBe(600)
    expect(frameHeight(20)).toBe(150)
    expect(frameHeight(5000)).toBe(2000)
  })
  it('falls back to 380', () => {
    expect(frameHeight(null)).toBe(380)
    expect(frameHeight(undefined)).toBe(380)
    expect(frameHeight(Number.NaN)).toBe(380)
  })
})

describe('isEmbeddable', () => {
  it('accepts https only', () => {
    expect(isEmbeddable('https://example.com/')).toBe(true)
    expect(isEmbeddable('http://example.com/')).toBe(false)
    expect(isEmbeddable('javascript:alert(1)')).toBe(false)
    expect(isEmbeddable('nonsense')).toBe(false)
  })
})
