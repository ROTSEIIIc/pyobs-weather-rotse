// Helpers for the Forecast page (external pages embedded as iframes).

/** Host name of an embed URL, shown as its source ("embed.windy.com"); empty for an invalid URL. */
export function embedHost(url: string): string {
  try {
    return new URL(url).host
  } catch {
    return ''
  }
}

/** Frame height in px, kept within what the server allows (150-2000), the server default if missing. */
export function frameHeight(height: number | null | undefined): number {
  if (height === null || height === undefined || !Number.isFinite(height)) return 380
  return Math.min(2000, Math.max(150, Math.round(height)))
}

/** Only https embeds are shown: an http frame would be blocked in an https page anyway. */
export function isEmbeddable(url: string): boolean {
  try {
    return new URL(url).protocol === 'https:'
  } catch {
    return false
  }
}
