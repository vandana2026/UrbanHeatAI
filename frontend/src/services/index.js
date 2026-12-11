/**
 * UrbanHeatAI - Service layer
 * All API calls go through these helpers so backend URLs
 * are never scattered across component files.
 */
import { apiRequest } from '../api'

// ── helpers ──────────────────────────────────────────────────────────────────
function coordinateQuery(location, extra = {}) {
  const params = new URLSearchParams({
    latitude: String(location.latitude),
    longitude: String(location.longitude),
    ...extra,
  })
  return params.toString()
}

// ── weather ───────────────────────────────────────────────────────────────────
export const weatherService = {
  async getCurrent(location, signal) {
    return apiRequest(`/api/v1/weather/current?${coordinateQuery(location)}`, { signal })
  },
  async getForecast(location, hours = 24, signal) {
    return apiRequest(
      `/api/v1/forecast?${coordinateQuery(location, { hours: String(hours) })}`,
      { signal }
    )
  },
}

// ── air quality ───────────────────────────────────────────────────────────────
export const airQualityService = {
  async getCurrent(location, signal) {
    return apiRequest(`/api/v1/air-quality?${coordinateQuery(location)}`, { signal })
  },
}

// ── heat intelligence ─────────────────────────────────────────────────────────
export const heatService = {
  async getRisk(temperatureC, humidityPercent, locationName, signal) {
    const q = new URLSearchParams({
      temperature_c: String(temperatureC),
      humidity_percent: String(humidityPercent),
      location_name: locationName,
    })
    return apiRequest(`/api/v1/heat-risk?${q}`, { signal })
  },
  async analyzeCauses(payload, signal) {
    return apiRequest('/api/v1/heat-causes/analyze', {
      method: 'POST',
      body: JSON.stringify(payload),
      signal,
    })
  },
  async generateAlert(payload, signal) {
    return apiRequest('/api/v1/alerts/generate', {
      method: 'POST',
      body: JSON.stringify(payload),
      signal,
    })
  },
}

// ── recommendations ───────────────────────────────────────────────────────────
export const recommendationService = {
  async get(riskLevel, temperatureC, humidityPercent, signal) {
    return apiRequest('/api/v1/recommendations', {
      method: 'POST',
      body: JSON.stringify({
        risk_level: riskLevel,
        temperature_c: temperatureC,
        humidity_percent: humidityPercent,
      }),
      signal,
    })
  },
}

// ── reports ───────────────────────────────────────────────────────────────────
export const reportService = {
  async generate(payload, signal) {
    return apiRequest('/api/v1/reports/generate', {
      method: 'POST',
      body: JSON.stringify(payload),
      signal,
    })
  },
}

// ── comparison ────────────────────────────────────────────────────────────────
export const comparisonService = {
  async compare(locations, signal) {
    return apiRequest('/api/v1/locations/compare', {
      method: 'POST',
      body: JSON.stringify(locations),
      signal,
    })
  },
}

// ── history ───────────────────────────────────────────────────────────────────
export const historyService = {
  async analyze(records, signal) {
    return apiRequest('/api/v1/history/analyze', {
      method: 'POST',
      body: JSON.stringify(records),
      signal,
    })
  },
}

// ── microclimate ──────────────────────────────────────────────────────────────
export const microclimateService = {
  async analyze(locations, signal) {
    return apiRequest('/api/v1/microclimate/analyze', {
      method: 'POST',
      body: JSON.stringify(locations),
      signal,
    })
  },
}

// ── cool zones ────────────────────────────────────────────────────────────────
export const coolZoneService = {
  async identify(locations, signal) {
    return apiRequest('/api/v1/cool-zones', {
      method: 'POST',
      body: JSON.stringify(locations),
      signal,
    })
  },
}

// ── heatmap ───────────────────────────────────────────────────────────────────
export const heatmapService = {
  async generate(locations, signal) {
    return apiRequest('/api/v1/heatmap', {
      method: 'POST',
      body: JSON.stringify(locations),
      signal,
    })
  },
}

// ── local persistence ─────────────────────────────────────────────────────────
const PREFS_KEY = 'urbanheat-prefs'

export const prefsService = {
  load() {
    try {
      const raw = localStorage.getItem(PREFS_KEY)
      return raw ? JSON.parse(raw) : null
    } catch {
      return null
    }
  },
  save(data) {
    try {
      localStorage.setItem(PREFS_KEY, JSON.stringify(data))
      return true
    } catch {
      return false
    }
  },
  clear() {
    try {
      localStorage.removeItem(PREFS_KEY)
      return true
    } catch {
      return false
    }
  },
}
