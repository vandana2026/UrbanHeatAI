import { useEffect, useState } from 'react'
import {
  Activity,
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  CloudRain,
  CloudSun,
  Droplets,
  Gauge,
  Info,
  Lightbulb,
  LoaderCircle,
  MapPin,
  RefreshCw,
  ShieldAlert,
  Sun,
  Thermometer,
  Wind,
} from 'lucide-react'
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { apiRequest } from '../api'
import './DashboardView.css'

const OVERVIEW_CITIES = [
  { name: 'Delhi', admin1: 'Delhi', latitude: 28.6139, longitude: 77.209 },
  { name: 'Jaipur', admin1: 'Rajasthan', latitude: 26.9124, longitude: 75.7873 },
  { name: 'Mumbai', admin1: 'Maharashtra', latitude: 19.076, longitude: 72.8777 },
  { name: 'Bhopal', admin1: 'Madhya Pradesh', latitude: 23.2599, longitude: 77.4126 },
  { name: 'Kolkata', admin1: 'West Bengal', latitude: 22.5726, longitude: 88.3639 },
  { name: 'Chennai', admin1: 'Tamil Nadu', latitude: 13.0827, longitude: 80.2707 },
]

function getRiskCategory(apparent) {
  if (!Number.isFinite(apparent)) {
    return { label: 'Unavailable', color: '#64748b', bg: '#f1f5f9', cls: 'risk-unavailable' }
  }
  if (apparent >= 38) return { label: 'Extreme', color: '#dc2626', bg: '#fee2e2', cls: 'risk-extreme' }
  if (apparent >= 35) return { label: 'High', color: '#ea580c', bg: '#ffedd5', cls: 'risk-high' }
  if (apparent >= 32) return { label: 'Moderate', color: '#d97706', bg: '#fef3c7', cls: 'risk-moderate' }
  return { label: 'Low', color: '#16a34a', bg: '#dcfce7', cls: 'risk-low' }
}

function formatProviderName(provider) {
  const name = String(provider).replace(/[_-]+/g, ' ').trim()
  return name
    .replace(/^open\s+meteo\b/i, 'Open-Meteo')
    .replace(/\b(?!Meteo\b)[a-z]/g, (character) => character.toUpperCase())
}

export default function DashboardView({
  location,
  weather,
  loading,
  refreshing,
  onRefresh,
  lastUpdated,
  onSelectLocation,
  onNavigate,
}) {
  const [currentTime, setCurrentTime] = useState(() => new Date())

  // ── Heat Risk & Recommendations State ──
  const [riskData, setRiskData] = useState(null)
  const [recommendations, setRecommendations] = useState([])
  const [riskLoading, setRiskLoading] = useState(false)
  const [guidanceError, setGuidanceError] = useState('')
  const [guidanceRetry, setGuidanceRetry] = useState(0)

  // ── Forecast State ──
  const [forecastHorizon, setForecastHorizon] = useState(24)
  const [forecastState, setForecastState] = useState(null)
  const [refreshVersion, setRefreshVersion] = useState(0)
  const forecastKey = `${location.latitude}:${location.longitude}:${forecastHorizon}:${refreshVersion}`
  const forecastLoading = forecastState?.key !== forecastKey
  const forecastData = forecastLoading ? null : forecastState.value
  const forecastError = forecastLoading ? '' : forecastState.error

  // ── Regional Overview State ──
  const [overviewReadings, setOverviewReadings] = useState([])
  const [overviewLoading, setOverviewLoading] = useState(false)
  useEffect(() => {
    const timerId = setInterval(() => setCurrentTime(new Date()), 30_000)
    return () => clearInterval(timerId)
  }, [])

  const greeting = !lastUpdated
    ? 'Urban climate overview'
    : lastUpdated.getHours() < 12
    ? 'Good morning'
    : lastUpdated.getHours() < 18
    ? 'Good afternoon'
    : 'Good evening'
  const localTime = weather
    ? new Intl.DateTimeFormat('en-IN', {
        hour: '2-digit',
        minute: '2-digit',
        hour12: true,
        ...(weather.timezone && weather.timezone !== 'Local timezone'
          ? { timeZone: weather.timezone }
          : {}),
      }).format(currentTime)
    : 'Unavailable'

  // Fetch heat risk and recommendations from backend
  useEffect(() => {
    if (!weather || !Number.isFinite(weather.temperature) || !Number.isFinite(weather.humidity)) {
      setRiskData(null)
      setRecommendations([])
      setGuidanceError('')
      return
    }

    const controller = new AbortController()
    let isMounted = true
    setRiskLoading(true)
    setRiskData(null)
    setRecommendations([])
    setGuidanceError('')

    async function loadRiskAndRecs() {
      try {
        const params = new URLSearchParams({
          temperature_c: String(weather.temperature),
          humidity_percent: String(weather.humidity),
          location_name: location.name,
        })
        const risk = await apiRequest(`/api/v1/heat-risk?${params.toString()}`, { signal: controller.signal })
        if (!isMounted) return
        setRiskData(risk)

        const recsResult = await apiRequest('/api/v1/recommendations', {
          method: 'POST',
          body: JSON.stringify({
            temperature_c: weather.temperature,
            humidity_percent: weather.humidity,
            risk_level: risk.risk_level || 'LOW',
          }),
          signal: controller.signal,
        })
        if (!isMounted) return
        const list = [
          ...(recsResult.recommendations || []),
          ...(recsResult.additional_notes || []),
        ].filter((item) => typeof item === 'string' && item.trim())
        setRecommendations(list)
      } catch (err) {
        if (isMounted) {
          setGuidanceError(err.message || 'Backend guidance is unavailable.')
        }
      } finally {
        if (isMounted) setRiskLoading(false)
      }
    }

    loadRiskAndRecs()
    return () => {
      isMounted = false
      controller.abort()
    }
  }, [location.name, weather, guidanceRetry])

  // Fetch hourly forecast
  useEffect(() => {
    const controller = new AbortController()
    let isMounted = true

    async function loadForecast() {
      try {
        const params = new URLSearchParams({
          latitude: String(location.latitude),
          longitude: String(location.longitude),
          hours: String(forecastHorizon),
        })
        const res = await apiRequest(`/api/v1/forecast?${params.toString()}`, { signal: controller.signal })
        if (!isMounted) return
        setForecastState({ key: forecastKey, value: res, error: '' })
      } catch (err) {
        if (isMounted && err.name !== 'AbortError') {
          setForecastState({ key: forecastKey, value: null, error: err.message || 'Forecast unavailable' })
        }
      }
    }

    loadForecast()
    return () => {
      isMounted = false
      controller.abort()
    }
  }, [location.latitude, location.longitude, forecastHorizon, refreshVersion, forecastKey])

  // Fetch regional cities overview
  useEffect(() => {
    let isMounted = true
    setOverviewLoading(true)

    async function loadOverview() {
      try {
        const promises = OVERVIEW_CITIES.map(async (city) => {
          try {
            const params = new URLSearchParams({
              latitude: String(city.latitude),
              longitude: String(city.longitude),
            })
            const res = await apiRequest(`/api/v1/weather/current?${params.toString()}`)
            const current = res?.data?.current
            return {
              ...city,
              temperature: current?.temperature_c,
              apparent: current?.apparent_temperature_c,
              humidity: current?.relative_humidity_percent,
              wind: current?.wind_speed_kmh,
              available: true,
            }
          } catch {
            return { ...city, available: false }
          }
        })
        const results = await Promise.all(promises)
        if (isMounted) setOverviewReadings(results)
      } finally {
        if (isMounted) setOverviewLoading(false)
      }
    }

    loadOverview()
    return () => {
      isMounted = false
    }
  }, [refreshVersion])

  // Process forecast chart points
  const chartPoints = (forecastData?.points || [])
    .filter((p) => p && Number.isFinite(Number(p.temperature_c)))
    .slice(0, forecastHorizon)
    .map((p) => {
      const d = new Date(p.time)
      return {
        time: Number.isNaN(d.getTime())
          ? '—'
          : new Intl.DateTimeFormat('en-IN', { hour: 'numeric', hour12: true }).format(d),
        temperature: Number(Number(p.temperature_c).toFixed(1)),
        feelsLike: Number.isFinite(Number(p.apparent_temperature_c))
          ? Number(Number(p.apparent_temperature_c).toFixed(1))
          : null,
      }
    })

  // Apparent temperature and risk styling
  const apparentValue = weather
    ? (Number.isFinite(weather.feelsLike) ? weather.feelsLike : weather.temperature)
    : NaN
  const calculatedRisk = getRiskCategory(apparentValue)
  const activeRiskLabel = riskData?.risk_level || calculatedRisk.label
  const riskStyle = {
    LOW: { color: '#16a34a', bg: '#dcfce7', cls: 'risk-low' },
    MODERATE: { color: '#d97706', bg: '#fef3c7', cls: 'risk-moderate' },
    HIGH: { color: '#ea580c', bg: '#ffedd5', cls: 'risk-high' },
    EXTREME: { color: '#dc2626', bg: '#fee2e2', cls: 'risk-extreme' },
  }[activeRiskLabel] || calculatedRisk

  function refreshDashboard() {
    onRefresh()
    setRefreshVersion((version) => version + 1)
  }
  const availableCityCount = overviewReadings.filter((city) => city.available).length

  return (
    <div className="dash-container">
      {/* ── Section A: Compact Dashboard Header ── */}
      <header className="dash-header">
        <div className="dash-header-title-block">
          <div className="dash-eyebrow">
            <span className="dash-eyebrow-dot" />
            <span>CLIMATE INTELLIGENCE SYSTEM</span>
          </div>
          <h1 className="dash-title">{lastUpdated ? `${greeting}!` : greeting}</h1>
          <p className="dash-subtitle">
            Here&apos;s your urban climate overview for {location.name}
          </p>
        </div>

        <div className="dash-header-actions">
          <span className="dash-last-updated">
            <Activity size={13} />
            {lastUpdated
              ? `Last updated: ${lastUpdated.toLocaleString('en-IN', { hour: '2-digit', minute: '2-digit', month: 'short', day: 'numeric', year: 'numeric' })}`
              : 'Waiting for first update'}
          </span>
          <button
            type="button"
            className="dash-refresh-btn"
            onClick={refreshDashboard}
            disabled={loading || refreshing}
            aria-label="Refresh data"
          >
            <RefreshCw size={15} className={refreshing || loading ? 'dash-spinning' : ''} />
            <span>{refreshing ? 'Updating…' : 'Refresh data'}</span>
          </button>
        </div>
      </header>

      {/* ── Status Meta Bar ── */}
      <div className="dash-status-bar">
        <div className="dash-status-item">
          <CloudSun size={15} />
          <span className="dash-status-copy"><small>Data provider</small><strong>{weather?.provider ? formatProviderName(weather.provider) : loading ? 'Connecting…' : 'Unavailable'}</strong></span>
        </div>
        <div className="dash-status-item">
          <MapPin size={15} />
          <span className="dash-status-copy"><small>Coordinates</small><strong>{weather ? `${Math.abs(weather.latitude).toFixed(4)}°${weather.latitude < 0 ? 'S' : 'N'}, ${Math.abs(weather.longitude).toFixed(4)}°${weather.longitude < 0 ? 'W' : 'E'}` : 'Unavailable'}</strong></span>
        </div>
        <div className="dash-status-item">
          <Activity size={15} />
          <span className="dash-status-copy"><small>Local time</small><strong>{localTime}</strong></span>
        </div>
        <div className="dash-status-item">
          <span className={`dash-pulse-dot ${weather ? 'connected' : loading ? 'connecting' : 'disconnected'}`} />
          <span className="dash-status-copy"><small>Data status</small><strong>{weather ? 'Live provider estimates' : loading ? 'Connecting…' : 'Unavailable'}</strong></span>
        </div>
      </div>

      {/* ── Section B: Current Conditions Summary (6 KPI cards) ── */}
      <section className="dash-section" aria-labelledby="kpi-heading">
        <div className="dash-section-header">
          <h2 id="kpi-heading" className="dash-section-title">Current Weather Conditions</h2>
          <span className="dash-section-badge">Provider Estimates</span>
        </div>

        <div className="dash-kpi-grid">
          {/* 1. Temperature */}
          <div className="dash-kpi-card">
            <div className="dash-kpi-top">
              <span className="dash-kpi-label">Temperature</span>
              <div className="dash-kpi-icon-wrap" style={{ color: '#0284c7', background: '#e0f2fe' }}>
                <Thermometer size={18} />
              </div>
            </div>
            <div className="dash-kpi-value-row">
              <span className="dash-kpi-val">
                {weather && Number.isFinite(weather.temperature) ? weather.temperature.toFixed(1) : '—'}
              </span>
              {weather && Number.isFinite(weather.temperature) && <span className="dash-kpi-unit">°C</span>}
            </div>
            <span className="dash-kpi-sub">Provider estimate · Ambient air</span>
          </div>

          {/* 2. Feels-like */}
          <div className="dash-kpi-card">
            <div className="dash-kpi-top">
              <span className="dash-kpi-label">Feels Like</span>
              <div className="dash-kpi-icon-wrap" style={{ color: '#ea580c', background: '#ffedd5' }}>
                <CloudSun size={18} />
              </div>
            </div>
            <div className="dash-kpi-value-row">
              <span className="dash-kpi-val">
                {weather && Number.isFinite(weather.feelsLike) ? weather.feelsLike.toFixed(1) : '—'}
              </span>
              <span className="dash-kpi-unit">{weather && Number.isFinite(weather.feelsLike) ? '°C' : ''}</span>
            </div>
            <span className="dash-kpi-sub">Derived index · Apparent comfort</span>
          </div>

          {/* 3. Humidity */}
          <div className="dash-kpi-card">
            <div className="dash-kpi-top">
              <span className="dash-kpi-label">Relative Humidity</span>
              <div className="dash-kpi-icon-wrap" style={{ color: '#0ea5e9', background: '#e0f2fe' }}>
                <Droplets size={18} />
              </div>
            </div>
            <div className="dash-kpi-value-row">
              <span className="dash-kpi-val">
                {weather && Number.isFinite(weather.humidity) ? weather.humidity.toFixed(0) : '—'}
              </span>
              <span className="dash-kpi-unit">{weather && Number.isFinite(weather.humidity) ? '%' : ''}</span>
            </div>
            <span className="dash-kpi-sub">Provider estimate · Moisture</span>
          </div>

          {/* 4. Wind Speed */}
          <div className="dash-kpi-card">
            <div className="dash-kpi-top">
              <span className="dash-kpi-label">Wind Speed</span>
              <div className="dash-kpi-icon-wrap" style={{ color: '#6366f1', background: '#e0e7ff' }}>
                <Wind size={18} />
              </div>
            </div>
            <div className="dash-kpi-value-row">
              <span className="dash-kpi-val">
                {weather && Number.isFinite(weather.windSpeed) ? weather.windSpeed.toFixed(1) : '—'}
              </span>
              <span className="dash-kpi-unit">{weather && Number.isFinite(weather.windSpeed) ? 'km/h' : ''}</span>
            </div>
            <span className="dash-kpi-sub">Provider estimate · Airflow</span>
          </div>

          {/* 5. UV Index */}
          <div className="dash-kpi-card">
            <div className="dash-kpi-top">
              <span className="dash-kpi-label">UV Index</span>
              <div className="dash-kpi-icon-wrap" style={{ color: '#f59e0b', background: '#fef3c7' }}>
                <Sun size={18} />
              </div>
            </div>
            <div className="dash-kpi-value-row">
              <span className={`dash-kpi-val ${weather && Number.isFinite(weather.uvIndex) ? '' : 'dash-kpi-val-dim'}`}>
                {weather && Number.isFinite(weather.uvIndex) ? weather.uvIndex.toFixed(1) : 'Unavailable'}
              </span>
              {weather && Number.isFinite(weather.uvIndex) && (
                <span className="dash-kpi-unit">UV</span>
              )}
            </div>
            <span className="dash-kpi-sub">
              {weather && Number.isFinite(weather.uvIndex) ? 'Provider estimate · Solar' : 'Not returned by provider'}
            </span>
          </div>

          {/* 6. Precipitation */}
          <div className="dash-kpi-card">
            <div className="dash-kpi-top">
              <span className="dash-kpi-label">Precipitation</span>
              <div className="dash-kpi-icon-wrap" style={{ color: '#3b82f6', background: '#dbeafe' }}>
                <CloudRain size={18} />
              </div>
            </div>
            <div className="dash-kpi-value-row">
              <span className="dash-kpi-val">
                {weather && Number.isFinite(weather.precipitation) ? weather.precipitation.toFixed(1) : 'Unavailable'}
              </span>
              {weather && Number.isFinite(weather.precipitation) && <span className="dash-kpi-unit">mm</span>}
            </div>
            <span className="dash-kpi-sub">{weather && Number.isFinite(weather.precipitation) ? 'Provider estimate · Rainfall' : 'Not returned by provider'}</span>
          </div>
        </div>
      </section>

      {/* ── Section C: Heat-Risk Summary ── */}
      <section className="dash-section" aria-labelledby="heat-risk-heading">
        <div className={`dash-heat-risk-banner ${riskStyle.cls}`}>
          <div className="dash-risk-header-col">
            <h2 id="heat-risk-heading" className="dash-risk-title">
              Heat Risk Level: <span style={{ color: riskStyle.color }}>{activeRiskLabel}</span>
            </h2>
            <p className="dash-risk-desc">
              {riskData?.explanation?.explanation ||
                riskData?.explanation?.summary ||
                (Number.isFinite(apparentValue)
                  ? `Current apparent temperature is ${apparentValue.toFixed(1)} °C. Atmospheric conditions indicate ${activeRiskLabel.toLowerCase()} physiological heat stress.`
                  : 'Provider temperature estimates are currently unavailable for this location.')}
            </p>
          </div>

          <div className="dash-risk-metric-col">
            <div className="dash-risk-apparent-box">
              <span className="dash-risk-metric-sub">CALCULATED APPARENT</span>
              <div className="dash-risk-temp-row">
                <span className="dash-risk-temp-val">
                  {Number.isFinite(apparentValue) ? apparentValue.toFixed(1) : '—'}
                </span>
                <span className="dash-risk-temp-unit">°C</span>
              </div>
              <span className="dash-risk-scale-tag">
                {!Number.isFinite(apparentValue)
                  ? 'Data Unavailable'
                  : apparentValue >= 38
                  ? 'Extreme (≥38°C)'
                  : apparentValue >= 35
                  ? 'High (35-38°C)'
                  : apparentValue >= 32
                  ? 'Moderate (32-35°C)'
                  : 'Low (<32°C)'}
              </span>
            </div>
          </div>
        </div>
        <p className="dash-disclaimer-note">
          <Info size={13} />
          <span>UrbanHeatAI rule-based algorithms are informational project metrics, not official meteorological or emergency public-health alerts.</span>
        </p>
      </section>

      {/* ── Section D: Forecast, guidance, and live insights ── */}
      <div className="dash-feature-grid">
      <section className="dash-feature-section" aria-labelledby="forecast-heading">
        <div className="dash-card dash-feature-forecast-card">
          <div className="dash-card-header">
            <div>
              <span className="dash-card-eyebrow">HOURLY PROJECTION</span>
              <h2 id="forecast-heading" className="dash-card-title">24-Hour Forecast</h2>
              <p className="dash-card-sub">Provider forecast for {location.name}</p>
            </div>

            <div className="dash-horizon-tabs" role="tablist" aria-label="Forecast Horizon">
              {[6, 12, 24].map((h) => (
                <button
                  key={h}
                  type="button"
                  role="tab"
                  aria-selected={forecastHorizon === h}
                  className={`dash-horizon-tab ${forecastHorizon === h ? 'active' : ''}`}
                  onClick={() => setForecastHorizon(h)}
                >
                  {h}h
                </button>
              ))}
            </div>
          </div>

          <div className="dash-chart-body">
            {forecastLoading && chartPoints.length === 0 ? (
              <div className="dash-state-box">
                <LoaderCircle size={24} className="dash-spinning" />
                <span>Loading hourly forecast points…</span>
              </div>
            ) : forecastError ? (
              <div className="dash-state-box error">
                <AlertCircle size={20} />
                <span>Forecast temporarily unavailable: {forecastError}</span>
              </div>
            ) : chartPoints.length > 0 ? (
              <div className="dash-forecast-chart-wrap">
                <ResponsiveContainer width="100%" height={138}>
                  <LineChart data={chartPoints} margin={{ top: 16, right: 24, left: 12, bottom: 6 }}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--dash-grid, #e2e8f0)" />
                    <XAxis
                      dataKey="time"
                      tickLine={false}
                      axisLine={false}
                      tick={{ fontSize: 11, fill: 'var(--dash-text-sub, #64748b)' }}
                      minTickGap={20}
                    />
                    <YAxis
                      tickLine={false}
                      axisLine={false}
                      tick={{ fontSize: 11, fill: 'var(--dash-text-sub, #64748b)' }}
                      width={48}
                      domain={[(dataMin) => Math.floor(dataMin - 1), (dataMax) => Math.ceil(dataMax + 1)]}
                      tickFormatter={(val) => `${Math.round(val)}°`}
                    />
                    <Tooltip
                      formatter={(val, name) => [`${Number(val).toFixed(1)} °C`, name]}
                      contentStyle={{
                        backgroundColor: 'var(--dash-surface, #ffffff)',
                        borderRadius: 8,
                        border: '1px solid var(--dash-border, #cbd5e1)',
                        color: 'var(--dash-text, #0f172a)',
                        fontSize: 12,
                        boxShadow: '0 4px 12px -2px rgba(0, 0, 0, 0.08)',
                        padding: '8px 12px',
                      }}
                      itemStyle={{
                        color: 'var(--dash-text, #0f172a)',
                        fontSize: 12,
                        padding: '2px 0',
                      }}
                      labelStyle={{
                        fontWeight: 700,
                        color: 'var(--dash-text, #0f172a)',
                        marginBottom: 4,
                      }}
                    />
                    <Legend wrapperStyle={{ paddingTop: 8, fontSize: 12 }} />
                    <Line
                      type="monotone"
                      dataKey="temperature"
                      name="Temperature (°C)"
                      stroke="#f97316"
                      strokeWidth={2.5}
                      dot={false}
                      activeDot={{ r: 5 }}
                      connectNulls
                    />
                    <Line
                      type="monotone"
                      dataKey="feelsLike"
                      name="Feels Like (°C)"
                      stroke="#ef4444"
                      strokeWidth={2}
                      dot={false}
                      strokeDasharray="4 4"
                      connectNulls
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="dash-state-box">
                <Info size={20} />
                <span>No hourly data returned by provider.</span>
              </div>
            )}
          </div>

          <div className="dash-card-footer">
            <span>Provider-supplied weather forecast; not an UrbanHeatAI machine-learning prediction.</span>
          </div>
        </div>
      </section>

      <section className="dash-feature-section" aria-labelledby="insights-heading">
        <div className="dash-two-col-grid">
          {/* Left Column: Heat Risk & Guidance */}
          <div className="dash-card dash-feature-guidance-card">
            <div className="dash-card-header">
              <div>
                <span className="dash-card-eyebrow">SAFETY ADVICE</span>
                <h3 className="dash-card-title">Heat Risk & Guidance</h3>
                <p className="dash-card-sub">Based on current weather conditions</p>
              </div>
              <ShieldAlert size={20} style={{ color: riskStyle.color }} />
            </div>

            <div className="dash-guidance-content">
              {riskLoading && recommendations.length === 0 ? (
                <div className="dash-state-box">
                  <LoaderCircle size={20} className="dash-spinning" />
                  <span>Loading safety guidance…</span>
                </div>
              ) : recommendations.length > 0 ? (
                <ul className="dash-rec-list">
                  {recommendations.slice(0, 4).map((rec, idx) => (
                    <li key={idx} className="dash-rec-item">
                      <CheckCircle2 size={16} className="dash-rec-check" />
                      <span>{rec}</span>
                    </li>
                  ))}
                </ul>
              ) : guidanceError ? (
                <div className="dash-state-box error" role="alert">
                  <AlertCircle size={18} />
                  <span>{guidanceError}</span>
                  <button
                    className="dash-inline-retry"
                    type="button"
                    onClick={() => setGuidanceRetry((retry) => retry + 1)}
                  >
                    Retry guidance
                  </button>
                </div>
              ) : (
                <div className="dash-state-box">
                  <Info size={18} />
                  <span>Guidance is unavailable until valid weather values are loaded.</span>
                </div>
              )}
              <button
                type="button"
                className="dash-card-action dash-card-action-risk"
                onClick={() => onNavigate('Recommendations')}
              >
                View All Recommendations <ArrowRight size={12} />
              </button>
            </div>

            <div className="dash-card-footer">
              <span>Rule-based guidance from the backend; follow official local advisories.</span>
            </div>
          </div>

          {/* Right Column: Weather Insights */}
          <div className="dash-card dash-feature-insights-card">
            <div className="dash-card-header">
              <div>
                <span className="dash-card-eyebrow">CURRENT PROVIDER ESTIMATES</span>
                <h3 className="dash-card-title">Weather Insights</h3>
                <p className="dash-card-sub">Current atmospheric conditions</p>
              </div>
              <Lightbulb size={20} style={{ color: '#0284c7' }} />
            </div>

            <div className="dash-insights-content">
              {weather ? (
                <div className="dash-insights-list">
                  {/* Insight 1: Thermal Index */}
                  <div className="dash-insight-item">
                    <div className="dash-insight-icon-box" style={{ color: '#ea580c', background: '#ffedd5' }}>
                      <Thermometer size={16} />
                    </div>
                    <div className="dash-insight-text">
                      <strong>Feels Like</strong>
                      <p>
                        {Number.isFinite(weather.feelsLike)
                          ? `${weather.feelsLike.toFixed(1)}°C apparent vs ${weather.temperature.toFixed(1)}°C air temperature.`
                          : 'Apparent temperature is unavailable.'}
                      </p>
                    </div>
                  </div>

                  {/* Insight 2: Moisture */}
                  <div className="dash-insight-item">
                    <div className="dash-insight-icon-box" style={{ color: '#0ea5e9', background: '#e0f2fe' }}>
                      <Droplets size={16} />
                    </div>
                    <div className="dash-insight-text">
                      <strong>Relative Humidity</strong>
                      <p>
                        {!Number.isFinite(weather.humidity)
                          ? 'Humidity reading is unavailable.'
                          : weather.humidity >= 65
                          ? `High humidity (${weather.humidity.toFixed(0)}%) can reduce evaporative cooling.`
                          : weather.humidity <= 35
                          ? `Low humidity (${weather.humidity.toFixed(0)}%) can increase moisture loss.`
                          : `Humidity is ${weather.humidity.toFixed(0)}%, within the moderate range.`}
                      </p>
                    </div>
                  </div>

                  {/* Insight 3: Wind ventilation */}
                  <div className="dash-insight-item">
                    <div className="dash-insight-icon-box" style={{ color: '#6366f1', background: '#e0e7ff' }}>
                      <Wind size={16} />
                    </div>
                    <div className="dash-insight-text">
                      <strong>Wind & Ventilation</strong>
                      <p>
                        {!Number.isFinite(weather.windSpeed)
                          ? 'Wind-speed reading is unavailable.'
                          : weather.windSpeed < 5
                          ? `Light winds (${weather.windSpeed.toFixed(1)} km/h) provide limited ventilation.`
                          : `Wind is ${weather.windSpeed.toFixed(1)} km/h; ventilation may aid cooling.`}
                      </p>
                    </div>
                  </div>
                </div>
              ) : (
                <div className="dash-state-box">
                  <Info size={20} />
                  <span>Waiting for provider weather estimates to generate insights.</span>
                </div>
              )}
              <button
                type="button"
                className="dash-card-action"
                onClick={() => onNavigate('Live Weather')}
              >
                View Detailed Insights <ArrowRight size={12} />
              </button>
            </div>

            <div className="dash-card-footer">
              <span>Insights use current provider weather estimates; no unmeasured environmental factors are assumed.</span>
            </div>
          </div>
        </div>
      </section>
      </div>

      {/* ── Section F: Compact Location Overview (NO MAP!) ── */}
      <section className="dash-section" aria-labelledby="cities-heading">
        <div className="dash-card dash-city-overview-card">
          <div className="dash-card-header">
            <div>
              <h2 id="cities-heading" className="dash-card-title">Regional Overview <span className="dash-regional-live">(Live conditions)</span></h2>
            </div>
            {overviewLoading && (
              <div className="dash-inline-loading">
                <LoaderCircle size={15} className="dash-spinning" />
                <span>Fetching cities…</span>
              </div>
            )}
          </div>

          <div className="dash-city-grid">
            {overviewReadings.map((city) => {
              const targetTemp = Number.isFinite(city.apparent)
                ? city.apparent
                : Number.isFinite(city.temperature)
                ? city.temperature
                : NaN
              const risk = getRiskCategory(city.available ? targetTemp : NaN)
              const isSelected = city.name.toLowerCase() === location.name.toLowerCase()
              return (
                <div
                  key={city.name}
                  className={`dash-city-card ${isSelected ? 'selected' : ''}`}
                  onClick={() => onSelectLocation(city)}
                  role="button"
                  tabIndex={0}
                  aria-label={`Select ${city.name}, current heat risk ${risk.label}`}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault()
                      onSelectLocation(city)
                    }
                  }}
                >
                  <div className="dash-city-header">
                    <div>
                      <strong className="dash-city-name">{city.name}</strong>
                      <span className="dash-city-state">{city.admin1}</span>
                    </div>
                    <ArrowRight size={14} className="dash-city-arrow" />
                  </div>

                  <div className="dash-city-metrics">
                    <div className="dash-city-reading">
                      <CloudSun size={16} aria-hidden="true" />
                      <strong className="dash-city-metric-val">
                        {city.available && Number.isFinite(city.temperature)
                          ? `${city.temperature.toFixed(1)} °C`
                          : '—'}
                      </strong>
                      <span className="dash-city-badge" style={{ backgroundColor: risk.bg, color: risk.color }}>
                        {risk.label}
                      </span>
                    </div>
                  </div>
                </div>
              )
            })}
          </div>

        </div>
      </section>
      <section className="dash-data-footer" aria-label="Dashboard data status">
        <div className="dash-data-item">
          <CloudSun size={16} />
          <span><strong>Data source</strong><small>{weather?.provider ? formatProviderName(weather.provider) : 'Unavailable'}</small></span>
        </div>
        <div className="dash-data-item">
          <RefreshCw size={15} />
          <span><strong>Last updated</strong><small>{lastUpdated ? lastUpdated.toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' }) : 'Not available'}</small></span>
        </div>
        <div className="dash-data-item">
          <Gauge size={16} />
          <span><strong>City coverage</strong><small>{overviewLoading ? 'Loading city readings…' : `${availableCityCount} of ${OVERVIEW_CITIES.length} cities available`}</small></span>
        </div>
        <div className="dash-data-item">
          <Activity size={16} />
          <span><strong>Assessment</strong><small>Rule-based heat risk · ML not connected to dashboard</small></span>
        </div>
        <span className={`dash-system-status ${weather ? 'is-online' : loading ? 'is-connecting' : 'is-offline'}`}>
          <span />
          {weather ? 'Weather API connected' : loading ? 'Connecting to weather API' : 'Weather API unavailable'}
        </span>
      </section>
    </div>
  )
}
