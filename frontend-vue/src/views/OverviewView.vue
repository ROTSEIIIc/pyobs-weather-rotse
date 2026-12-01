<script setup lang="ts">
import { onUnmounted, ref } from 'vue'
import { fetchJson } from '../api/client'
import { useConfig } from '../composables/useConfig'
import { usePolling } from '../composables/usePolling'
import DayNightTimeline from '../components/DayNightTimeline.vue'
import GoodWeatherChart from '../components/GoodWeatherChart.vue'
import RangeToolbar from '../components/RangeToolbar.vue'
import SensorPlot from '../components/SensorPlot.vue'
import type { SensorRow } from '../api/types'

const { config, error, load } = useConfig()

// [ROTSE patch] one poll of the per-sensor status for all plots, and a 1 s clock for "x s ago"
const { data: sensors } = usePolling<SensorRow[]>(() => fetchJson('sensors/'), 15000)
const now = ref(Date.now())
const clock = setInterval(() => (now.value = Date.now()), 1000)
onUnmounted(() => clearInterval(clock))
</script>

<template>
  <div v-if="error" class="alert alert-danger d-flex justify-content-between align-items-center">
    <span>Failed to load configuration: {{ error.message }}</span>
    <button type="button" class="btn btn-sm btn-outline-danger" @click="load">Retry</button>
  </div>
  <div v-else-if="config">
    <div class="d-flex justify-content-between align-items-center mb-4">
      <div>
        <h4 class="mb-0">{{ config.site }}</h4>
        <div class="text-muted small">
          {{ config.location.longitude }}, {{ config.location.latitude }},
          {{ config.location.elevation.toFixed(0) }}m
        </div>
      </div>
    </div>

    <div class="mb-4">
      <DayNightTimeline />
    </div>

    <h5>Plots</h5>
    <RangeToolbar />

    <div class="mb-4">
      <GoodWeatherChart />
    </div>

    <div v-for="type in config.plot_types" :key="type.code" class="mb-4">
      <SensorPlot :type-code="type.code" :label="type.name" :unit="type.unit" :status="sensors ?? []" :now="now" />
    </div>
  </div>
  <div v-else class="text-muted">Loading…</div>
</template>
