import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  Compass,
  Info,
  LoaderCircle,
  MapPin,
  RefreshCw,
  ShieldCheck,
  Thermometer,
  ThermometerSun,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { coolZoneService, weatherService } from '../services/index'
import './CoolZonesView.css'

const COOL_ZONE_CITIES = [
  { name: 'Delhi', admin1: 'Delhi', latitude: 28.6139, longitude: 77.209 },
  { name: 'Jaipur', admin1: 'Rajasthan', latitude: 26.9124, longitude: 75.7873 },
  { name: 'Bhopal', admin1: 'Madhya Pradesh', latitude: 23.2599, longitude: 77.4126 },
  { name: 'Mumbai', admin1: 'Maharashtra', latitude: 19.076, longitude: 72.8777 },
  { name: 'Lucknow', admin1: 'Uttar Pradesh', latitude: 26.8467, longitude: 80.9462 },
  { name: 'Chennai', admin1: 'Tamil Nadu', latitude: 13.0827, longitude: 80.2707 },
  { name: 'Kolkata', admin1: 'West Bengal', latitude: 22.5726, longitude: 88.3639 },
  { name: 'Hyderabad', admin1: 'Telangana', latitude: 17.385, longitude: 78.4867 },
]

const COOL_ZONE_THRESHOLD = 32.0

function toFiniteReading(value) {
  if (
    value === null ||
    value === undefined ||
    typeof value === 'boolean' ||
    (typeof value !== 'number' && typeof value !== 'string') ||
    (typeof value === 'string' && !value.trim())
  ) {
    return null
  }
  const number = Number(value)
  return Number.isFinite(number) ? number : null
}

function getAnalysisLocations(selectedLocation) {
  const latitude = toFiniteReading(selectedLocation?.latitude)
  const longitude = toFiniteReading(selectedLocation?.longitude)
  if (latitude === null || longitude === null || selectedLocation?.name === 'India') {
    return COOL_ZONE_CITIES
  }
  const key = `${latitude.toFixed(5)},${longitude.toFixed(5)}`
  if (COOL_ZONE_CITIES.some(city => `${city.latitude.toFixed(5)},${city.longitude.toFixed(5)}` === key)) {
    return COOL_ZONE_CITIES
  }
  return [...COOL_ZONE_CITIES, { ...selectedLocation, latitude, longitude }]
}

export default function CoolZonesView({ selectedLocation, onSelectLocation }) {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [results, setResults] = useState(null)
  const [activeFilter, setActiveFilter] = useState('all')
  const requestInProgress = useRef(false)
  const requestController = useRef(null)
  const requestId = useRef(0)
  const hasRunAnalysis = useRef(false)
  const analysisLocations = useMemo(
    () => getAnalysisLocations(selectedLocation),
    [selectedLocation],
  )

  const runLiveAnalysis = useCallback(async () => {
    hasRunAnalysis.current = true
    requestController.current?.abort()
    requestInProgress.current = true
    const currentRequestId = ++requestId.current
    const controller = new AbortController()
    requestController.current = controller
    setLoading(true)
    setError('')
    setResults(null)

    try {
      const observedCities = await Promise.all(analysisLocations.map(async (city) => {
        try {
          const res = await weatherService.getCurrent(city, controller.signal)
          const current = res?.data?.current
          const temperature = toFiniteReading(current?.temperature_c)
          if (temperature === null) {
            throw new Error('The weather API did not return a valid air temperature.')
          }

          return {
            ...city,
            temperature_c: temperature,
            apparent_temperature_c: toFiniteReading(current?.apparent_temperature_c),
            humidity_percent: toFiniteReading(current?.relative_humidity_percent),
            wind_speed_kmh: toFiniteReading(current?.wind_speed_kmh),
            provider: res?.provider || 'Weather API',
            status: 'success',
            failure: null,
          }
        } catch (requestError) {
          if (controller.signal.aborted) return null
          return {
            ...city,
            temperature_c: null,
            apparent_temperature_c: null,
            humidity_percent: null,
            wind_speed_kmh: null,
            provider: null,
            status: 'unavailable',
            failure: requestError.message || 'Provider weather estimate unavailable.',
          }
        }
      }))
      if (currentRequestId !== requestId.current || controller.signal.aborted) return

      const validCities = observedCities.filter((c) => c.temperature_c !== null)

      if (validCities.length === 0) {
        setResults({
          cities: observedCities.filter(Boolean).map((city) => ({
            ...city,
            isCoolZone: null,
            classification: 'Unavailable',
            reason: city.failure || 'No valid temperature reading was returned.',
          })),
          coolCount: 0,
          aboveCount: 0,
          failedCount: observedCities.length,
          totalAnalyzed: 0,
          totalAttempted: analysisLocations.length,
          highestCity: null,
          lowestCity: null,
          timestamp: new Date(),
        })
        setError(
          `No valid provider temperature estimates were returned for any of the ${analysisLocations.length} locations. Check the backend/provider connection and retry.`,
        )
        return
      }

      const payloadLocations = validCities.map((c) => ({
        latitude: c.latitude,
        longitude: c.longitude,
        temperature_c: c.temperature_c,
      }))
      const coolZonesResponse = await coolZoneService.identify(
        payloadLocations,
        controller.signal,
      )
      if (currentRequestId !== requestId.current || controller.signal.aborted) return

      if (
        !coolZonesResponse ||
        !Array.isArray(coolZonesResponse.cool_zones) ||
        !Number.isInteger(coolZonesResponse.total_locations)
      ) {
        throw new Error('The cool-zone service returned an invalid response.')
      }

      const backendCoolKeys = new Set()
      for (const zone of coolZonesResponse.cool_zones) {
        const latitude = toFiniteReading(zone?.latitude)
        const longitude = toFiniteReading(zone?.longitude)
        const temperature = toFiniteReading(zone?.temperature_c)
        if (
          latitude === null ||
          longitude === null ||
          temperature === null ||
          zone?.zone_type !== 'POTENTIAL_COOL_ZONE'
        ) {
          throw new Error('The cool-zone service returned an invalid zone record.')
        }
        backendCoolKeys.add(`${latitude.toFixed(4)},${longitude.toFixed(4)}`)
      }
      if (coolZonesResponse.total_locations !== backendCoolKeys.size) {
        throw new Error('The cool-zone service returned inconsistent zone totals.')
      }

      const expectedCoolKeys = new Set(
        validCities
          .filter((city) => city.temperature_c <= COOL_ZONE_THRESHOLD)
          .map((city) => `${city.latitude.toFixed(4)},${city.longitude.toFixed(4)}`),
      )
      if (
        expectedCoolKeys.size !== backendCoolKeys.size ||
        [...expectedCoolKeys].some((key) => !backendCoolKeys.has(key))
      ) {
        throw new Error(
          `The backend cool-zone classification did not match the ${COOL_ZONE_THRESHOLD.toFixed(1)}°C project threshold.`,
        )
      }

      const classifiedCities = observedCities.filter(Boolean).map((city) => {
        if (city.temperature_c === null) {
          return {
            ...city,
            isCoolZone: null,
            classification: 'Unavailable',
            reason: city.failure || 'No valid temperature reading was returned.',
          }
        }

        const coordKey = `${city.latitude.toFixed(4)},${city.longitude.toFixed(4)}`
        const isCool = backendCoolKeys.has(coordKey)

        if (isCool) {
          return {
            ...city,
            isCoolZone: true,
            classification: 'Cool Zone',
            reason: `Provider-estimated air temperature (${city.temperature_c.toFixed(1)}°C) is at or below ${COOL_ZONE_THRESHOLD.toFixed(1)}°C. Classified as a potential cool zone; this is not a site-level refuge verification.`,
          }
        }

        const diff = (city.temperature_c - COOL_ZONE_THRESHOLD).toFixed(1)
        return {
          ...city,
          isCoolZone: false,
          classification: 'Above Threshold',
          reason: `Provider-estimated air temperature (${city.temperature_c.toFixed(1)}°C) exceeds ${COOL_ZONE_THRESHOLD.toFixed(1)}°C by ${diff}°C.`,
        }
      })

      const validTemperatures = classifiedCities
        .filter((c) => c.temperature_c !== null)
        .map((c) => ({ name: c.name, temp: c.temperature_c }))
      const highestCity = validTemperatures.reduce(
        (prev, curr) => (curr.temp > prev.temp ? curr : prev),
        validTemperatures[0],
      )
      const lowestCity = validTemperatures.reduce(
        (prev, curr) => (curr.temp < prev.temp ? curr : prev),
        validTemperatures[0],
      )

      const coolCount = classifiedCities.filter((c) => c.isCoolZone === true).length
      const aboveCount = classifiedCities.filter((c) => c.isCoolZone === false).length
      const failedCount = classifiedCities.filter((c) => c.isCoolZone === null).length

      setResults({
        cities: classifiedCities,
        coolCount,
        aboveCount,
        failedCount,
        totalAnalyzed: validCities.length,
        totalAttempted: analysisLocations.length,
        highestCity,
        lowestCity,
        backendMessage: coolZonesResponse.message || '',
        timestamp: new Date(),
      })
    } catch (err) {
      if (!controller.signal.aborted && currentRequestId === requestId.current) {
        setError(err.message || 'Cool-zone identification failed.')
      }
    } finally {
      if (currentRequestId === requestId.current) {
        requestInProgress.current = false
        requestController.current = null
        setLoading(false)
      }
    }
  }, [analysisLocations])

  useEffect(() => {
    if (hasRunAnalysis.current) runLiveAnalysis()
  }, [analysisLocations, runLiveAnalysis])

  useEffect(() => () => {
    requestId.current += 1
    requestInProgress.current = false
    requestController.current?.abort()
    requestController.current = null
  }, [])

  // Filter cities for display
  const displayedCities = (results?.cities || []).filter((city) => {
    if (activeFilter === 'cool') return city.isCoolZone === true
    if (activeFilter === 'above') return city.isCoolZone === false
    return true
  })

  // Prepare chart points
  const chartData = (results?.cities || [])
    .filter((c) => c.temperature_c !== null)
    .map((c) => ({
      name: c.name,
      temperature: c.temperature_c,
      isCoolZone: c.isCoolZone,
    }))

  return (
    <div className="cz-page">
      {/* ── Section A: Page Header ── */}
      <header className="cz-header">
        <div className="cz-header-title-block">
          <div className="cz-eyebrow">
            <Compass size={14} className="cz-eyebrow-icon" />
            <span>THERMAL REFUGE & URBAN MICRO-CLIMATE</span>
          </div>
          <h1 className="cz-title">
            Cool Zones Analysis<span className="cz-title-dot">.</span>
          </h1>
          <p className="cz-subtitle">
            Compare live air temperatures across preset cities and your selected location using the project's{' '}
            <strong>{COOL_ZONE_THRESHOLD.toFixed(1)}°C</strong> threshold. Results indicate potential
            cool zones, not verified street-level refuges.
          </p>
          <div className="cz-threshold-pill">
            <Info size={13} />
            <span>
              Threshold rule: air temperature <strong>≤ {COOL_ZONE_THRESHOLD.toFixed(1)}°C</strong>.
            </span>
          </div>
        </div>

        <div className="cz-header-actions">
          <button
            type="button"
            className="cz-action-btn"
            onClick={runLiveAnalysis}
            disabled={loading}
            aria-busy={loading}
            aria-label="Run live analysis across locations"
          >
            {loading ? (
              <LoaderCircle size={16} className="cz-spinning" />
            ) : (
              <RefreshCw size={16} />
            )}
            <span>{loading ? 'Analyzing locations…' : 'Run Live Analysis'}</span>
          </button>
        </div>
      </header>

      {/* ── Section Error State ── */}
      {error && (
        <div className="cz-state-card error" role="alert">
          <div className="cz-state-header">
            <AlertCircle size={20} className="cz-error-icon" />
            <strong>Analysis Failed</strong>
          </div>
          <p>{error}</p>
          <button
            type="button"
            className="cz-retry-btn"
            onClick={runLiveAnalysis}
            disabled={loading}
          >
            <RefreshCw size={14} />
            <span>Retry Live Analysis</span>
          </button>
        </div>
      )}

      {/* ── Partial-Results Banner ── */}
      {results && results.failedCount > 0 && (
        <div className="cz-partial-banner" role="status">
          <AlertTriangle size={16} className="cz-warn-icon" />
          <span>
            Partial analysis: <strong>{results.totalAnalyzed}</strong> of{' '}
            <strong>{results.totalAttempted}</strong> locations loaded successfully.{' '}
            {results.failedCount} city reading(s) were temporarily unavailable.
          </span>
        </div>
      )}

      {/* ── Section E: Initial Empty State ── */}
      {!results && !loading && !error && (
        <div className="cz-initial-card">
          <div className="cz-initial-icon-wrap">
            <Compass size={32} />
          </div>
          <h2 className="cz-initial-title">Ready for Multi-City Thermal Analysis</h2>
          <p className="cz-initial-desc">
            Fetch live weather for {analysisLocations.length} locations, then classify valid air
            provider temperature estimates against the project's {COOL_ZONE_THRESHOLD.toFixed(1)}°C
            threshold. Missing readings remain unavailable and are not classified.
          </p>
          <div className="cz-initial-metrics-preview">
            <div className="cz-preview-pill">
              <span className="cz-preview-dot cool" />
              <span>≤ 32.0°C: Potential Cool Zone</span>
            </div>
            <div className="cz-preview-pill">
              <span className="cz-preview-dot warm" />
              <span>&gt; 32.0°C: Above Cool Threshold</span>
            </div>
            <div className="cz-preview-pill">
              <span className="cz-preview-dot neutral" />
              <span>{analysisLocations.length} Locations in Analysis</span>
            </div>
          </div>
          <button
            type="button"
            className="cz-action-btn large"
            onClick={runLiveAnalysis}
            disabled={loading}
            aria-busy={loading}
            aria-label="Start live cool zones analysis"
          >
            {loading ? <LoaderCircle size={16} className="cz-spinning" /> : <RefreshCw size={16} />}
            <span>Run Live Analysis Now</span>
          </button>
        </div>
      )}

      {/* ── Section E: Loading State ── */}
      {loading && (
        <div className="cz-loading-card">
          <LoaderCircle size={32} className="cz-spinning cz-loading-spinner" />
          <h3>Querying Live Regional Weather Feeds…</h3>
          <p>
            Fetching current weather for {analysisLocations.length} locations and validating the
            returned provider estimates against the backend cool-zone service.
          </p>
        </div>
      )}

      {/* ── Results Container ── */}
      {results && !loading && (
        <>
          {/* ── Section B: Summary Cards ── */}
          {results.totalAnalyzed > 0 && (
          <section className="cz-section" aria-labelledby="cz-summary-heading">
            <div className="cz-section-header">
              <h2 id="cz-summary-heading" className="cz-section-title">
                Analysis Summary
              </h2>
              <span className="cz-section-meta">
                Provider-data snapshot: {results.timestamp.toLocaleTimeString('en-IN')}
              </span>
            </div>

            <div className="cz-summary-grid">
              {/* 1. Cities Analyzed */}
              <div className="cz-summary-card">
                <div className="cz-summary-top">
                  <span className="cz-summary-label">Cities Analyzed</span>
                  <div className="cz-summary-icon summary-location">
                    <MapPin size={18} />
                  </div>
                </div>
                <div className="cz-summary-val-row">
                  <span className="cz-summary-val">{results.totalAnalyzed}</span>
                  <span className="cz-summary-unit">/ {results.totalAttempted}</span>
                </div>
                <span className="cz-summary-sub">Active provider estimates</span>
              </div>

              {/* 2. Cool Zones Identified */}
              <div className="cz-summary-card">
                <div className="cz-summary-top">
                  <span className="cz-summary-label">Cool Zones Found</span>
                  <div className="cz-summary-icon summary-cool">
                    <ShieldCheck size={18} />
                  </div>
                </div>
                <div className="cz-summary-val-row">
                  <span className="cz-summary-val">{results.coolCount}</span>
                  <span className="cz-summary-unit">locations</span>
                </div>
                <span className="cz-summary-sub">At or below 32.0°C threshold</span>
              </div>

              {/* 3. Lowest provider-estimated temperature */}
              <div className="cz-summary-card">
                <div className="cz-summary-top">
                  <span className="cz-summary-label">Lowest Estimate</span>
                  <div className="cz-summary-icon summary-low">
                    <Thermometer size={18} />
                  </div>
                </div>
                <div className="cz-summary-val-row">
                  <span className="cz-summary-val">
                    {results.lowestCity ? results.lowestCity.temp.toFixed(1) : '—'}
                  </span>
                  <span className="cz-summary-unit">°C</span>
                </div>
                <span className="cz-summary-sub">
                  {results.lowestCity ? `${results.lowestCity.name} · Coolest hub` : 'Reading unavailable'}
                </span>
              </div>

              {/* 4. Highest provider-estimated temperature */}
              <div className="cz-summary-card">
                <div className="cz-summary-top">
                  <span className="cz-summary-label">Highest Estimate</span>
                  <div className="cz-summary-icon summary-high">
                    <ThermometerSun size={18} />
                  </div>
                </div>
                <div className="cz-summary-val-row">
                  <span className="cz-summary-val">
                    {results.highestCity ? results.highestCity.temp.toFixed(1) : '—'}
                  </span>
                  <span className="cz-summary-unit">°C</span>
                </div>
                <span className="cz-summary-sub">
                  {results.highestCity ? `${results.highestCity.name} · Warmest hub` : 'Reading unavailable'}
                </span>
              </div>
            </div>
          </section>
          )}

          {results.totalAnalyzed === 0 && (
            <section className="cz-state-card" role="status" aria-live="polite">
              <div className="cz-state-header">
                <Info size={20} />
                <strong>No usable readings to summarize</strong>
              </div>
              <p>
                No city has a valid temperature reading, so the app has not calculated summary
                metrics or classified any city.
              </p>
            </section>
          )}

          {/* ── Section D: Visual Temperature Comparison Chart ── */}
          {chartData.length > 1 && (
            <section className="cz-section" aria-labelledby="cz-chart-heading">
              <div className="cz-card">
                <div className="cz-card-header">
                  <div>
                    <span className="cz-card-eyebrow">TEMPERATURE BENCHMARK</span>
                    <h2 id="cz-chart-heading" className="cz-card-title">
                      Regional Temperature Comparison vs. 32°C Benchmark
                    </h2>
                    <p className="cz-card-sub">
                      Live ambient temperatures across locations with the 32.0°C cool-zone reference line
                    </p>
                  </div>
                  <div className="cz-chart-legend-pills">
                    <span className="cz-legend-pill cool">
                      <span className="cz-legend-box" style={{ background: '#16a34a' }} />
                      <span>Cool Zone (≤ 32°C)</span>
                    </span>
                    <span className="cz-legend-pill warm">
                      <span className="cz-legend-box" style={{ background: '#ea580c' }} />
                      <span>Above Threshold (&gt; 32°C)</span>
                    </span>
                    <span className="cz-legend-pill threshold">
                      <span className="cz-legend-line" />
                      <span>32°C Reference</span>
                    </span>
                  </div>
                </div>

                <div className="cz-chart-body">
                  <ResponsiveContainer width="100%" height={290}>
                    <BarChart
                      data={chartData}
                      margin={{ top: 20, right: 24, left: 12, bottom: 8 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--dash-grid, #e2e8f0)" />
                      <XAxis
                        dataKey="name"
                        tickLine={false}
                        axisLine={false}
                        tick={{ fontSize: 11, fill: 'var(--dash-text-sub, #64748b)' }}
                      />
                      <YAxis
                        tickLine={false}
                        axisLine={false}
                        tick={{ fontSize: 11, fill: 'var(--dash-text-sub, #64748b)' }}
                        width={48}
                        domain={[
                          (dataMin) => Math.max(0, Math.floor(dataMin - 3)),
                          (dataMax) => Math.ceil(dataMax + 3),
                        ]}
                        tickFormatter={(v) => `${Math.round(v)}°C`}
                      />
                      <ReferenceLine
                        y={COOL_ZONE_THRESHOLD}
                        stroke="#0284c7"
                        strokeWidth={2}
                        strokeDasharray="4 4"
                        label={{
                          value: '32°C Threshold',
                          fill: '#0284c7',
                          fontSize: 11,
                          fontWeight: 700,
                          position: 'top',
                        }}
                      />
                      <Tooltip
                        formatter={(val, name, item) => [
                          `${Number(val).toFixed(1)} °C`,
                          item.payload.isCoolZone ? 'Cool Zone (≤ 32°C)' : 'Above Threshold (> 32°C)',
                        ]}
                        contentStyle={{
                          backgroundColor: 'var(--dash-surface, #ffffff)',
                          borderRadius: 8,
                          border: '1px solid var(--dash-border, #cbd5e1)',
                          color: 'var(--dash-text, #0f172a)',
                          fontSize: 12,
                          boxShadow: '0 4px 12px -2px rgba(0, 0, 0, 0.08)',
                          padding: '8px 12px',
                        }}
                        labelStyle={{
                          fontWeight: 700,
                          color: 'var(--dash-text, #0f172a)',
                          marginBottom: 4,
                        }}
                      />
                      <Bar dataKey="temperature" radius={[6, 6, 0, 0]} name="Temperature (°C)">
                        {chartData.map((entry, idx) => (
                          <Cell
                            key={`cell-${idx}`}
                            fill={entry.isCoolZone ? '#16a34a' : '#ea580c'}
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>

                <div className="cz-card-footer">
                  <span>
                    Live provider weather estimates are passed to the UrbanHeatAI cool-zone
                    endpoint. Locations at or below {COOL_ZONE_THRESHOLD.toFixed(1)}°C are potential
                    cool-zone classifications, not verified site-level refuges.
                  </span>
                </div>
              </div>
            </section>
          )}

          {/* ── Section C: City Classifications ── */}
          <section className="cz-section" aria-labelledby="cz-cities-heading">
            <div className="cz-card">
              <div className="cz-card-header">
                <div>
                  <span className="cz-card-eyebrow">METROPOLITAN RESULTS</span>
                  <h2 id="cz-cities-heading" className="cz-card-title">
                    City-by-City Cool Zone Classification
                  </h2>
                  <p className="cz-card-sub">
                    Live provider estimates and backend classification against the project threshold
                  </p>
                </div>

                <div className="cz-filter-tabs" role="tablist" aria-label="Filter Cities">
                  <button
                    type="button"
                    role="tab"
                    aria-selected={activeFilter === 'all'}
                    className={`cz-filter-tab ${activeFilter === 'all' ? 'active' : ''}`}
                    onClick={() => setActiveFilter('all')}
                  >
                    All ({results.cities.length})
                  </button>
                  <button
                    type="button"
                    role="tab"
                    aria-selected={activeFilter === 'cool'}
                    className={`cz-filter-tab ${activeFilter === 'cool' ? 'active' : ''}`}
                    onClick={() => setActiveFilter('cool')}
                  >
                    Cool Zones ({results.coolCount})
                  </button>
                  <button
                    type="button"
                    role="tab"
                    aria-selected={activeFilter === 'above'}
                    className={`cz-filter-tab ${activeFilter === 'above' ? 'active' : ''}`}
                    onClick={() => setActiveFilter('above')}
                  >
                    Above 32°C ({results.aboveCount})
                  </button>
                </div>
              </div>

              <div className="cz-city-grid">
                {displayedCities.map((city) => {
                  const isCool = city.isCoolZone === true
                  const isAbove = city.isCoolZone === false
                  const isUnavailable = city.isCoolZone === null

                  const badgeClass = isCool
                    ? 'badge-cool'
                    : isAbove
                    ? 'badge-above'
                    : 'badge-unavailable'

                  return (
                    <article
                      key={city.name}
                      className={`cz-city-card ${isCool ? 'cool-border' : isAbove ? 'above-border' : ''}`}
                    >
                      <div className="cz-city-card-header">
                        <div>
                          <strong className="cz-city-name">{city.name}</strong>
                          <span className="cz-city-state">{city.admin1}</span>
                        </div>
                        <span className={`cz-status-badge ${badgeClass}`}>
                          {isCool && <ShieldCheck size={13} />}
                          {isAbove && <ThermometerSun size={13} />}
                          {isUnavailable && <AlertCircle size={13} />}
                          <span>{city.classification}</span>
                        </span>
                      </div>

                      <div className="cz-city-metrics">
                        <div className="cz-city-metric">
                          <span className="cz-metric-label">TEMP</span>
                          <strong className="cz-metric-val">
                            {city.temperature_c !== null ? `${city.temperature_c.toFixed(1)}°C` : 'Unavailable'}
                          </strong>
                        </div>
                        <div className="cz-city-metric">
                          <span className="cz-metric-label">FEELS LIKE</span>
                          <strong className="cz-metric-val">
                            {city.apparent_temperature_c !== null
                              ? `${city.apparent_temperature_c.toFixed(1)}°C`
                              : 'Unavailable'}
                          </strong>
                        </div>
                        <div className="cz-city-metric">
                          <span className="cz-metric-label">HUMIDITY</span>
                          <strong className="cz-metric-val">
                            {city.humidity_percent !== null
                              ? `${city.humidity_percent.toFixed(0)}%`
                              : 'Unavailable'}
                          </strong>
                        </div>
                      </div>

                      <div className="cz-city-coords">
                        <MapPin size={12} />
                        <span>
                          {Number.isFinite(city.latitude) && Number.isFinite(city.longitude)
                            ? `${city.latitude.toFixed(4)}°N, ${city.longitude.toFixed(4)}°E`
                            : 'Coordinates unavailable'}
                          {city.wind_speed_kmh !== null ? ` · Wind: ${city.wind_speed_kmh} km/h` : ''}
                        </span>
                      </div>

                      <p className="cz-city-reason">{city.reason}</p>
                      {city.provider && (
                        <span className="cz-city-source">Source: {city.provider}</span>
                      )}

                      {onSelectLocation && city.temperature_c !== null && (
                        <button
                          type="button"
                          className="cz-inspect-btn"
                          onClick={() => onSelectLocation(city)}
                          aria-label={`Inspect ${city.name} in details`}
                        >
                          <span>Inspect City Weather</span>
                          <ArrowRight size={13} />
                        </button>
                      )}
                    </article>
                  )
                })}
              </div>

              <div className="cz-card-footer">
                <span>
                  The {COOL_ZONE_THRESHOLD.toFixed(1)}°C rule is a project screening threshold,
                  not a validated refuge, comfort, or public-health safety assessment.
                </span>
              </div>
            </div>
          </section>
        </>
      )}
    </div>
  )
}
