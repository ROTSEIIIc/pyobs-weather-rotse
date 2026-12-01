import { createRouter, createWebHistory } from 'vue-router'
import { getRootUrl } from '../api/client'
import OverviewView from '../views/OverviewView.vue'
import SensorsView from '../views/SensorsView.vue'
import HistoryDownloadView from '../views/HistoryDownloadView.vue'
import AllskyView from '../views/AllskyView.vue'
import ForecastView from '../views/ForecastView.vue'

const router = createRouter({
  history: createWebHistory(getRootUrl()),
  routes: [
    { path: '/', name: 'overview', component: OverviewView },
    { path: '/sensors', name: 'sensors', component: SensorsView },
    { path: '/history', name: 'history-download', component: HistoryDownloadView },
    { path: '/allsky', name: 'allsky', component: AllskyView },
    { path: '/forecast', name: 'forecast', component: ForecastView },
  ],
})

export default router
