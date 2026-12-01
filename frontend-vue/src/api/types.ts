export interface SensorTypeInfo {
  code: string
  name: string
  unit: string
}

export interface ConfigResponse {
  site: string
  title: string
  root_url: string
  version: string
  value_types: SensorTypeInfo[]
  plot_types: SensorTypeInfo[]
  location: {
    longitude: string
    latitude: string
    elevation: number
  }
  keycloak_enabled: boolean
  allsky_enabled: boolean
  forecast_enabled: boolean
}

export interface MeResponse {
  authenticated: boolean
  username: string | null
}

export interface StationInfo {
  code: string
  name: string
  history: boolean
}

export interface CurrentResponse {
  time: string | null
  good: boolean
  sensors: Record<string, { good: boolean | null; value: number | null }>
}

export interface SensorRow {
  station_code: string
  station_name: string
  type_code: string
  type_name: string
  unit: string
  value: number | null
  /** [ROTSE patch] time of the latest value (null if none in the last 5 min) */
  time?: string | null
  good: boolean | null
  since: string | null
  good_since: string | null
  bad_since: string | null
  delay_good: number
  delay_bad: number
  limits: HistoryArea[]
}

export interface HistoryPoint {
  time: string
  value: number | null
  min: number | null
  max: number | null
}

export interface HistoryStation {
  code: string
  name: string
  color: string
  data: HistoryPoint[]
}

export interface HistoryArea {
  type: 'danger' | 'warning'
  min?: number
  max?: number
}

export interface HistoryResponse {
  stations: HistoryStation[]
  areas: HistoryArea[]
  // [ROTSE patch]
  start?: string
  end?: string
  window_s?: number
}

export interface TimelineResponse {
  time: string
  events: string[]
}

export interface GoodWeatherResponse {
  changes: { time: string; good: boolean }[]
  sun: { time: string[]; alt: number[] }
}

// api/allsky/
export interface AllskySensor {
  station: string
  station_name: string
  code: string
  name: string
  unit: string
  latest: { time: string; value: number | null } | null
}

export interface AllskyImageInfo {
  id: number
  name: string
}

export interface AllskyCamera {
  code: string
  name: string
  link: string | null
  description: string
  images: AllskyImageInfo[]
  /** newest Last-Modified among the camera's images (ISO, UTC), null if unknown */
  last_image: string | null
  sensor: AllskySensor | null
}

export interface AllskyResponse {
  refresh_seconds: number
  cameras: AllskyCamera[]
}

// api/forecast/
export interface ForecastEmbed {
  id: number
  name: string
  /** embed/widget URL, loaded in an iframe straight from the provider */
  url: string
  /** page opened by the "open" link (the embed URL if none was configured) */
  link: string
  height: number
  /** use the full width instead of sharing a row with another embed */
  full_width: boolean
  description: string
}

export interface ForecastResponse {
  embeds: ForecastEmbed[]
}
