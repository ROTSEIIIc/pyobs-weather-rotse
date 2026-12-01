<script setup lang="ts">
import { fetchJson } from '../api/client'
import { usePolling } from '../composables/usePolling'
import { embedHost, frameHeight, isEmbeddable } from '../lib/embed'
import type { ForecastResponse } from '../api/types'

// the list rarely changes; the embeds refresh themselves
const { data, error } = usePolling<ForecastResponse>(() => fetchJson('forecast/'), 300_000)
</script>

<template>
  <div>
    <h4 class="mb-1">Forecast</h4>
    <p class="text-muted small mb-3">
      Forecasts from external providers, loaded by your browser from their sites. They need an internet connection
      and may change without notice: use the <i>open</i> link if a frame stays empty.
    </p>
    <div v-if="error" class="alert alert-warning">Could not load the page: {{ error.message }}</div>

    <div class="row g-3">
      <div v-for="embed in data?.embeds ?? []" :key="embed.id" :class="embed.full_width ? 'col-12' : 'col-12 col-lg-6'">
        <div class="card h-100">
          <div class="card-header d-flex flex-wrap align-items-center gap-2">
            <i class="bi bi-cloud-sun"></i>
            <span class="fw-semibold">{{ embed.name }}</span>
            <span class="text-muted small">{{ embedHost(embed.url) }}</span>
            <a :href="embed.link" target="_blank" rel="noopener noreferrer" class="ms-auto small">
              open <i class="bi bi-box-arrow-up-right"></i>
            </a>
          </div>
          <div class="card-body p-0">
            <iframe
              v-if="isEmbeddable(embed.url)"
              :src="embed.url"
              :title="embed.name"
              :style="{ height: frameHeight(embed.height) + 'px' }"
              class="forecast-frame"
              loading="lazy"
              referrerpolicy="strict-origin-when-cross-origin"
              sandbox="allow-scripts allow-same-origin allow-popups allow-popups-to-escape-sandbox"
              allow="fullscreen"
            ></iframe>
            <div v-else class="p-3 text-warning small">Not shown: only https:// pages can be embedded.</div>
          </div>
          <div v-if="embed.description" class="card-footer small text-muted">{{ embed.description }}</div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.forecast-frame {
  display: block;
  width: 100%;
  border: 0;
}
</style>
