<script setup lang="ts">
// [ROTSE patch] time range controls shared by all plots on the overview page
import { computed, ref, watch } from 'vue'
import { PRESETS, useTimeRange } from '../composables/useTimeRange'
import { utcStamp } from '../lib/plot'

const range = useTimeRange()
const { state, canGoBack, isLive } = range

// <input type="datetime-local"> has no time zone; we treat its text as UT
function toInput(ms: number): string {
  return new Date(ms).toISOString().slice(0, 16)
}
function fromInput(v: string): number {
  return new Date(v + ':00Z').getTime()
}

const startInput = ref('')
const endInput = ref('')

function syncInputs() {
  const r = range.currentRange()
  startInput.value = toInput(r.start)
  endInput.value = toInput(r.end)
}
syncInputs()
watch(range.version, syncInputs)

const inputError = computed(() => {
  if (!startInput.value || !endInput.value) return ''
  return fromInput(endInput.value) > fromInput(startInput.value) ? '' : 'End must be after start'
})

function applyCustom() {
  if (inputError.value || !startInput.value || !endInput.value) return
  range.setCustom(fromInput(startInput.value), fromInput(endInput.value))
}

const shown = computed(() => {
  range.version.value // re-evaluate on change
  const r = range.currentRange()
  return `${utcStamp(r.start)} → ${utcStamp(r.end)} UT`
})
</script>

<template>
  <div class="range-toolbar mb-3">
    <div class="d-flex flex-wrap align-items-center gap-2">
      <div class="btn-group btn-group-sm" role="group" aria-label="Time range">
        <button
          v-for="p in PRESETS"
          :key="p.key"
          type="button"
          class="btn"
          :class="state.preset === p.key ? 'btn-primary' : 'btn-outline-secondary'"
          @click="range.setPreset(p.key)"
        >
          {{ p.label }}
        </button>
      </div>
      <button type="button" class="btn btn-sm btn-outline-secondary" :disabled="!canGoBack" @click="range.back()" title="Previous range">
        <i class="bi bi-arrow-counterclockwise"></i> Back
      </button>
      <button
        v-if="!isLive"
        type="button"
        class="btn btn-sm btn-outline-secondary"
        @click="range.setPreset('24h')"
        title="Back to the live last-24-hours view"
      >
        <i class="bi bi-broadcast"></i> Live
      </button>
      <span class="small" :class="isLive ? 'text-success' : 'text-muted'">
        <i class="bi" :class="isLive ? 'bi-circle-fill' : 'bi-pause-circle'" style="font-size: 0.6rem"></i>
        {{ isLive ? 'live' : 'fixed range' }}
      </span>
    </div>

    <form class="d-flex flex-wrap align-items-center gap-2 mt-2" @submit.prevent="applyCustom">
      <label class="small text-muted" for="range-start">From</label>
      <input id="range-start" v-model="startInput" type="datetime-local" class="form-control form-control-sm range-input" />
      <label class="small text-muted" for="range-end">to</label>
      <input id="range-end" v-model="endInput" type="datetime-local" class="form-control form-control-sm range-input" />
      <span class="small text-muted">UT</span>
      <button type="submit" class="btn btn-sm btn-outline-primary" :disabled="!!inputError">Show</button>
      <span v-if="inputError" class="small text-danger">{{ inputError }}</span>
    </form>

    <div class="small text-muted mt-2">
      {{ shown }} ·
      <strong>drag</strong> across a plot to zoom in, <strong>shift + drag</strong> to pan,
      <strong>ctrl + scroll</strong> or pinch to zoom; hover for exact values.
    </div>
  </div>
</template>

<style scoped>
.range-input {
  width: auto;
  max-width: 100%;
}
</style>
