const ICONS: Record<string, string> = {
  temp: 'bi-thermometer-half',
  humid: 'bi-droplet-half',
  press: 'bi-speedometer2',
  windspeed: 'bi-wind',
  winddir: 'bi-compass',
  rain: 'bi-cloud-rain',
  skytemp: 'bi-cloud-haze2',
  sunalt: 'bi-sun',
  skymag: 'bi-moon-stars',
  // cloud cover (e.g. from an allsky camera): over the whole sky / at the zenith, and the limiting magnitude
  clouds: 'bi-clouds',
  clouds_zen: 'bi-cloud',
  lim_mag: 'bi-stars',
}

export function sensorIcon(code: string): string {
  return ICONS[code] ?? 'bi-question-circle'
}
