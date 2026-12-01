<script setup lang="ts">
import { onUnmounted, ref } from 'vue'
import { fetchJson } from '../api/client'
import { usePolling } from '../composables/usePolling'
import { formatValue, goodClass, datetimeUtc, delayComment, limitText, limitClass } from '../lib/format'
import { ago } from '../lib/plot'
import { sensorIcon } from '../lib/sensorIcon'
import type { SensorRow } from '../api/types'

const { data: sensors } = usePolling<SensorRow[]>(() => fetchJson('sensors/'), 10000)

// [ROTSE patch] age of each sensor's latest value
const STALE_MS = 3 * 60_000
const now = ref(Date.now())
const clock = setInterval(() => (now.value = Date.now()), 1000)
onUnmounted(() => clearInterval(clock))
function lastMs(s: SensorRow): number | null {
  return s.time ? new Date(s.time).getTime() : null
}
function isStale(s: SensorRow): boolean {
  const t = lastMs(s)
  return t === null || now.value - t > STALE_MS
}
</script>

<template>
  <div>
    <h4 class="mb-3">Sensor status</h4>
    <div class="table-responsive">
      <table class="table table-striped table-hover align-middle">
        <thead>
          <tr>
            <th>Station</th>
            <th>Sensor</th>
            <th>Limits</th>
            <th>Value</th>
            <th>Last value at</th>
            <th>Good</th>
            <th>Good/bad since</th>
            <th>Comment</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="sensor in sensors ?? []" :key="sensor.station_code + sensor.type_code" :class="goodClass(sensor.good)">
            <td>{{ sensor.station_name }}</td>
            <td>
              <span class="d-inline-flex align-items-center gap-2">
                <i class="bi value-icon" :class="sensorIcon(sensor.type_code)"></i>
                {{ sensor.type_name }}
              </span>
            </td>
            <td class="text-nowrap">
              <span v-if="sensor.limits.length">
                <span v-for="(limit, i) in sensor.limits" :key="i" class="me-2" :class="limitClass(limit)">
                  {{ limitText(limit, sensor.unit) }}
                </span>
              </span>
              <span v-else class="text-muted">–</span>
            </td>
            <td class="text-nowrap">
              <strong>{{ formatValue(sensor.value) }}</strong>
              <small v-if="sensor.value !== null">{{ sensor.unit }}</small>
            </td>
            <td class="text-nowrap" :class="isStale(sensor) ? 'text-danger fw-semibold' : ''">
              <template v-if="lastMs(sensor) !== null">
                {{ datetimeUtc(sensor.time ?? null) }} UT
                <small class="d-block" :class="isStale(sensor) ? '' : 'text-muted'">
                  {{ ago(lastMs(sensor)!, now) }}<template v-if="isStale(sensor)"> · STALE</template>
                </small>
              </template>
              <template v-else>none in last 5 min</template>
            </td>
            <td>{{ sensor.good === null ? '–' : sensor.good ? 'yes' : 'no' }}</td>
            <td class="text-nowrap">{{ datetimeUtc(sensor.since) }}</td>
            <td class="text-nowrap">{{ delayComment(sensor) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
