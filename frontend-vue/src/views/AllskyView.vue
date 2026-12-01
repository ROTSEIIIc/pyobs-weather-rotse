<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { apiUrl, fetchJson } from '../api/client'
import { usePolling } from '../composables/usePolling'
import { datetimeUtc, formatValue } from '../lib/format'
import { ageText, isStale, refreshStamp, stepIndex } from '../lib/allsky'
import type { AllskyCamera, AllskyImageInfo, AllskyResponse } from '../api/types'

const { data, error } = usePolling<AllskyResponse>(() => fetchJson('allsky/'), 60_000)

const now = ref(Date.now())
const clock = setInterval(() => (now.value = Date.now()), 1000)
onUnmounted(() => clearInterval(clock))

// reload the images whenever the server may have fetched new ones
const stamp = computed(() => refreshStamp(now.value, data.value?.refresh_seconds ?? 60))
function imageUrl(cam: AllskyCamera, image: AllskyImageInfo): string {
  return apiUrl(`allsky/${encodeURIComponent(cam.code)}/images/${image.id}/?t=${stamp.value}`)
}

// images that failed to load, by id
const broken = ref<Record<number, boolean>>({})
function setBroken(id: number, value: boolean) {
  if (Boolean(broken.value[id]) !== value) broken.value = { ...broken.value, [id]: value }
}

// lightbox: one image of one camera, large; arrows/buttons step through that camera's images
const open = ref<{ cam: AllskyCamera; index: number } | null>(null)
const openImage = computed(() => (open.value ? open.value.cam.images[open.value.index] : null))
function show(cam: AllskyCamera, index: number) {
  open.value = { cam, index }
}
function step(by: number) {
  if (open.value) open.value = { ...open.value, index: stepIndex(open.value.index, by, open.value.cam.images.length) }
}
function close() {
  open.value = null
}
function onKey(e: KeyboardEvent) {
  if (!open.value) return
  if (e.key === 'Escape') close()
  else if (e.key === 'ArrowRight') step(1)
  else if (e.key === 'ArrowLeft') step(-1)
}
onMounted(() => window.addEventListener('keydown', onKey))
onUnmounted(() => window.removeEventListener('keydown', onKey))
</script>

<template>
  <div>
    <h4 class="mb-1">Allsky cameras</h4>
    <p class="text-muted small mb-3">
      Latest images of each camera, refreshed every {{ data?.refresh_seconds ?? 60 }} s. Click an image to enlarge it.
    </p>
    <div v-if="error" class="alert alert-warning">Could not load the cameras: {{ error.message }}</div>
    <div v-for="cam in data?.cameras ?? []" :key="cam.code" class="card mb-4">
      <div class="card-header d-flex flex-wrap align-items-center gap-2">
        <i class="bi bi-camera"></i>
        <span class="fw-semibold">{{ cam.name }}</span>
        <span
          v-if="cam.last_image"
          class="small ms-2"
          :class="isStale(cam.last_image, now) ? 'text-warning' : 'text-muted'"
          :title="datetimeUtc(cam.last_image)"
        >
          Last image {{ ageText(new Date(cam.last_image).getTime(), now) }}
        </span>
        <span
          v-if="cam.sensor?.latest && !isStale(cam.sensor.latest.time, now)"
          class="ms-2"
          :title="`${cam.sensor.station_name}, ${datetimeUtc(cam.sensor.latest.time)}`"
        >
          {{ cam.sensor.name }}
          <span class="fw-semibold">{{ formatValue(cam.sensor.latest.value) }} {{ cam.sensor.unit }}</span>
        </span>
        <a v-if="cam.link" :href="cam.link" target="_blank" rel="noopener" class="ms-auto small">
          camera page <i class="bi bi-box-arrow-up-right"></i>
        </a>
      </div>
      <div class="card-body">
        <div class="row g-3">
          <div v-for="(image, index) in cam.images" :key="image.id" class="col-12 col-md-6">
            <div class="small text-muted mb-1">{{ image.name }}</div>
            <div class="allsky-tile rounded border">
              <div v-if="broken[image.id]" class="text-muted small text-center p-3">Image not available</div>
              <img
                v-show="!broken[image.id]"
                :src="imageUrl(cam, image)"
                :alt="`${cam.name}: ${image.name}`"
                role="button"
                @click="show(cam, index)"
                @error="setBroken(image.id, true)"
                @load="setBroken(image.id, false)"
              />
            </div>
          </div>
        </div>
        <p v-if="!cam.images.length" class="text-muted small mb-0">No images configured for this camera.</p>
        <p v-if="cam.description" class="text-muted small mt-2 mb-0" style="white-space: pre-line">
          {{ cam.description }}
        </p>
      </div>
    </div>
    <p v-if="data && !data.cameras.length" class="text-muted">No allsky cameras configured (see the admin).</p>

    <div v-if="open && openImage" class="allsky-lightbox" role="dialog" aria-modal="true" @click.self="close">
      <div class="allsky-lightbox-bar">
        <span class="fw-semibold">{{ open.cam.name }}: {{ openImage.name }}</span>
        <span class="text-muted small ms-2">{{ open.index + 1 }} / {{ open.cam.images.length }}</span>
        <a :href="imageUrl(open.cam, openImage)" target="_blank" rel="noopener" class="ms-auto small me-3">
          open <i class="bi bi-box-arrow-up-right"></i>
        </a>
        <button type="button" class="btn btn-sm btn-outline-light" aria-label="Close" @click="close">
          <i class="bi bi-x-lg"></i>
        </button>
      </div>
      <button
        v-if="open.cam.images.length > 1"
        type="button"
        class="allsky-lightbox-nav start-0 btn btn-outline-light"
        aria-label="Previous image"
        @click="step(-1)"
      >
        <i class="bi bi-chevron-left"></i>
      </button>
      <img :src="imageUrl(open.cam, openImage)" :alt="`${open.cam.name}: ${openImage.name}`" @click.self="close" />
      <button
        v-if="open.cam.images.length > 1"
        type="button"
        class="allsky-lightbox-nav end-0 btn btn-outline-light"
        aria-label="Next image"
        @click="step(1)"
      >
        <i class="bi bi-chevron-right"></i>
      </button>
    </div>
  </div>
</template>

<style scoped>
/* every image in the same box, whatever its shape */
.allsky-tile {
  aspect-ratio: 1 / 1;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  background: #000;
}
/* fill the tile, scaling up or down (cameras serve images of any size) without distorting them */
.allsky-tile img {
  width: 100%;
  height: 100%;
  object-fit: contain;
  cursor: zoom-in;
}
.allsky-lightbox {
  position: fixed;
  inset: 0;
  z-index: 2000;
  background: rgba(0, 0, 0, 0.92);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 3.5rem 4rem 1rem;
}
.allsky-lightbox img {
  width: 100%;
  height: 100%;
  object-fit: contain;
}
.allsky-lightbox-bar {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  display: flex;
  align-items: center;
  padding: 0.6rem 1rem;
  color: #eee;
}
.allsky-lightbox-nav {
  position: absolute;
  top: 50%;
  transform: translateY(-50%);
  margin: 0 0.75rem;
}
</style>
