import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  Activity,
  AlertCircle,
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  Bell,
  CheckCircle2,
  Clock3,
  CloudSun,
  Droplets,
  Download,
  FileText,
  Filter,
  Gauge,
  History,
  Info,
  Lightbulb,
  LoaderCircle,
  MapPin,
  Printer,
  RefreshCw,
  RotateCcw,
  Save,
  ShieldAlert,
  Thermometer,
  Trash2,
  User,
  Wind,
  X,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { apiRequest, apiUrl } from '../api'
import { prefsService } from '../services/index'
import AirQualityDashboard from './AirQualityDashboard'
import CoolZonesView from './CoolZonesView'
import HeatRiskDashboard from './HeatRiskDashboard'
import MicroClimateView from './MicroClimateView'
import HeatCauseView from './HeatCauseView'
import './AnalysisWorkspace.css'

// ─── constants ────────────────────────────────────────────────────────────────
const SAMPLE_CITIES = [
  { name: 'Delhi', latitude: 28.6139, longitude: 77.209 },
  { name: 'Jaipur', latitude: 26.9124, longitude: 75.7873 },
  { name: 'Bhopal', latitude: 23.2599, longitude: 77.4126 },
  { name: 'Mumbai', latitude: 19.076, longitude: 72.8777 },
  { name: 'Lucknow', latitude: 26.8467, longitude: 80.9462 },
  { name: 'Chennai', latitude: 13.0827, longitude: 80.2707 },
  { name: 'Kolkata', latitude: 22.5726, longitude: 88.3639 },
  { name: 'Hyderabad', latitude: 17.385, longitude: 78.4867 },
]

const RISK_COLORS = {
  LOW: '#22c55e',
  MODERATE: '#f59e0b',
  HIGH: '#f97316',
  EXTREME: '#ef4444',
}

// ─── utilities ────────────────────────────────────────────────────────────────
function coordinateQuery(location, extra = {}) {
  return new URLSearchParams({
    latitude: String(location.latitude),
    longitude: String(location.longitude),
    ...extra,
  }).toString()
}

function validNumber(value) {
  return value !== null && value !== undefined && value !== '' && Number.isFinite(Number(value))
}

function displayValue(value, suffix = '', digits = 1) {
  return validNumber(value) ? `${Number(value).toFixed(digits)}${suffix}` : '—'
}

function formatProviderName(provider) {
  const name = String(provider).replace(/[_-]+/g, ' ').trim()
  return name.replace(/^open\s+meteo\b/i, 'Open-Meteo')
    .replace(/\b(?!Meteo\b)[a-z]/g, character => character.toUpperCase())
}

function formatLocalTime(value) {
  const match = /^(\d{4}-\d{2}-\d{2})T(\d{2}):(\d{2})/.exec(value || '')
  if (!match) return value || 'Unavailable'
  const hours = Number(match[2])
  const date = new Date(`${match[1]}T00:00:00Z`)
  const dateLabel = Number.isNaN(date.getTime())
    ? match[1]
    : new Intl.DateTimeFormat('en-IN', {
        month: 'short',
        day: 'numeric',
        timeZone: 'UTC',
      }).format(date)
  return `${dateLabel} · ${hours % 12 || 12}:${match[3]} ${hours < 12 ? 'AM' : 'PM'}`
}

function riskLevel(apparent) {
  if (!Number.isFinite(apparent)) return 'LOW'
  if (apparent >= 38) return 'EXTREME'
  if (apparent >= 35) return 'HIGH'
  if (apparent >= 32) return 'MODERATE'
  return 'LOW'
}

function downloadText(text, filename, mime = 'text/plain') {
  const blob = new Blob([text], { type: mime })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

// ─── shared subcomponents ─────────────────────────────────────────────────────
function PageHeading({ eyebrow, title, description, location, badge }) {
  return (
    <section className="welcome-section">
      <div>
        <div className="eyebrow">
          <span className="eyebrow-line" />
          {eyebrow}
        </div>
        <h1>{title}<span className="heading-period">.</span></h1>
        <p className="welcome-description">{description}</p>
      </div>
      {(location || badge) && (
        <div className="date-badge">
          {location && <><MapPin size={17} /><span>{location.name}</span></>}
          {badge && badge}
        </div>
      )}
    </section>
  )
}

function RequestState({ loading, error, onRetry, children }) {
  return (
    <>
      {error && (
        <div className="analysis-error" role="alert">
          <AlertCircle size={18} />
          <span>
            {error}
            {onRetry && (
              <button className="analysis-retry-inline" onClick={onRetry} type="button">
                Retry
              </button>
            )}
          </span>
        </div>
      )}
      {loading ? (
        <div className="analysis-loading">
          <LoaderCircle size={22} className="refresh-spinning" />
          <span>Connecting to the UrbanHeatAI backend…</span>
        </div>
      ) : children}
    </>
  )
}

function Metric({ icon: Icon, label, value, description, accent }) {
  return (
    <article className="analysis-metric" style={accent ? { borderTopColor: accent, borderTopWidth: 3 } : {}}>
      <div className="analysis-metric-icon" style={accent ? { color: accent, background: `${accent}22` } : {}}>
        <Icon size={19} />
      </div>
      <span>{label}</span>
      <strong>{value}</strong>
      {description && <small>{description}</small>}
    </article>
  )
}

function ActionButton({ loading, children, onClick, disabled = false, variant = 'primary' }) {
  return (
    <button
      className={variant === 'secondary' ? 'analysis-secondary' : 'analysis-action'}
      type="button"
      onClick={onClick}
      disabled={loading || disabled}
    >
      {loading
        ? <LoaderCircle size={16} className="refresh-spinning" />
        : <RefreshCw size={16} />}
      {loading ? 'Loading…' : children}
    </button>
  )
}

function EmptyState({ icon: Icon = Info, title, description }) {
  return (
    <div className="analysis-empty-state">
      <div className="analysis-empty-icon"><Icon size={28} /></div>
      <h3>{title}</h3>
      <p>{description}</p>
    </div>
  )
}

function RiskBadge({ level }) {
  const map = {
    LOW: { label: 'Low', cls: 'badge-low' },
    MODERATE: { label: 'Moderate', cls: 'badge-moderate' },
    HIGH: { label: 'High', cls: 'badge-high' },
    EXTREME: { label: 'Extreme', cls: 'badge-extreme' },
    UNAVAILABLE: { label: 'Unavailable', cls: 'badge-unknown' },
    UNKNOWN: { label: 'Unknown', cls: 'badge-unknown' },
  }
  const entry = map[level?.toUpperCase?.()] ?? map.UNKNOWN
  return <span className={`risk-badge ${entry.cls}`}>{entry.label}</span>
}

function getComparisonLocations(selectedLocation) {
  const latitude = Number(selectedLocation?.latitude)
  const longitude = Number(selectedLocation?.longitude)
  if (
    selectedLocation?.name === 'India'
    || !Number.isFinite(latitude)
    || !Number.isFinite(longitude)
  ) {
    return SAMPLE_CITIES
  }
  const key = `${latitude.toFixed(5)},${longitude.toFixed(5)}`
  if (SAMPLE_CITIES.some(city => `${city.latitude.toFixed(5)},${city.longitude.toFixed(5)}` === key)) {
    return SAMPLE_CITIES
  }
  return [...SAMPLE_CITIES, { ...selectedLocation, latitude, longitude }]
}

async function fetchCityReadings(signal, locations = SAMPLE_CITIES) {
  const results = new Array(locations.length)
  let nextIndex = 0
  const workerCount = Math.min(3, locations.length)
  await Promise.all(Array.from({ length: workerCount }, async () => {
    while (nextIndex < locations.length) {
      const index = nextIndex
      nextIndex += 1
      const city = locations[index]
      try {
        const payload = await apiRequest(`/api/v1/weather/current?${coordinateQuery(city)}`, { signal })
        const current = payload?.data?.current
        if (!validNumber(current?.temperature_c) || !validNumber(current?.relative_humidity_percent)) {
          throw new Error(`Missing data for ${city.name}.`)
        }
        results[index] = {
          status: 'fulfilled',
          value: {
            ...city,
            temperature_c: Number(current.temperature_c),
            humidity_percent: Number(current.relative_humidity_percent),
            apparent_temperature_c: validNumber(current.apparent_temperature_c) ? Number(current.apparent_temperature_c) : null,
            wind_speed_kmh: validNumber(current.wind_speed_kmh) ? Number(current.wind_speed_kmh) : null,
            observation_time: current.time || null,
            data_source: payload?.provider || 'Weather provider',
            data_kind: payload?.data?.raw_metadata?.forecast_type
              ? 'forecast'
              : 'provider weather data',
          },
        }
      } catch (reason) {
        results[index] = { status: 'rejected', reason }
      }
    }
  }))
  const readings = results.filter(r => r.status === 'fulfilled').map(r => r.value)
  if (readings.length === 0) {
    const firstFailure = results.find(r => r.status === 'rejected')?.reason
    const backendUnavailable = firstFailure instanceof TypeError && /failed to fetch/i.test(firstFailure.message)
    const failedCities = results
      .map((item, index) => item.status === 'rejected' ? locations[index].name : null)
      .filter(Boolean)
    const message = backendUnavailable
      ? 'Could not reach the FastAPI backend. Start it on port 8000 and retry.'
      : `No live weather returned for ${failedCities.join(', ')}. ${firstFailure?.message || 'Check the weather provider and retry.'}`
    throw new Error(message)
  }
  return {
    readings,
    failedCount: results.length - readings.length,
    failures: results.flatMap((item, index) => item.status === 'rejected'
      ? [{ city: locations[index].name, reason: item.reason?.message || 'Weather unavailable' }]
      : []),
  }
}

// ═══════════════════════════════════════════════════════════════════════════════
// FORECAST
// ═══════════════════════════════════════════════════════════════════════════════
function ForecastView({ location, weather, onRefreshWeather }) {
  const { latitude, longitude } = location
  const [forecast, setForecast] = useState(null)
  const [airQuality, setAirQuality] = useState(null)
  const [loading, setLoading] = useState(true)
  const [forecastError, setForecastError] = useState('')
  const [airQualityError, setAirQualityError] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)
  const [activeTab, setActiveTab] = useState('Overview')
  const overviewRef = useRef(null)
  const hourlyRef = useRef(null)
  const dailyRef = useRef(null)
  const detailsRef = useRef(null)
  const refreshWeatherRef = useRef(onRefreshWeather)
  const locationName = [location.name, location.admin2, location.admin1, location.country]
    .filter(Boolean)
    .join(', ')

  useEffect(() => {
    refreshWeatherRef.current = onRefreshWeather
  }, [onRefreshWeather])

  useEffect(() => {
    const controller = new AbortController()

    Promise.allSettled([
      apiRequest(`/api/v1/forecast?${coordinateQuery({ latitude, longitude }, { hours: '168' })}`, {
        signal: controller.signal,
      }),
      apiRequest(`/api/v1/air-quality?${coordinateQuery({ latitude, longitude })}`, {
        signal: controller.signal,
      }),
    ]).then(([forecastResult, airQualityResult]) => {
      if (controller.signal.aborted) return
      if (forecastResult.status === 'fulfilled') {
        setForecast(forecastResult.value)
      } else {
        setForecast(null)
        setForecastError(forecastResult.reason?.message || 'Forecast provider request failed.')
      }
      if (airQualityResult.status === 'fulfilled') {
        setAirQuality(airQualityResult.value)
      } else {
        setAirQuality(null)
        setAirQualityError(airQualityResult.reason?.message || 'Air-quality provider request failed.')
      }
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false)
    })

    return () => controller.abort()
  }, [latitude, longitude, refreshKey])

  useEffect(() => {
    const intervalId = window.setInterval(() => {
      setLoading(true)
      setRefreshKey(value => value + 1)
      refreshWeatherRef.current?.()
    }, 15 * 60 * 1000)
    return () => window.clearInterval(intervalId)
  }, [latitude, longitude])

  const points = Array.isArray(forecast?.points) ? forecast.points : []
  const validPoints = points.filter(point => point && typeof point.time === 'string')
  const next24Points = validPoints.slice(0, 24)
  const chartPoints = next24Points.filter((_, index) => index % 3 === 0)
  const chartData = chartPoints.map(point => {
    const hour = /^T?(\d{2}):(\d{2})/.exec(point.time.slice(10))
    const hourNumber = hour ? Number(hour[1]) : null
    return {
      time: hourNumber === null
        ? point.time
        : `${hourNumber % 12 || 12}${Number(hour[2]) ? `:${hour[2]}` : ''} ${hourNumber < 12 ? 'AM' : 'PM'}`,
      temperature: validNumber(point.temperature_c) ? Number(point.temperature_c) : null,
      feelsLike: validNumber(point.apparent_temperature_c) ? Number(point.apparent_temperature_c) : null,
      humidity: validNumber(point.relative_humidity_percent) ? Number(point.relative_humidity_percent) : null,
      precipitation: validNumber(point.precipitation_mm) ? Number(point.precipitation_mm) : null,
      precipitationProbability: validNumber(point.precipitation_probability_percent)
        ? Number(point.precipitation_probability_percent)
        : null,
      windSpeed: validNumber(point.wind_speed_kmh) ? Number(point.wind_speed_kmh) : null,
    }
  })
  const precipitationChartData = next24Points.map(point => {
    const hour = /^T?(\d{2}):(\d{2})/.exec(point.time.slice(10))
    const hourNumber = hour ? Number(hour[1]) : null
    return {
      time: hourNumber === null
        ? point.time
        : `${hourNumber % 12 || 12}${Number(hour[2]) ? `:${hour[2]}` : ''} ${hourNumber < 12 ? 'AM' : 'PM'}`,
      probability: validNumber(point.precipitation_probability_percent)
        ? Number(point.precipitation_probability_percent)
        : null,
    }
  })

  const dailyForecast = [...validPoints.reduce((days, point) => {
    const date = point.time.slice(0, 10)
    if (!days.has(date)) days.set(date, [])
    days.get(date).push(point)
    return days
  }, new Map())].map(([date, dayPoints]) => {
    const values = field => dayPoints.map(point => point[field]).filter(validNumber).map(Number)
    const temperatures = values('temperature_c')
    const apparentTemperatures = values('apparent_temperature_c')
    const humidity = values('relative_humidity_percent')
    const winds = values('wind_speed_kmh')
    const rain = values('precipitation_mm')
    const rainChance = values('precipitation_probability_percent')
    const parsedDate = new Date(`${date}T00:00:00Z`)
    return {
      date,
      label: Number.isNaN(parsedDate.getTime())
        ? date
        : new Intl.DateTimeFormat('en-IN', {
            weekday: 'short',
            month: 'short',
            day: 'numeric',
            timeZone: 'UTC',
          }).format(parsedDate),
      low: temperatures.length ? Math.min(...temperatures) : null,
      high: temperatures.length ? Math.max(...temperatures) : null,
      apparentHigh: apparentTemperatures.length ? Math.max(...apparentTemperatures) : null,
      humidity: humidity.length ? humidity.reduce((sum, value) => sum + value, 0) / humidity.length : null,
      wind: winds.length ? winds.reduce((sum, value) => sum + value, 0) / winds.length : null,
      precipitation: rain.length ? rain.reduce((sum, value) => sum + value, 0) : null,
      precipitationProbability: rainChance.length ? Math.max(...rainChance) : null,
    }
  })

  const temperatures = next24Points.map(point => point.temperature_c).filter(validNumber).map(Number)
  const maxTemp = temperatures.length ? Math.max(...temperatures) : null
  const minTemp = temperatures.length ? Math.min(...temperatures) : null
  const rainProbabilities = next24Points
    .map(point => point.precipitation_probability_percent)
    .filter(validNumber)
    .map(Number)
  const maxRainProbability = rainProbabilities.length ? Math.max(...rainProbabilities) : null
  const hourlyRain = next24Points.map(point => point.precipitation_mm).filter(validNumber).map(Number)
  const totalRain = hourlyRain.length ? hourlyRain.reduce((sum, value) => sum + value, 0) : null
  const windReadings = next24Points.map(point => point.wind_speed_kmh).filter(validNumber).map(Number)
  const maxWind = windReadings.length ? Math.max(...windReadings) : null
  const timezone = forecast?.timezone || weather?.timezone || location.timezone || 'Unavailable'
  const coordinates = `${Number(location.latitude).toFixed(4)}°N, ${Number(location.longitude).toFixed(4)}°E`
  const source = formatProviderName(forecast?.source || forecast?.provider || 'Open-Meteo')
  const currentAqi = airQuality?.data?.current
  const usAqi = validNumber(currentAqi?.us_aqi) ? Number(currentAqi.us_aqi) : null
  const aqiCategory = usAqi === null ? null
    : usAqi <= 50 ? { label: 'Good', color: '#16a34a' }
    : usAqi <= 100 ? { label: 'Moderate', color: '#d97706' }
    : usAqi <= 150 ? { label: 'Unhealthy for sensitive groups', color: '#ea580c' }
    : usAqi <= 200 ? { label: 'Unhealthy', color: '#dc2626' }
    : usAqi <= 300 ? { label: 'Very unhealthy', color: '#7e22ce' }
    : { label: 'Hazardous', color: '#7f1d1d' }
  const aqiValues = currentAqi ? [
    ['PM2.5', currentAqi.pm2_5],
    ['PM10', currentAqi.pm10],
    ['O₃', currentAqi.ozone],
  ].filter(([, value]) => validNumber(value)) : []
  const currentTemperature = validNumber(weather?.temperature) ? Number(weather.temperature) : null
  const currentFeelsLike = validNumber(weather?.feelsLike) ? Number(weather.feelsLike) : null
  const currentHeatRisk = currentFeelsLike === null ? 'UNKNOWN' : riskLevel(currentFeelsLike)
  const lastUpdated = weather?.observationTime || currentAqi?.time || forecast?.generated_at

  function navigateForecastTab(tab) {
    setActiveTab(tab)
    const target = tab === 'Overview' ? overviewRef.current
      : tab === '24-Hour' ? hourlyRef.current
      : tab === 'Daily' || tab === '7-Day' ? dailyRef.current
      : detailsRef.current
    target?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  function refreshForecast() {
    setLoading(true)
    setForecastError('')
    setAirQualityError('')
    setRefreshKey(value => value + 1)
    onRefreshWeather?.()
  }

  return (
    <div className="analysis-page forecast-dashboard">
      <header className="forecast-dashboard-heading" ref={overviewRef}>
        <div>
          <h1><Activity size={20} /> Forecast <span /></h1>
          <p>Accurate provider forecasts and current conditions for your selected location.</p>
        </div>
        <button type="button" className="forecast-refresh-button" onClick={refreshForecast} disabled={loading}>
          <RefreshCw size={14} className={loading ? 'refresh-spinning' : ''} />
          {loading ? 'Refreshing…' : 'Refresh forecast'}
        </button>
      </header>

      <section className="forecast-meta-strip" aria-label="Forecast data information">
        <div><MapPin size={15} /><span><small>Location</small><strong>{locationName}</strong></span></div>
        <div><Gauge size={15} /><span><small>Coordinates</small><strong>{coordinates}</strong></span></div>
        <div><Clock3 size={15} /><span><small>Timezone</small><strong>{timezone}</strong></span></div>
        <div><CloudSun size={15} /><span><small>Data provider</small><strong>{source}</strong></span></div>
        <div><RefreshCw size={14} /><span><small>Last updated</small><strong>{formatLocalTime(lastUpdated)}</strong></span></div>
      </section>

      <nav className="forecast-tabs" aria-label="Forecast sections">
        {['Overview', '24-Hour', 'Daily', '7-Day', 'Details'].map(tab => (
          <button
            type="button"
            key={tab}
            className={activeTab === tab ? 'active' : ''}
            aria-current={activeTab === tab ? 'page' : undefined}
            onClick={() => navigateForecastTab(tab)}
          >
            {tab}
          </button>
        ))}
      </nav>

      {forecastError && (
        <div className="forecast-dashboard-error" role="alert">
          <AlertCircle size={16} /><span>{forecastError}</span>
          <button type="button" onClick={refreshForecast}>Retry</button>
        </div>
      )}

      <section className="forecast-main-grid">
        <article className="forecast-today-card">
          <span className="forecast-card-eyebrow">Today's overview</span>
          <div className="forecast-current-reading">
            <Thermometer size={50} />
            <div>
              <strong>{currentTemperature === null ? '—' : currentTemperature.toFixed(1)}<small>°C</small></strong>
              <span>{weather ? 'Current provider air-temperature estimate' : 'Current provider estimate unavailable'}</span>
            </div>
          </div>
          <div className="forecast-current-location">
            <strong>{location.name}</strong>
            <span>{currentFeelsLike === null ? 'Feels-like temperature unavailable' : `Feels like ${currentFeelsLike.toFixed(1)}°C`}</span>
            {currentFeelsLike !== null && <span className={`forecast-risk-pill risk-${currentHeatRisk.toLowerCase()}`}>{currentHeatRisk} apparent-temperature category · rule-based</span>}
          </div>
          <div className="forecast-current-range">
            <span><ArrowDown size={13} /> Min <strong>{minTemp === null ? '—' : `${minTemp.toFixed(1)}°C`}</strong></span>
            <span><ArrowUp size={13} /> Max <strong>{maxTemp === null ? '—' : `${maxTemp.toFixed(1)}°C`}</strong></span>
          </div>
          <div className="forecast-current-observation">
            <Clock3 size={13} /> Provider time {formatLocalTime(weather?.observationTime)}
          </div>
        </article>

        <section className="forecast-dashboard-card forecast-hourly-card" ref={hourlyRef}>
          <div className="forecast-card-heading">
            <h2><Activity size={15} /> 24-Hour Forecast</h2>
            <span className="forecast-source-badge">Hourly · {source}</span>
          </div>
          {loading && validPoints.length === 0 && <div className="forecast-inline-state"><LoaderCircle size={16} className="refresh-spinning" /> Loading hourly forecast…</div>}
          {!loading && !forecastError && chartData.length > 0 && (
            <>
              <div className="forecast-dashboard-chart">
                <ResponsiveContainer width="100%" height={145}>
                  <LineChart data={chartData} margin={{ top: 8, right: 12, left: -14, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--border, #e5edef)" />
                    <XAxis dataKey="time" tickLine={false} axisLine={false} minTickGap={12} tick={{ fontSize: 9, fill: 'var(--muted, #71838b)' }} />
                    <YAxis tickLine={false} axisLine={false} unit="°" tick={{ fontSize: 9, fill: 'var(--muted, #71838b)' }} />
                    <Tooltip formatter={value => validNumber(value) ? `${Number(value).toFixed(1)} °C` : 'Unavailable'} />
                    <Legend wrapperStyle={{ fontSize: 10 }} />
                    <Line type="monotone" dataKey="temperature" name="Temperature (°C)" stroke="#ff6b1a" strokeWidth={2} dot={{ r: 2 }} connectNulls={false} />
                    <Line type="monotone" dataKey="feelsLike" name="Feels like (°C)" stroke="#ff8b45" strokeWidth={1.8} strokeDasharray="5 4" dot={false} connectNulls={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
              <div className="forecast-hourly-table-wrap">
                <table className="forecast-hourly-table">
                  <thead><tr><th>Local time</th>{chartData.map((point, index) => <th key={`${point.time}-${index}`}>{point.time}</th>)}</tr></thead>
                  <tbody>
                    <tr><th>Temp (°C)</th>{chartData.map((point, index) => <td key={index}>{validNumber(point.temperature) ? point.temperature.toFixed(1) : '—'}</td>)}</tr>
                    <tr><th>Feels like (°C)</th>{chartData.map((point, index) => <td key={index}>{validNumber(point.feelsLike) ? point.feelsLike.toFixed(1) : '—'}</td>)}</tr>
                    <tr><th>Precip (mm)</th>{chartData.map((point, index) => <td key={index}>{validNumber(point.precipitation) ? point.precipitation.toFixed(1) : '—'}</td>)}</tr>
                    <tr><th>Wind (km/h)</th>{chartData.map((point, index) => <td key={index}>{validNumber(point.windSpeed) ? point.windSpeed.toFixed(1) : '—'}</td>)}</tr>
                    <tr><th>Humidity (%)</th>{chartData.map((point, index) => <td key={index}>{validNumber(point.humidity) ? point.humidity.toFixed(0) : '—'}</td>)}</tr>
                  </tbody>
                </table>
              </div>
            </>
          )}
          {!loading && !forecastError && chartData.length === 0 && <div className="forecast-inline-state">Hourly forecast data is unavailable.</div>}
          <p className="forecast-card-note">Provider-supplied weather forecast; not a prediction from the trained ML model.</p>
        </section>

        <section className="forecast-dashboard-card forecast-daily-card" ref={dailyRef}>
          <div className="forecast-card-heading">
            <h2><Clock3 size={15} /> 7-Day Forecast</h2>
            <span className="forecast-source-badge">Daily summary</span>
          </div>
          {loading && dailyForecast.length === 0 && <div className="forecast-inline-state"><LoaderCircle size={16} className="refresh-spinning" /> Loading daily forecast…</div>}
          {!loading && !forecastError && dailyForecast.length > 0 && (
            <div className="forecast-daily-table-wrap">
              <table className="forecast-daily-table">
                <thead><tr><th>Day</th><th>Min (°C)</th><th>Max (°C)</th><th>Precip (mm)</th></tr></thead>
                <tbody>
                  {dailyForecast.slice(0, 7).map(day => (
                    <tr key={day.date}>
                      <th>{day.label}</th>
                      <td>{displayValue(day.low, '', 1)}</td>
                      <td>{displayValue(day.high, '', 1)}</td>
                      <td>{displayValue(day.precipitation, '', 1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {!loading && !forecastError && dailyForecast.length === 0 && <div className="forecast-inline-state">Daily forecast data is unavailable.</div>}
          <p className="forecast-card-note">Daily high, low and precipitation are summarized from hourly provider estimates.</p>
        </section>
      </section>

      <section className="forecast-insights-grid" ref={detailsRef}>
        <article className="forecast-dashboard-card">
          <div className="forecast-card-heading">
            <h2><Droplets size={15} /> Precipitation Probability</h2>
            <span className="forecast-source-badge">Next 24 hours</span>
          </div>
          {precipitationChartData.some(point => validNumber(point.probability)) ? (
            <div className="forecast-insight-chart">
              <ResponsiveContainer width="100%" height={145}>
                <LineChart data={precipitationChartData} margin={{ top: 8, right: 8, left: 0, bottom: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--border, #e5edef)" />
                  <XAxis dataKey="time" interval={3} tickLine={false} axisLine={false} tick={{ fontSize: 9, fill: 'var(--muted, #71838b)' }} />
                  <YAxis
                    domain={[0, 100]}
                    ticks={[0, 25, 50, 75, 100]}
                    unit="%"
                    tickLine={false}
                    axisLine={false}
                    tick={{ fontSize: 9, fill: 'var(--muted, #71838b)' }}
                  />
                  <Tooltip
                    labelFormatter={label => `${label} · ${timezone}`}
                    formatter={value => [`${Number(value).toFixed(0)}%`, 'Precipitation probability']}
                  />
                  <Line
                    type="linear"
                    dataKey="probability"
                    name="Precipitation probability"
                    stroke="#4388ed"
                    strokeWidth={2}
                    dot={{ r: 2, fill: '#4388ed', strokeWidth: 0 }}
                    activeDot={{ r: 4 }}
                    connectNulls={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : <div className="forecast-inline-state">{forecastError || (loading ? 'Loading forecast…' : 'Precipitation probability data unavailable.')}</div>}
        </article>

        <article className="forecast-dashboard-card forecast-current-details">
          <div className="forecast-card-heading"><h2><Wind size={15} /> Current Conditions</h2></div>
          <div className="forecast-condition-grid">
            <div><Wind size={16} /><span>Wind speed</span><strong>{displayValue(weather?.windSpeed, ' km/h')}</strong></div>
            <div><Droplets size={16} /><span>Humidity</span><strong>{displayValue(weather?.humidity, '%', 0)}</strong></div>
            <div><Gauge size={16} /><span>Wind direction</span><strong>{displayValue(weather?.windDirection, '°', 0)}</strong></div>
            <div><CloudSun size={16} /><span>UV index</span><strong>{displayValue(weather?.uvIndex, '', 1)}</strong></div>
          </div>
          <p className="forecast-card-note">Current provider estimates for {location.name}; unavailable values are not estimated.</p>
        </article>

        <article className="forecast-dashboard-card forecast-aqi-card">
          <div className="forecast-card-heading">
            <h2><Activity size={15} /> Air Quality</h2>
            <span className="forecast-source-badge">Current · US AQI</span>
          </div>
          {airQualityError && <div className="forecast-inline-error" role="alert"><AlertCircle size={14} />{airQualityError}</div>}
          {!airQualityError && usAqi !== null && aqiCategory && (
            <>
              <div className="forecast-aqi-summary">
                <strong style={{ color: aqiCategory.color }}>{Math.round(usAqi)}</strong>
                <span style={{ color: aqiCategory.color }}>{aqiCategory.label}</span>
              </div>
              <div className="forecast-aqi-pollutants">
                {aqiValues.map(([name, value]) => <span key={name}>{name}<strong>{Number(value).toFixed(1)} µg/m³</strong></span>)}
              </div>
              <p className="forecast-card-note">Provider estimates for the selected coordinates, not certified station readings.</p>
            </>
          )}
          {!airQualityError && usAqi === null && <div className="forecast-inline-state">{loading ? 'Loading current air quality…' : 'Current AQI is unavailable.'}</div>}
        </article>

        <article className="forecast-dashboard-card forecast-expect-card">
          <div className="forecast-card-heading"><h2><Info size={15} /> What to Expect</h2></div>
          <ul>
            <li><Thermometer size={14} /><span>Forecast range: <strong>{minTemp === null || maxTemp === null ? 'Unavailable' : `${minTemp.toFixed(1)}–${maxTemp.toFixed(1)}°C`}</strong></span></li>
            <li><Droplets size={14} /><span>Highest hourly rain chance: <strong>{maxRainProbability === null ? 'Not provided' : `${maxRainProbability.toFixed(0)}%`}</strong></span></li>
            <li><CloudSun size={14} /><span>Forecast precipitation: <strong>{totalRain === null ? 'Not provided' : `${totalRain.toFixed(1)} mm`}</strong></span></li>
            <li><Wind size={14} /><span>Maximum hourly wind: <strong>{maxWind === null ? 'Not provided' : `${maxWind.toFixed(1)} km/h`}</strong></span></li>
          </ul>
          <p className="forecast-card-note">Summary is calculated only from available provider forecast values.</p>
        </article>
      </section>

      <footer className="forecast-dashboard-footer">
        <span><CloudSun size={15} /><small>Forecast source<strong>{source}</strong></small></span>
        <span><Gauge size={15} /><small>Forecast model<strong>Provider numerical weather forecast</strong></small></span>
        <span><RefreshCw size={15} /><small>Refresh<strong>Every 15 minutes · manual refresh</strong></small></span>
        <span><Clock3 size={15} /><small>Coverage<strong>{dailyForecast.length ? `${Math.min(7, dailyForecast.length)} days · hourly data` : 'Unavailable'}</strong></small></span>
        <span className={`forecast-system-status ${forecast && !forecastError ? 'is-ready' : ''}`}>
          {loading ? <LoaderCircle size={13} className="refresh-spinning" /> : <CheckCircle2 size={13} />}
          {loading ? 'Updating' : forecast && !forecastError ? 'Forecast available' : 'Forecast unavailable'}
        </span>
      </footer>
    </div>
  )
}

// ═══════════════════════════════════════════════════════════════════════════════
// CITY COMPARISON
// ═══════════════════════════════════════════════════════════════════════════════
function LocationComparisonView({ selectedLocation }) {
  const [comparison, setComparison] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const requestRef = useRef(null)
  const isMountedRef = useRef(true)
  const hasRunAnalysis = useRef(false)
  const comparisonLocations = useMemo(
    () => getComparisonLocations(selectedLocation),
    [selectedLocation],
  )

  useEffect(() => {
    isMountedRef.current = true
    return () => {
      isMountedRef.current = false
      requestRef.current?.abort()
    }
  }, [])

  const runAnalysis = useCallback(async () => {
    hasRunAnalysis.current = true
    requestRef.current?.abort()
    const controller = new AbortController()
    requestRef.current = controller
    setLoading(true)
    setError('')
    try {
      const { readings, failedCount, failures } = await fetchCityReadings(
        controller.signal,
        comparisonLocations,
      )
      if (controller.signal.aborted) return
      if (readings.length < 2) {
        setComparison({
          readings,
          failedCount,
          failures,
          result: null,
          updatedAt: new Date().toISOString(),
        })
        setError(`Only ${readings.length} live location returned usable data. The comparison API requires at least two locations.`)
        return
      }
      const heatmap = await apiRequest('/api/v1/heatmap', {
        method: 'POST',
        body: JSON.stringify(readings),
        signal: controller.signal,
      })
      if (controller.signal.aborted) return
      const riskByCoordinates = new Map((heatmap.locations || []).map(item => [
        `${Number(item.latitude).toFixed(5)},${Number(item.longitude).toFixed(5)}`,
        item.risk_level,
      ]))
      const locations = readings.map(item => ({
        ...item,
        risk_level: riskByCoordinates.get(`${item.latitude.toFixed(5)},${item.longitude.toFixed(5)}`),
      }))
      if (locations.some(item => !item.risk_level)) {
        throw new Error('The heat-risk service did not return a classification for every live location.')
      }
      const result = await apiRequest('/api/v1/locations/compare', {
        method: 'POST',
        body: JSON.stringify(locations),
        signal: controller.signal,
      })
      if (!controller.signal.aborted && isMountedRef.current) {
        setComparison({
          result,
          readings,
          failedCount,
          failures,
          updatedAt: new Date().toISOString(),
        })
      }
    } catch (requestError) {
      if (requestError.name !== 'AbortError' && !controller.signal.aborted && isMountedRef.current) {
        const message = requestError instanceof TypeError && /failed to fetch/i.test(requestError.message)
          ? 'Could not reach the FastAPI backend. Confirm it is running on port 8000, then retry.'
          : requestError.message || 'Live location comparison failed.'
        setError(message)
      }
    } finally {
      if (!controller.signal.aborted && isMountedRef.current) setLoading(false)
    }
  }, [comparisonLocations])

  useEffect(() => {
    if (hasRunAnalysis.current) runAnalysis()
  }, [comparisonLocations, runAnalysis])

  return (
    <div className="location-comparison-dashboard">
      <header className="comparison-heading">
        <div>
          <span className="comparison-eyebrow"><i /> Live multi-city analysis</span>
          <h1>Location Comparison<span>.</span></h1>
          <p>Compare provider weather data and backend-calculated heat-risk categories across Indian cities.</p>
        </div>
      </header>

      <div className="comparison-toolbar">
        <span>Uses {comparisonLocations.length} preset and selected locations · provider sources are identified</span>
        <button type="button" className="comparison-run-button" onClick={runAnalysis} disabled={loading}>
          {loading ? <LoaderCircle size={15} className="refresh-spinning" /> : <RefreshCw size={15} />}
          {loading ? 'Fetching live data…' : comparison ? 'Refresh live analysis' : 'Run live analysis'}
        </button>
      </div>

      {error && (
        <div className="comparison-error" role="alert">
          <AlertCircle size={16} />
          <span>{error}</span>
          <button type="button" onClick={runAnalysis} disabled={loading}>Retry</button>
        </div>
      )}

      {!comparison && !loading && error && (
        <div className="comparison-empty comparison-unavailable" role="status">
          <span><MapPin size={27} /></span>
          <h2>No live comparison data</h2>
          <p>Current weather could not be retrieved, so there are no real readings to compare. Retry when the weather provider is available.</p>
        </div>
      )}

      {loading && !comparison && (
        <div className="comparison-loading" role="status">
          <LoaderCircle size={22} className="refresh-spinning" />
          <span>Fetching provider weather data and calculating backend heat-risk for selected locations…</span>
        </div>
      )}

      {!comparison && !loading && !error && (
        <div className="comparison-empty">
          <span><MapPin size={27} /></span>
          <h2>No analysis yet</h2>
          <p>Click “Run live analysis” to fetch current weather for the preset locations and your selected location.</p>
        </div>
      )}

      {comparison && (
        <>
          {comparison.result && (
            <div className="comparison-source-note" role="note">
              {comparison.readings.some(reading => reading.data_kind === 'forecast')
                ? 'MET Norway fallback supplies numerical forecast values, not station observations.'
                : 'Weather values are supplied by the configured weather provider.'}
            </div>
          )}
          {loading && <div className="comparison-refreshing"><LoaderCircle size={13} className="refresh-spinning" /> Updating live readings; previous results remain visible.</div>}
          {comparison.result ? (
            <>
              <section className="comparison-metrics">
                <ComparisonMetric icon={Thermometer} label="Average temperature" value={displayValue(comparison.result.average_temperature_c, ' °C')} detail="Across returned live locations" color="orange" />
                <ComparisonMetric icon={Droplets} label="Average humidity" value={displayValue(comparison.result.average_humidity_percent, '%', 0)} detail="Across returned live locations" color="blue" />
                <ComparisonMetric icon={MapPin} label="Locations compared" value={comparison.result.total_locations} detail={`of ${comparisonLocations.length} preset and selected locations`} color="green" />
                <ComparisonMetric icon={ShieldAlert} label="Highest heat risk" value={comparison.result.highest_risk_location?.risk_level || '—'} detail={comparison.result.highest_risk_location?.name || 'No classification'} color="red" />
              </section>

              <section className="comparison-extremes">
                <ComparisonExtreme label="Hottest location" location={comparison.result.hottest_location} type="hot" />
                <ComparisonExtreme label="Coolest location" location={comparison.result.coolest_location} type="cool" />
                <ComparisonExtreme label="Highest risk" location={comparison.result.highest_risk_location} type="risk" />
              </section>

              <section className="comparison-results-grid">
                <article className="comparison-panel comparison-chart-panel">
                  <div className="comparison-panel-heading">
                    <div>
                      <h2>Provider temperature comparison</h2>
                      <p>
                        {comparison.readings.some(reading => reading.data_kind === 'forecast')
                          ? 'MET Norway numerical forecast · °C'
                          : 'Current provider weather data · °C'}
                      </p>
                    </div>
                    <span>{comparison.readings.length} locations</span>
                  </div>
                  <div className="comparison-chart">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={comparison.result.locations} margin={{ top: 8, right: 10, left: -18, bottom: 3 }}>
                        <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e8edf2" />
                        <XAxis dataKey="name" tickLine={false} axisLine={false} interval={0} tick={{ fontSize: 9 }} />
                        <YAxis tickLine={false} axisLine={false} unit="°" tick={{ fontSize: 9 }} />
                        <Tooltip formatter={value => [`${Number(value).toFixed(1)} °C`, 'Air temperature']} />
                        <Bar dataKey="temperature_c" name="Air temperature" radius={[4, 4, 0, 0]}>
                          {comparison.result.locations.map(location => (
                            <Cell key={`${location.latitude}-${location.longitude}`} fill={RISK_COLORS[location.risk_level] || '#8795a5'} />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                  <div className="comparison-chart-legend">
                    {Object.entries(RISK_COLORS).map(([level, color]) => <span key={level}><i style={{ background: color }} />{level}</span>)}
                  </div>
                </article>

                <article className="comparison-panel comparison-table-panel">
                  <div className="comparison-panel-heading">
                    <div><h2>City readings</h2><p>Provider weather data and backend risk classifications</p></div>
                    <span>{comparison.updatedAt ? formatLocalTime(comparison.updatedAt) : 'Updated'}</span>
                  </div>
                  <div className="comparison-table-wrap">
                    <table>
                      <thead><tr><th>Location</th><th>Temperature</th><th>Humidity</th><th>Risk</th></tr></thead>
                      <tbody>
                        {comparison.result.locations.map(location => {
                          const reading = comparison.readings.find(item => item.latitude === location.latitude && item.longitude === location.longitude)
                          return (
                            <tr key={`${location.latitude}-${location.longitude}`}>
                              <td><strong>{location.name}</strong><small>{location.latitude.toFixed(2)}°, {location.longitude.toFixed(2)}°</small></td>
                              <td><strong>{displayValue(location.temperature_c, ' °C')}</strong>{validNumber(reading?.apparent_temperature_c) && <small>Feels {displayValue(reading.apparent_temperature_c, ' °C')}</small>}</td>
                              <td>{displayValue(location.humidity_percent, '%', 0)}</td>
                              <td><RiskBadge level={location.risk_level} /></td>
                            </tr>
                          )
                        })}
                      </tbody>
                    </table>
                  </div>
                </article>
              </section>

              <footer className="comparison-status">
                <span><CheckCircle2 size={13} /> {comparison.readings.length}/{comparisonLocations.length} live readings compared</span>
                <span><Activity size={13} /> Backend rule-based heat-risk · no ML prediction</span>
                <span><CloudSun size={13} /> Source {[...new Set(comparison.readings.map(reading => reading.data_source))].map(formatProviderName).join(', ')}</span>
                <span><Clock3 size={13} /> Updated {formatLocalTime(comparison.updatedAt)}</span>
              </footer>
            </>
          ) : (
            <section className="comparison-partial">
              <div className="comparison-panel-heading"><div><h2>Live readings returned</h2><p>At least two locations are needed for comparison statistics.</p></div></div>
              {comparison.readings.map(reading => (
                <div className="comparison-partial-row" key={`${reading.latitude}-${reading.longitude}`}>
                  <strong>{reading.name}</strong><span>{displayValue(reading.temperature_c, ' °C')}</span><span>{displayValue(reading.humidity_percent, '%', 0)}</span>
                </div>
              ))}
            </section>
          )}
          {comparison.failedCount > 0 && (
            <div className="comparison-partial-notice" role="status">
              <AlertTriangle size={14} />
              <span>{comparison.readings.length} of {comparisonLocations.length} locations returned data. Unavailable: {comparison.failures.map(item => item.city).join(', ')}.</span>
            </div>
          )}
          {comparison.result?.locations.some(location => location.risk_level === 'UNAVAILABLE') && (
            <div className="comparison-partial-notice" role="status">
              <AlertTriangle size={14} />
              <span>Weather readings are included, but heat risk is unavailable where the provider did not return apparent temperature.</span>
            </div>
          )}
        </>
      )}
    </div>
  )
}

function ComparisonMetric({ icon: Icon, label, value, detail, color }) {
  return (
    <article className={`comparison-metric metric-${color}`}>
      <span><Icon size={17} /></span>
      <div><small>{label}</small><strong>{value}</strong><p>{detail}</p></div>
    </article>
  )
}

function ComparisonExtreme({ label, location, type }) {
  return (
    <article className={`comparison-extreme extreme-${type}`}>
      <span>{label}</span>
      <strong>{location?.name || '—'}</strong>
      <small>{displayValue(location?.temperature_c, ' °C')} {location?.risk_level ? `· ${location.risk_level}` : ''}</small>
    </article>
  )
}

// ═══════════════════════════════════════════════════════════════════════════════
// HISTORICAL TRENDS
// ═══════════════════════════════════════════════════════════════════════════════
function HistoryView({ location, weather }) {
  const storageKey = `urbanheat-history-${location.latitude}-${location.longitude}`
  const [records, setRecords] = useState(() => {
    try { return localStorage.getItem(storageKey) || '[]' } catch { return '[]' }
  })
  const [analysis, setAnalysis] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [saveMsg, setSaveMsg] = useState('')

  function saveProviderEstimate() {
    if (!validNumber(weather?.temperature) || !validNumber(weather?.humidity)) {
      setError('Current provider temperature and humidity estimates are required. Load weather first.'); return
    }
    try {
      const parsed = JSON.parse(records)
      if (!Array.isArray(parsed)) throw new Error('History must be a JSON array.')
      const updated = [...parsed, {
        timestamp: new Date().toISOString(),
        temperature_c: Number(weather.temperature),
        humidity_percent: Number(weather.humidity),
        source: weather.provider || 'Weather provider',
        data_type: 'provider_estimate',
      }]
      const serialized = JSON.stringify(updated, null, 2)
      localStorage.setItem(storageKey, serialized)
      setRecords(serialized)
      setError('')
      setSaveMsg(`Provider estimate saved (${updated.length} total)`)
      setTimeout(() => setSaveMsg(''), 3000)
    } catch (e) { setError(e.message) }
  }

  function loadSampleBaseline() {
    const now = Date.now()
    const sample = [
      { timestamp: new Date(now - 4 * 86400000).toISOString(), temperature_c: 33.2, humidity_percent: 55, note: 'Sample Baseline' },
      { timestamp: new Date(now - 3 * 86400000).toISOString(), temperature_c: 34.8, humidity_percent: 51, note: 'Sample Baseline' },
      { timestamp: new Date(now - 2 * 86400000).toISOString(), temperature_c: 36.5, humidity_percent: 47, note: 'Sample Baseline' },
      { timestamp: new Date(now - 1 * 86400000).toISOString(), temperature_c: 37.1, humidity_percent: 44, note: 'Sample Baseline' },
      { timestamp: new Date(now).toISOString(), temperature_c: 38.0, humidity_percent: 42, note: 'Sample Baseline' },
    ]
    const serialized = JSON.stringify(sample, null, 2)
    localStorage.setItem(storageKey, serialized)
    setRecords(serialized)
    setError('')
    setSaveMsg('Sample baseline loaded (5 records, clearly labeled as Demo)')
    setTimeout(() => setSaveMsg(''), 3000)
  }

  async function analyzeHistory() {
    setLoading(true); setError('')
    try {
      const parsed = JSON.parse(records)
      if (!Array.isArray(parsed) || parsed.length < 2) throw new Error('At least 2 records are required.')
      setAnalysis(await apiRequest('/api/v1/history/analyze', { method: 'POST', body: JSON.stringify(parsed) }))
    } catch (e) { setError(e.message) }
    finally { setLoading(false) }
  }

  function clearHistory() {
    if (!confirm('Clear all saved weather data for this location?')) return
    try {
      localStorage.setItem(storageKey, '[]')
      setRecords('[]')
      setAnalysis(null)
      setError('')
    } catch (e) { setError(e.message) }
  }

  function exportRecords() {
    const blob = new Blob([records], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `urbanheat-history-${location.name}-${new Date().toISOString().slice(0, 10)}.json`
    a.click()
    URL.revokeObjectURL(url)
  }

  let parsedRecords = []
  try { parsedRecords = JSON.parse(records); if (!Array.isArray(parsedRecords)) parsedRecords = [] } catch { }

  const isSampleBaseline = parsedRecords.some(r => r.note === 'Sample Baseline')

  const chartData = parsedRecords.map((r, i) => ({
    label: r.timestamp ? new Intl.DateTimeFormat('en-IN', { month: 'short', day: 'numeric', hour: 'numeric' }).format(new Date(r.timestamp)) : `#${i + 1}`,
    temperature: validNumber(r.temperature_c) ? Number(Number(r.temperature_c).toFixed(1)) : null,
    humidity: validNumber(r.humidity_percent) ? Number(Number(r.humidity_percent).toFixed(0)) : null,
  })).filter(d => d.temperature !== null)

  return (
    <div className="analysis-page">
      <PageHeading eyebrow="WEATHER DATA HISTORY" title="Historical Trends" description="Save current provider estimates on this device and analyze them via the backend. Stored locally in the browser." location={location} />
      <section className="analysis-card">
        <div className="analysis-card-heading">
          <div>
            <h2>Saved weather data (JSON)</h2>
            <p>At least 2 records required for analysis. Data source: {parsedRecords.length === 0 ? 'Empty' : isSampleBaseline ? 'Demo / Sample Baseline' : 'User-saved estimates or supplied measurements'}</p>
          </div>
          {parsedRecords.length > 0 && (
            <span className={`risk-badge ${isSampleBaseline ? 'risk-badge-moderate' : 'risk-badge-low'}`}>
              {isSampleBaseline ? 'DEMO BASELINE' : 'USER-SAVED DATA'}
            </span>
          )}
        </div>
        <textarea className="history-editor" value={records} onChange={e => setRecords(e.target.value)} aria-label="Historical weather data as JSON" spellCheck="false" />
        <div className="analysis-toolbar history-actions">
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <button className="analysis-secondary" type="button" onClick={saveProviderEstimate}>
              <Save size={15} /> Save current provider estimate
            </button>
            <button className="analysis-secondary" type="button" onClick={loadSampleBaseline}>
              <History size={15} /> Load demo baseline
            </button>
            <button className="analysis-secondary" type="button" onClick={exportRecords} disabled={parsedRecords.length === 0}>
              <Download size={15} /> Export JSON
            </button>
            <button className="analysis-secondary danger" type="button" onClick={clearHistory} disabled={parsedRecords.length === 0}>
              <Trash2 size={15} /> Clear
            </button>
          </div>
          <ActionButton loading={loading} onClick={analyzeHistory} disabled={parsedRecords.length < 2}>Analyze history</ActionButton>
        </div>
        {saveMsg && <p className="analysis-success"><CheckCircle2 size={14} />{saveMsg}</p>}
      </section>
      {error && <div className="analysis-error" role="alert"><AlertCircle size={18} /><span>{error}</span></div>}

      {parsedRecords.length > 1 && chartData.length > 1 && (
        <section className="analysis-card">
          <div className="analysis-card-heading"><div><h2>Temperature over time</h2><p>Saved weather values for {location.name}</p></div></div>
          <div className="forecast-chart">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData} margin={{ top: 8, right: 12, left: -18, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e8eff0" />
                <XAxis dataKey="label" tickLine={false} axisLine={false} tick={{ fontSize: 9 }} minTickGap={30} />
                <YAxis tickLine={false} axisLine={false} unit="°" tick={{ fontSize: 10 }} />
                <Tooltip />
                <Line type="monotone" dataKey="temperature" name="Temperature °C" stroke="#168d83" strokeWidth={2.5} dot={true} connectNulls />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </section>
      )}

      {analysis && (
        <>
          <div className="analysis-metrics">
            <Metric icon={Thermometer} label="Temperature trend" value={analysis.temperature_trend} description={`${displayValue(analysis.temperature_change_c, ' °C')} change`} />
            <Metric icon={Activity} label="Average temperature" value={displayValue(analysis.average_temperature_c, ' °C')} />
            <Metric icon={Droplets} label="Average humidity" value={displayValue(analysis.average_humidity_percent, '%', 0)} />
            <Metric icon={Gauge} label="Records analyzed" value={analysis.total_records} />
          </div>
          <section className="analysis-card analysis-note">
            Lowest: {displayValue(analysis.minimum_temperature_c, ' °C')} · Highest: {displayValue(analysis.maximum_temperature_c, ' °C')} · This analysis summarizes supplied observations; it does not predict future weather.
          </section>
        </>
      )}
    </div>
  )
}

// ═══════════════════════════════════════════════════════════════════════════════
// HEAT CAUSE ANALYSIS (Delegated to ./HeatCauseView.jsx)
// ═══════════════════════════════════════════════════════════════════════════════

// ═══════════════════════════════════════════════════════════════════════════════
// HEAT ALERTS
// ═══════════════════════════════════════════════════════════════════════════════
const ALERT_STORAGE_KEY = 'urbanheat-alerts'

function loadAlerts() {
  try { return JSON.parse(localStorage.getItem(ALERT_STORAGE_KEY) || '[]') } catch { return [] }
}

function saveAlerts(alerts) {
  try { localStorage.setItem(ALERT_STORAGE_KEY, JSON.stringify(alerts)) } catch { }
}

function HeatAlertsView({ location, weather }) {
  const [alerts, setAlerts] = useState(loadAlerts)
  const [severityFilter, setSeverityFilter] = useState('ALL')
  const [generating, setGenerating] = useState(false)
  const [genError, setGenError] = useState('')

  function updateAlerts(updated) {
    setAlerts(updated)
    saveAlerts(updated)
  }

  async function generateAlert() {
    if (!weather) { setGenError('Load live weather first to generate an alert.'); return }
    setGenerating(true); setGenError('')
    try {
      const risk = riskLevel(weather.feelsLike ?? weather.temperature)
      const result = await apiRequest('/api/v1/alerts/generate', {
        method: 'POST',
        body: JSON.stringify({
          location_name: location.name,
          temperature_c: weather.temperature,
          risk_level: risk,
        }),
      })
      const newAlert = {
        id: Date.now(),
        location_name: location.name,
        severity: risk,
        message: result.message || result.alert_message || `${risk} heat risk at ${location.name}`,
        temperature_c: weather.temperature,
        timestamp: result.timestamp || new Date().toISOString(),
        read: false,
        source: 'backend',
      }
      const updated = [newAlert, ...alerts]
      updateAlerts(updated)
    } catch (e) { setGenError(e.message) }
    finally { setGenerating(false) }
  }

  function markRead(id) {
    updateAlerts(alerts.map(a => a.id === id ? { ...a, read: true } : a))
  }

  function markAllRead() {
    updateAlerts(alerts.map(a => ({ ...a, read: true })))
  }

  function dismissAlert(id) {
    if (!confirm('Dismiss this alert?')) return
    updateAlerts(alerts.filter(a => a.id !== id))
  }

  function clearAll() {
    if (!confirm('Clear all alerts? This cannot be undone.')) return
    updateAlerts([])
  }

  const filtered = alerts.filter(a => severityFilter === 'ALL' || a.severity?.toUpperCase() === severityFilter)
  const unreadCount = alerts.filter(a => !a.read).length

  const severityIcon = { EXTREME: <AlertTriangle size={14} />, HIGH: <AlertCircle size={14} />, MODERATE: <Info size={14} />, LOW: <Bell size={14} /> }

  return (
    <div className="analysis-page">
      <PageHeading
        eyebrow="NOTIFICATION CENTRE"
        title="Heat Alerts"
        description="Local-session heat alerts generated from current provider weather estimates. These are project-level notices, not official emergency warnings."
        location={location}
      />
      <div className="analysis-toolbar">
        <div className="analysis-select-group">
          <Filter size={14} />
          <select className="analysis-select" value={severityFilter} onChange={e => setSeverityFilter(e.target.value)}>
            <option value="ALL">All severities ({alerts.length})</option>
            <option value="EXTREME">Extreme</option>
            <option value="HIGH">High</option>
            <option value="MODERATE">Moderate</option>
            <option value="LOW">Low</option>
          </select>
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {unreadCount > 0 && (
            <button className="analysis-secondary" type="button" onClick={markAllRead}>Mark all read</button>
          )}
          {alerts.length > 0 && (
            <button className="analysis-secondary danger" type="button" onClick={clearAll}>Clear all</button>
          )}
          <button className="analysis-action" type="button" onClick={generateAlert} disabled={generating}>
            {generating ? <LoaderCircle size={15} className="refresh-spinning" /> : <Bell size={15} />}
            {generating ? 'Generating…' : 'Generate alert'}
          </button>
        </div>
      </div>

      {genError && <div className="analysis-error" role="alert"><AlertCircle size={18} /><span>{genError}</span></div>}

      {filtered.length === 0 ? (
        <EmptyState
          icon={Bell}
          title={alerts.length === 0 ? 'No alerts' : 'No alerts match filter'}
          description={alerts.length === 0
            ? "Click 'Generate alert' to create an alert from the current weather and location."
            : 'Change the severity filter to see alerts.'}
        />
      ) : (
        <div className="alerts-list">
          {filtered.map(alert => {
            const sev = alert.severity?.toUpperCase() || 'LOW'
            return (
              <article key={alert.id} className={`alert-card ${!alert.read ? 'alert-unread' : ''} alert-sev-${sev.toLowerCase()}`}>
                <div className="alert-header">
                  <div className="alert-severity">
                    {severityIcon[sev] || <Bell size={14} />}
                    <RiskBadge level={sev} />
                  </div>
                  <div className="alert-meta">
                    <MapPin size={12} /><span>{alert.location_name}</span>
                    <span className="alert-time">{new Intl.DateTimeFormat('en-IN', { dateStyle: 'short', timeStyle: 'short' }).format(new Date(alert.timestamp))}</span>
                    <span className="alert-source">{alert.source === 'backend' ? 'Backend' : 'Local'}</span>
                  </div>
                  <div className="alert-actions">
                    {!alert.read && <button className="alert-action-btn" onClick={() => markRead(alert.id)} title="Mark read"><CheckCircle2 size={14} /></button>}
                    <button className="alert-action-btn danger" onClick={() => dismissAlert(alert.id)} title="Dismiss"><X size={14} /></button>
                  </div>
                </div>
                <p className="alert-message">{alert.message}</p>
                {validNumber(alert.temperature_c) && (
                  <span className="alert-temp">{Number(alert.temperature_c).toFixed(1)} °C</span>
                )}
              </article>
            )
          })}
        </div>
      )}
      <div className="analysis-card analysis-note">
        ⚠ Alerts are stored in this browser session only. They are not official government or meteorological emergency warnings.
      </div>
    </div>
  )
}

// ═══════════════════════════════════════════════════════════════════════════════
// RECOMMENDATIONS
// ═══════════════════════════════════════════════════════════════════════════════
function RecommendationsView({ location, weather }) {
  const [recommendations, setRecommendations] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [filter, setFilter] = useState('ALL')

  const fetchRecs = useCallback(async () => {
    if (!weather) { setError('Live weather is required. Return to the Dashboard to load weather data.'); return }
    setLoading(true); setError('')
    try {
      const risk = riskLevel(Number.isFinite(weather.feelsLike) ? weather.feelsLike : weather.temperature)
      const result = await apiRequest('/api/v1/recommendations', {
        method: 'POST',
        body: JSON.stringify({
          risk_level: risk,
          temperature_c: weather.temperature,
          humidity_percent: weather.humidity ?? 50,
        }),
      })
      setRecommendations({ ...result, risk_level: risk })
    } catch (e) { setError(e.message) }
    finally { setLoading(false) }
  }, [weather])

  useEffect(() => {
    if (weather && !recommendations && !loading) {
      fetchRecs()
    }
  }, [weather, fetchRecs, recommendations, loading])

  const allItems = recommendations ? [
    ...(recommendations.recommendations || []).map((r, i) => ({ id: i, text: r, priority: 'HIGH' })),
    ...(recommendations.additional_notes || []).map((n, i) => ({ id: 1000 + i, text: n, priority: 'MEDIUM' })),
  ] : []
  const filtered = filter === 'ALL' ? allItems : allItems.filter(i => i.priority === filter)

  return (
    <div className="analysis-page">
      <PageHeading eyebrow="SAFETY GUIDANCE" title="Recommendations" description="Rule-based safety recommendations derived from the current heat-risk level. General guidance only — not personalized medical advice." location={location} />
      <div className="analysis-toolbar">
        <div className="analysis-select-group">
          <Filter size={14} />
          <select className="analysis-select" value={filter} onChange={e => setFilter(e.target.value)}>
            <option value="ALL">All ({allItems.length})</option>
            <option value="HIGH">Primary recommendations</option>
            <option value="MEDIUM">Additional notes</option>
          </select>
        </div>
        <ActionButton loading={loading} onClick={fetchRecs}>
          {recommendations ? 'Refresh' : 'Get recommendations'}
        </ActionButton>
      </div>
      {!weather && (
        <div className="analysis-error" role="alert">
          <AlertCircle size={18} />
          <span>Live weather data is not loaded. Open the Dashboard or Live Weather page first, then return here.</span>
        </div>
      )}
      <RequestState loading={loading} error={error} onRetry={fetchRecs}>
        {!recommendations && !loading && !error && weather && (
          <EmptyState icon={Lightbulb} title="No recommendations yet" description="Click 'Get recommendations' to fetch safety guidance based on the current weather." />
        )}
        {recommendations && (
          <>
            <div className="analysis-metrics">
              <Metric icon={ShieldAlert} label="Current risk level" value={recommendations.risk_level} accent={RISK_COLORS[recommendations.risk_level?.toUpperCase()]} />
              <Metric icon={Thermometer} label="Temperature" value={displayValue(weather?.temperature, ' °C')} />
              <Metric icon={Droplets} label="Humidity" value={displayValue(weather?.humidity, '%', 0)} />
              <Metric icon={Lightbulb} label="Recommendations" value={allItems.length} />
            </div>
            {filtered.length > 0 ? (
              <section className="analysis-card">
                <div className="analysis-card-heading">
                  <div><h2>Safety guidance</h2><p>Based on {recommendations.risk_level} heat-risk level for {location.name}</p></div>
                </div>
                <ul className="recommendations-list">
                  {filtered.map(item => (
                    <li key={item.id} className={`rec-item rec-${item.priority.toLowerCase()}`}>
                      <div className="rec-icon">
                        {item.priority === 'HIGH' ? <ShieldAlert size={15} /> : <Lightbulb size={15} />}
                      </div>
                      <p>{item.text}</p>
                    </li>
                  ))}
                </ul>
              </section>
            ) : (
              <EmptyState icon={CheckCircle2} title="No items match filter" description="Change the filter to see all recommendations." />
            )}
            <div className="analysis-card analysis-note">
              General guidance only. These are rule-based project recommendations — not official public-health advice. Consult local health authorities during heat emergencies.
            </div>
          </>
        )}
      </RequestState>
    </div>
  )
}

// ═══════════════════════════════════════════════════════════════════════════════
// REPORTS & EXPORT
// ═══════════════════════════════════════════════════════════════════════════════
function ReportsView({ location, weather }) {
  const [reportType, setReportType] = useState('weather')
  const [report, setReport] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [exportMsg, setExportMsg] = useState('')

  async function generateReport() {
    if (!weather) { setError('Live weather is required. Load weather from the Dashboard first.'); return }
    setLoading(true); setError(''); setReport(null)
    try {
      const risk = riskLevel(Number.isFinite(weather.feelsLike) ? weather.feelsLike : weather.temperature)
      const payload = {
        location_name: location.name,
        temperature_c: weather.temperature,
        humidity_percent: weather.humidity ?? 50,
        risk_level: risk,
        analysis: {
          type: reportType,
          latitude: location.latitude,
          longitude: location.longitude,
          provider: weather.provider,
          observation_time: weather.observationTime,
        },
      }
      setReport(await apiRequest('/api/v1/reports/generate', { method: 'POST', body: JSON.stringify(payload) }))
    } catch (e) { setError(e.message) }
    finally { setLoading(false) }
  }

  useEffect(() => {
    if (weather) {
      generateReport()
    }
  }, [weather, reportType])

  function exportCSV() {
    if (!report && !weather) { setExportMsg('No data to export.'); return }
    const data = report || {
      location: location.name,
      temperature_c: weather?.temperature,
      humidity_percent: weather?.humidity,
      wind_speed_kmh: weather?.windSpeed,
      uv_index: weather?.uvIndex,
      precipitation_mm: weather?.precipitation,
    }
    const rows = Object.entries(data).filter(([, v]) => v !== null && v !== undefined)
    const csvValue = value => `"${String(value).replace(/"/g, '""')}"`
    const csv = [
      ['Field', 'Value'],
      ...rows.map(([field, value]) => [
        field,
        typeof value === 'object' ? JSON.stringify(value) : value,
      ]),
    ].map(row => row.map(csvValue).join(',')).join('\r\n')
    downloadText(csv, `urbanheat-report-${location.name}-${new Date().toISOString().slice(0, 10)}.csv`, 'text/csv')
    setExportMsg('CSV downloaded.')
    setTimeout(() => setExportMsg(''), 3000)
  }

  function exportJSON() {
    const data = report || {
      location: location.name,
      latitude: location.latitude,
      longitude: location.longitude,
      weather,
      generated_at: new Date().toISOString(),
    }
    downloadText(JSON.stringify(data, null, 2), `urbanheat-report-${location.name}-${new Date().toISOString().slice(0, 10)}.json`, 'application/json')
    setExportMsg('JSON downloaded.')
    setTimeout(() => setExportMsg(''), 3000)
  }

  function printReport() {
    window.print()
  }

  return (
    <div className="analysis-page">
      <PageHeading eyebrow="DATA & REPORTS" title="Reports & Export" description="Generate a structured heat report and export available data. PDF export uses the browser's print-to-PDF workflow." location={location} />
      <section className="analysis-card analysis-form">
        <label>
          Report type
          <select className="analysis-select" value={reportType} onChange={e => setReportType(e.target.value)}>
            <option value="weather">Current weather summary</option>
            <option value="heat_risk">Heat risk assessment</option>
            <option value="combined">Combined report</option>
          </select>
        </label>
        {!weather && (
          <div className="analysis-error" style={{ margin: 0 }}>
            <AlertCircle size={16} /><span>Live weather is required for report generation. Load weather first.</span>
          </div>
        )}
        <div className="analysis-form-footer" style={{ gridColumn: '1/-1' }}>
          <button className="analysis-action" type="button" onClick={generateReport} disabled={loading || !weather}>
            {loading ? <LoaderCircle size={15} className="refresh-spinning" /> : <FileText size={15} />}
            {loading ? 'Generating…' : 'Generate report'}
          </button>
        </div>
      </section>
      {error && <div className="analysis-error" role="alert"><AlertCircle size={18} /><span>{error}</span></div>}

      {(report || weather) && (
        <section className="analysis-card">
          <div className="analysis-card-heading">
            <div>
              <h2>Report preview</h2>
              <p>{report ? 'Backend-generated report' : 'Current weather snapshot (backend report not yet generated)'}</p>
            </div>
            <div className="report-export-actions">
              <button className="analysis-secondary" type="button" onClick={exportCSV} title="Export CSV"><Download size={14} /> CSV</button>
              <button className="analysis-secondary" type="button" onClick={exportJSON} title="Export JSON"><Download size={14} /> JSON</button>
              <button className="analysis-secondary" type="button" onClick={printReport} title="Print / Save as PDF"><Printer size={14} /> Print</button>
            </div>
          </div>
          {exportMsg && <p className="analysis-success"><CheckCircle2 size={14} />{exportMsg}</p>}
          <div className="report-preview">
            <div className="report-header">
              <h3>{report?.report_title || 'UrbanHeatAI Urban Climate Report'}</h3>
              <p>
                {location.name}{location.admin1 ? `, ${location.admin1}` : ''}
                {' · '}
                {report?.generated_at_utc && Number.isFinite(Date.parse(report.generated_at_utc))
                  ? new Date(report.generated_at_utc).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })
                  : new Date().toLocaleDateString('en-IN', { dateStyle: 'full' })}
              </p>
            </div>
            <div className="report-grid">
              {weather && <>
                <div className="report-field"><label>Temperature</label><strong>{displayValue(weather.temperature, ' °C')}</strong></div>
                <div className="report-field"><label>Feels like</label><strong>{displayValue(weather.feelsLike, ' °C')}</strong></div>
                <div className="report-field"><label>Humidity</label><strong>{displayValue(weather.humidity, '%', 0)}</strong></div>
                <div className="report-field"><label>Wind speed</label><strong>{displayValue(weather.windSpeed, ' km/h')}</strong></div>
                <div className="report-field"><label>UV index</label><strong>{displayValue(weather.uvIndex, '')}</strong></div>
                <div className="report-field"><label>Precipitation</label><strong>{displayValue(weather.precipitation, ' mm')}</strong></div>
                <div className="report-field"><label>Heat risk</label><strong><RiskBadge level={report?.heat_assessment?.risk_level || riskLevel(Number.isFinite(weather.feelsLike) ? weather.feelsLike : weather.temperature)} /></strong></div>
                <div className="report-field"><label>Coordinates</label><strong>{location.latitude.toFixed(4)}, {location.longitude.toFixed(4)}</strong></div>
              </>}
              {report?.analysis?.provider && (
                <div className="report-field">
                  <label>Data source</label>
                  <strong>{formatProviderName(report.analysis.provider)}</strong>
                </div>
              )}
              {report?.analysis?.observation_time && (
                <div className="report-field">
                  <label>Observation time</label>
                  <strong>
                    {Number.isFinite(Date.parse(report.analysis.observation_time))
                      ? new Date(report.analysis.observation_time).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })
                      : 'Unavailable'}
                  </strong>
                </div>
              )}
            </div>
            {report?.heat_assessment?.description && <p className="report-summary">{report.heat_assessment.description}</p>}
            <p className="report-disclaimer">{report?.disclaimer || 'UrbanHeatAI assessments are informational and are not official weather warnings or medical advice.'}</p>
          </div>
        </section>
      )}
    </div>
  )
}

// ═══════════════════════════════════════════════════════════════════════════════
// PREFERENCES
// ═══════════════════════════════════════════════════════════════════════════════
const DEFAULT_PREFS = {
  displayName: 'UrbanHeatAI User',
  role: 'Climate Analyst',
  temperatureUnit: 'celsius',
  defaultCity: 'Gwalior',
  forecastHours: '24',
  autoRefreshMinutes: '5',
  mapStyle: 'standard',
  compactCards: false,
}

function PreferencesView({ darkMode, toggleDarkMode }) {
  const [prefs, setPrefs] = useState(() => ({ ...DEFAULT_PREFS, ...(prefsService.load() || {}) }))
  const [saved, setSaved] = useState(false)
  const [error, setError] = useState('')

  function set(key, val) { setPrefs(p => ({ ...p, [key]: val })) }

  function savePrefs() {
    const ok = prefsService.save(prefs)
    if (ok) { setSaved(true); setError(''); setTimeout(() => setSaved(false), 3000) }
    else { setError('Could not save: browser storage is unavailable.') }
  }

  function resetPrefs() {
    if (!confirm('Reset all preferences to defaults?')) return
    setPrefs({ ...DEFAULT_PREFS })
    prefsService.clear()
    setSaved(false)
  }

  return (
    <div className="analysis-page">
      <PageHeading eyebrow="USER PREFERENCES" title="Preferences" description="UI preferences stored locally in this browser. Not synchronized across devices or accounts." />
      <section className="analysis-card settings-card">
        <div className="analysis-card-heading"><div><h2>Display preferences</h2><p>Controls appearance and default values</p></div></div>
        <div className="prefs-grid">
          <label className="prefs-label">
            Theme
            <button className="analysis-secondary prefs-theme-btn" type="button" onClick={toggleDarkMode}>
              {darkMode ? '☀ Switch to light mode' : '🌙 Switch to dark mode'}
            </button>
          </label>
          <label className="prefs-label">
            Temperature unit
            <select className="analysis-select" value={prefs.temperatureUnit} onChange={e => set('temperatureUnit', e.target.value)}>
              <option value="celsius">Celsius (°C)</option>
              <option value="fahrenheit">Fahrenheit (°F)</option>
            </select>
          </label>
          <label className="prefs-label">
            Default city
            <input className="prefs-input" type="text" value={prefs.defaultCity} onChange={e => set('defaultCity', e.target.value)} placeholder="e.g. Gwalior" maxLength={80} />
          </label>
          <label className="prefs-label">
            Default forecast horizon
            <select className="analysis-select" value={prefs.forecastHours} onChange={e => set('forecastHours', e.target.value)}>
              <option value="6">6 hours</option>
              <option value="12">12 hours</option>
              <option value="24">24 hours</option>
              <option value="48">48 hours</option>
            </select>
          </label>
          <label className="prefs-label">
            Auto-refresh interval
            <select className="analysis-select" value={prefs.autoRefreshMinutes} onChange={e => set('autoRefreshMinutes', e.target.value)}>
              <option value="1">Every 1 minute</option>
              <option value="5">Every 5 minutes</option>
              <option value="10">Every 10 minutes</option>
              <option value="30">Every 30 minutes</option>
            </select>
          </label>
          <label className="prefs-label prefs-checkbox">
            Compact cards
            <input type="checkbox" checked={prefs.compactCards} onChange={e => set('compactCards', e.target.checked)} />
          </label>
        </div>
      </section>
      {error && <div className="analysis-error" role="alert"><AlertCircle size={18} /><span>{error}</span></div>}
      {saved && <p className="analysis-success"><CheckCircle2 size={14} /> Preferences saved (stored in this browser only).</p>}
      <div className="analysis-toolbar">
        <button className="analysis-secondary" type="button" onClick={resetPrefs}><RotateCcw size={14} /> Reset to defaults</button>
        <button className="analysis-action" type="button" onClick={savePrefs}><Save size={14} /> Save preferences</button>
      </div>
      <div className="analysis-card analysis-note">
        ⚠ Preferences are stored using browser localStorage. They apply only to this browser on this device.
      </div>
    </div>
  )
}

// ═══════════════════════════════════════════════════════════════════════════════
// SETTINGS
// ═══════════════════════════════════════════════════════════════════════════════
function SettingsView() {
  const [health, setHealth] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function checkConnection() {
    setLoading(true); setError('')
    try { setHealth(await apiRequest('/health')) }
    catch (e) { setHealth(null); setError(e.message) }
    finally { setLoading(false) }
  }

  useEffect(() => {
    checkConnection()
  }, [])

  return (
    <div className="analysis-page">
      <PageHeading eyebrow="PROJECT CONFIGURATION" title="Settings" description="Backend connectivity, API configuration, and application info." />
      <section className="analysis-card settings-card">
        <div className="analysis-card-heading"><div><h2>Backend connection</h2><p>Development uses the Vite proxy by default. Set VITE_API_BASE_URL for deployment.</p></div></div>
        <code className="settings-url">{apiUrl('/api/v1')}</code>
        <div className="analysis-toolbar">
          <span>Health check: {health ? `${health.service} · ${health.status}` : 'Not checked'}</span>
          <ActionButton loading={loading} onClick={checkConnection}>Test connection</ActionButton>
        </div>
        {health && <p className="analysis-success"><CheckCircle2 size={16} /> Connected · uptime {health.uptime_seconds}s · version {health.version || '—'}</p>}
        {error && <div className="analysis-error" role="alert"><AlertCircle size={18} /><span>{error}</span></div>}
      </section>
      <section className="analysis-card settings-card">
        <div className="analysis-card-heading"><div><h2>Available API endpoints</h2><p>Endpoints confirmed in the backend source</p></div></div>
        <ul className="settings-endpoint-list">
          {[
            ['GET', '/api/v1/weather/current', 'Current weather'],
            ['GET', '/api/v1/forecast', 'Hourly forecast'],
            ['GET', '/api/v1/air-quality', 'Air quality'],
            ['GET', '/api/v1/geocoding/search', 'City search'],
            ['GET', '/api/v1/heat-risk', 'Heat risk assessment'],
            ['POST', '/api/v1/heatmap', 'Heatmap generation'],
            ['POST', '/api/v1/cool-zones', 'Cool zone identification'],
            ['POST', '/api/v1/microclimate/analyze', 'Micro-climate analysis'],
            ['POST', '/api/v1/locations/compare', 'Location comparison'],
            ['POST', '/api/v1/history/analyze', 'Historical analysis'],
            ['POST', '/api/v1/alerts/generate', 'Alert generation'],
            ['POST', '/api/v1/recommendations', 'Recommendations'],
            ['POST', '/api/v1/reports/generate', 'Report generation'],
            ['POST', '/api/v1/heat-causes/analyze', 'Heat cause analysis'],
            ['GET', '/health', 'Health check'],
          ].map(([method, path, label]) => (
            <li key={path} className="settings-endpoint">
              <span className={`method-badge method-${method.toLowerCase()}`}>{method}</span>
              <code>{path}</code>
              <span>{label}</span>
            </li>
          ))}
        </ul>
      </section>
      <section className="analysis-card settings-card">
        <div className="analysis-card-heading"><div><h2>About</h2><p>UrbanHeatAI project information</p></div></div>
        <div className="about-grid">
          <div><label>Project</label><strong>UrbanHeatAI</strong></div>
          <div><label>Frontend</label><strong>React 19 + Vite 8</strong></div>
          <div><label>Backend</label><strong>FastAPI + Python</strong></div>
          <div><label>Maps</label><strong>React Leaflet 5</strong></div>
          <div><label>Charts</label><strong>Recharts 3</strong></div>
          <div><label>Version</label><strong>0.0.0</strong></div>
        </div>
        <p className="analysis-note" style={{ marginTop: 14 }}>
          Start API: <code>uvicorn backend.main:app --reload</code> · Start frontend: <code>npm run dev</code> (in the <code>frontend/</code> folder)
        </p>
      </section>
    </div>
  )
}

// ═══════════════════════════════════════════════════════════════════════════════
// PROFILE & SETTINGS
// ═══════════════════════════════════════════════════════════════════════════════
const PROFILE_KEY = 'urbanheat-profile'

function ProfileView() {
  const [profile, setProfile] = useState(() => {
    try { return JSON.parse(localStorage.getItem(PROFILE_KEY) || 'null') || { displayName: 'UrbanHeatAI User', role: 'Climate Analyst', bio: '' } }
    catch { return { displayName: 'UrbanHeatAI User', role: 'Climate Analyst', bio: '' } }
  })
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState(profile)
  const [saved, setSaved] = useState(false)
  const [error, setError] = useState('')

  function startEdit() { setDraft({ ...profile }); setEditing(true) }
  function cancel() { setEditing(false); setError('') }

  function save() {
    if (!draft.displayName.trim()) { setError('Display name is required.'); return }
    try {
      localStorage.setItem(PROFILE_KEY, JSON.stringify(draft))
      setProfile(draft)
      setEditing(false)
      setSaved(true)
      setError('')
      setTimeout(() => setSaved(false), 3000)
    } catch { setError('Could not save: browser storage is unavailable.') }
  }

  const initials = (profile.displayName || 'UH').split(' ').map(w => w[0]).slice(0, 2).join('').toUpperCase()

  return (
    <div className="analysis-page">
      <PageHeading eyebrow="LOCAL PROFILE" title="Profile & Settings" description="Local display profile stored in this browser. No account, authentication, or server synchronization." />
      <section className="analysis-card settings-card">
        <div className="profile-card">
          <div className="profile-big-avatar">{initials}</div>
          <div className="profile-card-info">
            {editing ? (
              <div className="prefs-grid">
                <label className="prefs-label">
                  Display name *
                  <input className="prefs-input" type="text" value={draft.displayName} onChange={e => setDraft(d => ({ ...d, displayName: e.target.value }))} maxLength={60} />
                </label>
                <label className="prefs-label">
                  Role / title
                  <input className="prefs-input" type="text" value={draft.role} onChange={e => setDraft(d => ({ ...d, role: e.target.value }))} maxLength={80} />
                </label>
                <label className="prefs-label" style={{ gridColumn: '1/-1' }}>
                  Bio (optional)
                  <textarea className="prefs-input" value={draft.bio} onChange={e => setDraft(d => ({ ...d, bio: e.target.value }))} maxLength={200} rows={3} style={{ resize: 'vertical' }} />
                </label>
                {error && <div className="analysis-error" style={{ margin: 0, gridColumn: '1/-1' }}><AlertCircle size={16} /><span>{error}</span></div>}
                <div style={{ display: 'flex', gap: 8, gridColumn: '1/-1' }}>
                  <button className="analysis-action" type="button" onClick={save}><Save size={14} /> Save</button>
                  <button className="analysis-secondary" type="button" onClick={cancel}>Cancel</button>
                </div>
              </div>
            ) : (
              <>
                <h2>{profile.displayName}</h2>
                <p>{profile.role}</p>
                {profile.bio && <p className="profile-bio">{profile.bio}</p>}
                <button className="analysis-secondary" type="button" onClick={startEdit}><User size={14} /> Edit profile</button>
              </>
            )}
          </div>
        </div>
        {saved && <p className="analysis-success" style={{ marginTop: 12 }}><CheckCircle2 size={14} /> Profile saved (stored in this browser only).</p>}
      </section>
      <section className="analysis-card settings-card">
        <div className="analysis-card-heading"><div><h2>Local data</h2><p>Data stored by UrbanHeatAI in this browser</p></div></div>
        <div className="about-grid">
          <div><label>Alert history</label><strong>Local session only</strong></div>
          <div><label>Observation history</label><strong>localStorage (per location)</strong></div>
          <div><label>Preferences</label><strong>localStorage</strong></div>
          <div><label>Authentication</label><strong>None (no account system)</strong></div>
        </div>
        <button className="analysis-secondary danger" style={{ marginTop: 14 }} type="button" onClick={() => {
          if (!confirm('Clear all locally stored UrbanHeatAI data? This includes preferences, observation history, and alerts.')) return
          Object.keys(localStorage).filter(k => k.startsWith('urbanheat')).forEach(k => localStorage.removeItem(k))
          alert('All local data cleared.')
        }}>
          <Trash2 size={14} /> Clear all local data
        </button>
      </section>
    </div>
  )
}

// ═══════════════════════════════════════════════════════════════════════════════
// ROOT ROUTER
// ═══════════════════════════════════════════════════════════════════════════════
export default function AnalysisWorkspace({ activePage, selectedLocation, weather, darkMode, toggleDarkMode, onSelectLocation, onRefreshWeather }) {
  if (activePage === 'Forecast') {
    return (
      <ForecastView
        location={selectedLocation}
        weather={weather}
        onRefreshWeather={onRefreshWeather}
      />
    )
  }
  if (activePage === 'Air Quality') {
    return (
      <AirQualityDashboard
        location={selectedLocation}
        onRefreshWeather={onRefreshWeather}
      />
    )
  }
  if (activePage === 'Heat Risk') {
    return (
      <HeatRiskDashboard
        location={selectedLocation}
        weather={weather}
        onRefreshWeather={onRefreshWeather}
      />
    )
  }
  if (activePage === 'Cool Zones') return <CoolZonesView selectedLocation={selectedLocation} onSelectLocation={onSelectLocation} />
  if (activePage === 'Micro-Climate') return <MicroClimateView selectedLocation={selectedLocation} onSelectLocation={onSelectLocation} />
  if (activePage === 'City Comparison') {
    return <LocationComparisonView selectedLocation={selectedLocation} />
  }
  if (activePage === 'Historical Trends') return <HistoryView location={selectedLocation} weather={weather} />
  if (activePage === 'Heat Cause Analysis') return <HeatCauseView selectedLocation={selectedLocation} onSelectLocation={onSelectLocation} weather={weather} />
  if (activePage === 'Heat Alerts') return <HeatAlertsView location={selectedLocation} weather={weather} />
  if (activePage === 'Recommendations') return <RecommendationsView location={selectedLocation} weather={weather} />
  if (activePage === 'Reports & Export') return <ReportsView location={selectedLocation} weather={weather} />
  if (activePage === 'Preferences') return <PreferencesView darkMode={darkMode} toggleDarkMode={toggleDarkMode} />
  if (activePage === 'Settings') return <SettingsView />
  if (activePage === 'Profile & Settings') return <ProfileView />
  return null
}
