import { useEffect, useMemo, useState } from 'react'
import {
  Activity,
  AlertCircle,
  ArrowDown,
  ArrowRight,
  ArrowUp,
  CheckCircle2,
  Clock3,
  CloudSun,
  Droplets,
  Gauge,
  Info,
  LoaderCircle,
  MapPin,
  RefreshCw,
  Sun,
  Thermometer,
  Wind,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { airQualityService, weatherService } from '../services'
import './LiveWeatherView.css'

function isNumber(value) {
  return typeof value === 'number' && Number.isFinite(value)
}

function displayNumber(value, digits = 1) {
  return isNumber(value) ? value.toFixed(digits) : 'Unavailable'
}

function formatTime(value, timezone) {
  if (!value) return 'Unavailable'
  const providerLocalTime = /^(\d{4}-\d{2}-\d{2})T(\d{2}):(\d{2})(?::\d{2})?$/.exec(value)
  if (providerLocalTime) {
    const hours = Number(providerLocalTime[2])
    return `${hours % 12 || 12}:${providerLocalTime[3]} ${hours < 12 ? 'AM' : 'PM'}`
  }
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value

  try {
    return new Intl.DateTimeFormat('en-IN', {
      hour: '2-digit',
      minute: '2-digit',
      hour12: true,
      ...(timezone ? { timeZone: timezone } : {}),
    }).format(date)
  } catch {
    return new Intl.DateTimeFormat('en-IN', {
      hour: '2-digit',
      minute: '2-digit',
      hour12: true,
    }).format(date)
  }
}

function formatForecastHour(value) {
  const match = /^T?(\d{2}):(\d{2})/.exec(value?.slice(10) || '')
  if (!match) return '—'
  const hours = Number(match[1])
  const minutes = Number(match[2])
  return `${hours % 12 || 12}${minutes ? `:${String(minutes).padStart(2, '0')}` : ''} ${hours < 12 ? 'AM' : 'PM'}`
}

function formatForecastDay(value) {
  const date = new Date(`${value}T00:00:00Z`)
  return Number.isNaN(date.getTime())
    ? value
    : new Intl.DateTimeFormat('en-IN', {
        weekday: 'short',
        month: 'short',
        day: 'numeric',
        timeZone: 'UTC',
      }).format(date)
}

function getAqiCategory(value) {
  if (value <= 50) return { label: 'Good', color: '#16a34a' }
  if (value <= 100) return { label: 'Moderate', color: '#d97706' }
  if (value <= 150) return { label: 'Unhealthy for sensitive groups', color: '#ea580c' }
  if (value <= 200) return { label: 'Unhealthy', color: '#dc2626' }
  if (value <= 300) return { label: 'Very unhealthy', color: '#7e22ce' }
  return { label: 'Hazardous', color: '#7f1d1d' }
}

function MetricTile({ icon: Icon, label, value, unit, note, tone }) {
  return (
    <article className={`live-metric-tile tone-${tone}`}>
      <span className="live-metric-icon"><Icon size={18} /></span>
      <span className="live-metric-copy">
        <span className="live-metric-label">{label}</span>
        <strong>{value}{unit && value !== 'Unavailable' ? <small>{unit}</small> : null}</strong>
        <span className="live-metric-note">{note}</span>
      </span>
    </article>
  )
}

function RequestMessage({ loading, error, empty, onRetry }) {
  if (loading) {
    return <div className="live-request-state"><LoaderCircle size={16} className="live-spin" /><span>{loading}</span></div>
  }
  if (error) {
    return (
      <div className="live-request-state is-error" role="alert">
        <AlertCircle size={16} /><span>{error}</span>
        {onRetry && <button type="button" onClick={onRetry}>Retry</button>}
      </div>
    )
  }
  return empty ? <div className="live-request-state"><Info size={16} /><span>{empty}</span></div> : null
}

export default function LiveWeatherView({
  location,
  weather,
  loading,
  refreshing,
  error,
  lastUpdated,
  onRefresh,
  onNavigate,
}) {
  const { latitude, longitude } = location
  const [forecastRetry, setForecastRetry] = useState(0)
  const [airQualityRetry, setAirQualityRetry] = useState(0)
  const [forecastState, setForecastState] = useState({ key: '', value: null, error: '' })
  const [airQualityState, setAirQualityState] = useState({ key: '', value: null, error: '' })
  const forecastKey = `${latitude}:${longitude}:${forecastRetry}`
  const airQualityKey = `${latitude}:${longitude}:${airQualityRetry}`
  const forecastLoading = forecastState.key !== forecastKey
  const forecast = forecastLoading ? null : forecastState.value
  const forecastError = forecastLoading ? '' : forecastState.error
  const airQualityLoading = airQualityState.key !== airQualityKey
  const airQuality = airQualityLoading ? null : airQualityState.value
  const airQualityError = airQualityLoading ? '' : airQualityState.error

  useEffect(() => {
    const controller = new AbortController()
    weatherService.getForecast({ latitude, longitude }, 168, controller.signal)
      .then((value) => {
        if (!controller.signal.aborted) {
          setForecastState({ key: forecastKey, value, error: '' })
        }
      })
      .catch((requestError) => {
        if (requestError.name !== 'AbortError' && !controller.signal.aborted) {
          setForecastState({
            key: forecastKey,
            value: null,
            error: requestError.message || 'Forecast service is unavailable.',
          })
        }
      })
    return () => controller.abort()
  }, [latitude, longitude, forecastRetry, forecastKey])

  useEffect(() => {
    const controller = new AbortController()
    airQualityService.getCurrent({ latitude, longitude }, controller.signal)
      .then((value) => {
        if (!controller.signal.aborted) {
          setAirQualityState({ key: airQualityKey, value, error: '' })
        }
      })
      .catch((requestError) => {
        if (requestError.name !== 'AbortError' && !controller.signal.aborted) {
          setAirQualityState({
            key: airQualityKey,
            value: null,
            error: requestError.message || 'Air-quality service is unavailable.',
          })
        }
      })
    return () => controller.abort()
  }, [latitude, longitude, airQualityRetry, airQualityKey])

  const forecastPoints = useMemo(
    () => (Array.isArray(forecast?.points) ? forecast.points : [])
      .filter((point) => point && typeof point.time === 'string'),
    [forecast],
  )
  const hourlyPoints = forecastPoints.slice(0, 24).filter((_, index) => index % 3 === 0)
  const dailyPoints = useMemo(() => {
    const byDate = new Map()
    forecastPoints.forEach((point) => {
      const date = point.time.slice(0, 10)
      if (!date) return
      if (!byDate.has(date)) byDate.set(date, [])
      byDate.get(date).push(point)
    })
    return [...byDate.entries()].map(([date, points]) => {
      const values = (field) => points.map((point) => point[field]).filter(isNumber)
      const temperatures = values('temperature_c')
      const apparentTemperatures = values('apparent_temperature_c')
      const humidity = values('relative_humidity_percent')
      const windSpeed = values('wind_speed_kmh')
      const precipitation = values('precipitation_mm')
      const precipitationProbability = values('precipitation_probability_percent')
      return {
        date,
        label: formatForecastDay(date),
        high: temperatures.length ? Math.max(...temperatures) : null,
        low: temperatures.length ? Math.min(...temperatures) : null,
        apparentHigh: apparentTemperatures.length ? Math.max(...apparentTemperatures) : null,
        apparentLow: apparentTemperatures.length ? Math.min(...apparentTemperatures) : null,
        humidity: humidity.length
          ? humidity.reduce((total, value) => total + value, 0) / humidity.length
          : null,
        windSpeed: windSpeed.length
          ? windSpeed.reduce((total, value) => total + value, 0) / windSpeed.length
          : null,
        precipitation: precipitation.length
          ? precipitation.reduce((total, amount) => total + amount, 0)
          : null,
        precipitationProbability: precipitationProbability.length
          ? Math.max(...precipitationProbability)
          : null,
      }
    })
  }, [forecastPoints])

  const forecastChartPoints = hourlyPoints.map((point) => ({
    label: formatForecastHour(point.time),
    temperature: isNumber(point.temperature_c) ? point.temperature_c : null,
    apparentTemperature: isNumber(point.apparent_temperature_c)
      ? point.apparent_temperature_c
      : null,
  }))
  const precipitationChartPoints = hourlyPoints.map((point) => ({
    label: formatForecastHour(point.time),
    probability: isNumber(point.precipitation_probability_percent)
      ? point.precipitation_probability_percent
      : null,
  }))
  const next24Hours = forecastPoints.slice(0, 24)
  const forecastTemperatures = next24Hours.map((point) => point.temperature_c).filter(isNumber)
  const highestForecast = forecastTemperatures.length ? Math.max(...forecastTemperatures) : null
  const lowestForecast = forecastTemperatures.length ? Math.min(...forecastTemperatures) : null
  const next24PrecipitationProbabilities = next24Hours
    .map((point) => point.precipitation_probability_percent)
    .filter(isNumber)
  const highestPrecipitationProbability = next24PrecipitationProbabilities.length
    ? Math.max(...next24PrecipitationProbabilities)
    : null
  const next24Precipitation = next24Hours
    .map((point) => point.precipitation_mm)
    .filter(isNumber)
  const totalNext24Precipitation = next24Precipitation.length
    ? next24Precipitation.reduce((total, amount) => total + amount, 0)
    : null

  const currentAirQuality = airQuality?.data?.current
  const aqi = isNumber(currentAirQuality?.us_aqi) ? currentAirQuality.us_aqi : null
  const aqiCategory = aqi === null ? null : getAqiCategory(aqi)
  const pollutants = currentAirQuality
    ? [
        ['PM2.5', currentAirQuality.pm2_5],
        ['PM10', currentAirQuality.pm10],
        ['O₃', currentAirQuality.ozone],
        ['NO₂', currentAirQuality.nitrogen_dioxide],
        ['CO', currentAirQuality.carbon_monoxide],
      ].filter(([, value]) => isNumber(value))
    : []

  const timezone = weather?.timezone && weather.timezone !== 'Local timezone'
    ? weather.timezone
    : forecast?.timezone || location.timezone
  const providerName = weather?.provider
    ? String(weather.provider).replace(/[_-]+/g, ' ').replace(/\b\w/g, (letter) => letter.toUpperCase())
    : forecast?.source
      ? String(forecast.source).replace(/[_-]+/g, ' ').replace(/\b\w/g, (letter) => letter.toUpperCase())
      : 'Unavailable'
  const hasPartialWeather = weather && [
    weather.feelsLike,
    weather.humidity,
    weather.windSpeed,
    weather.windDirection,
    weather.precipitation,
  ].some((value) => !isNumber(value))
  const weatherStatus = error
    ? weather ? 'Refresh failed · showing last reading' : 'Weather unavailable'
    : loading && !weather
      ? 'Connecting'
      : weather
        ? hasPartialWeather ? 'Partial provider data' : 'Live provider estimate'
        : 'Unavailable'
  const weatherLatitude = isNumber(weather?.latitude) ? weather.latitude : location.latitude
  const weatherLongitude = isNumber(weather?.longitude) ? weather.longitude : location.longitude
  const formattedLatitude = isNumber(weatherLatitude)
    ? `${Math.abs(weatherLatitude).toFixed(4)}°${weatherLatitude < 0 ? 'S' : 'N'}`
    : 'Unavailable'
  const formattedLongitude = isNumber(weatherLongitude)
    ? `${Math.abs(weatherLongitude).toFixed(4)}°${weatherLongitude < 0 ? 'W' : 'E'}`
    : 'Unavailable'
  const locationDescription = [location.admin2, location.admin1, location.country || 'India']
    .filter(Boolean)
    .join(', ')
  const refreshAllData = () => {
    setForecastRetry((value) => value + 1)
    setAirQualityRetry((value) => value + 1)
    onRefresh()
  }

  const metrics = [
    { icon: Wind, label: 'Wind speed', value: displayNumber(weather?.windSpeed), unit: 'km/h', note: isNumber(weather?.windGusts) ? `Provider gust estimate ${weather.windGusts.toFixed(1)} km/h` : 'Provider estimate', tone: 'green' },
    { icon: Droplets, label: 'Humidity', value: displayNumber(weather?.humidity, 0), unit: '%', note: 'Relative humidity', tone: 'blue' },
    { icon: Gauge, label: 'Dew point', value: displayNumber(weather?.dewPoint), unit: '°C', note: 'Provider estimate', tone: 'purple' },
    { icon: Sun, label: 'UV index', value: displayNumber(weather?.uvIndex, 1), unit: '', note: 'Provider estimate', tone: 'orange' },
    { icon: Activity, label: 'Wind direction', value: displayNumber(weather?.windDirection, 0), unit: '°', note: 'Provider estimate · degrees from north', tone: 'cyan' },
    { icon: CloudSun, label: 'Precipitation', value: displayNumber(weather?.precipitation, 1), unit: 'mm', note: 'Provider estimate', tone: 'pink' },
  ]

  return (
    <div className="live-weather-page">
      <header className="live-page-heading">
        <div>
          <h1><Activity size={20} /> Live Weather <span /></h1>
          <p>Current conditions and provider forecasts for your selected location.</p>
        </div>
        <button type="button" className="live-refresh-button" onClick={refreshAllData} disabled={loading || refreshing}>
          <RefreshCw size={14} className={refreshing ? 'live-spin' : ''} />
          {refreshing ? 'Refreshing…' : 'Refresh weather'}
        </button>
      </header>

      <section className="live-meta-strip" aria-label="Weather data status">
        <div><MapPin size={15} /><span><small>Location</small><strong>{location.name}, {locationDescription}</strong></span></div>
        <div><Gauge size={15} /><span><small>Coordinates</small><strong>{formattedLatitude}, {formattedLongitude}</strong></span></div>
        <div><Clock3 size={15} /><span><small>Timezone</small><strong>{timezone || 'Unavailable'}</strong></span></div>
        <div><CloudSun size={15} /><span><small>Data provider</small><strong>{providerName}</strong></span></div>
        <div><span className={`live-status-dot ${error ? 'is-error' : weather ? 'is-live' : loading ? 'is-loading' : ''}`} /><span><small>Data status</small><strong>{weatherStatus}</strong></span></div>
        <div><RefreshCw size={14} /><span><small>Last updated</small><strong>{lastUpdated ? lastUpdated.toLocaleString('en-IN', { hour: '2-digit', minute: '2-digit', month: 'short', day: 'numeric' }) : 'Unavailable'}</strong></span></div>
      </section>

      {error && (
        <div className="live-main-error" role="alert">
          <AlertCircle size={17} />
          <span>{weather ? `Refresh failed; showing the last successful reading. ${error}` : error}</span>
          <button type="button" onClick={refreshAllData}>Try again</button>
        </div>
      )}

      <section className="live-overview-grid">
        <article className="live-current-card">
          <span className="live-current-eyebrow">Today's overview</span>
          <div className="live-current-main">
            <div className="live-current-icon"><CloudSun size={48} /></div>
            <div className="live-current-reading">
              <div className="live-current-temperature"><strong>{displayNumber(weather?.temperature)}</strong><span>°C</span></div>
              <span className="live-current-condition">Air temperature</span>
            </div>
          </div>
          <div className="live-current-description">
            <strong>{location.name}</strong>
            <span>{isNumber(weather?.feelsLike) ? `Feels like ${weather.feelsLike.toFixed(1)}°C` : 'Apparent temperature unavailable'}</span>
          </div>
          <div className="live-current-range">
            <span><ArrowUp size={13} /> High <strong>{highestForecast === null ? '—' : `${highestForecast.toFixed(1)}°`}</strong></span>
            <span><ArrowDown size={13} /> Low <strong>{lowestForecast === null ? '—' : `${lowestForecast.toFixed(1)}°`}</strong></span>
          </div>
          <div className="live-current-foot">
            <span><Clock3 size={13} /> Provider time {formatTime(weather?.observationTime, timezone)}</span>
            <span>{weather ? 'Live provider estimate' : loading ? 'Loading provider estimate…' : 'Provider estimate unavailable'}</span>
          </div>
        </article>

        <article className="live-panel live-forecast-panel live-hourly-panel">
          <div className="live-panel-heading">
            <h2><Activity size={15} /> 24-Hour Forecast</h2>
            <span className="live-panel-badge">Hourly · provider</span>
          </div>
          <RequestMessage
            loading={forecastLoading ? 'Loading provider forecast…' : ''}
            error={forecastError}
            empty={!forecastLoading && !forecastError && forecastPoints.length === 0 ? 'No forecast points were returned.' : ''}
            onRetry={() => setForecastRetry((value) => value + 1)}
          />
          {!forecastLoading && !forecastError && hourlyPoints.length > 0 && (
            <>
              <div className="live-forecast-chart" role="img" aria-label="24-hour air and apparent temperature forecast in degrees Celsius">
                <ResponsiveContainer width="100%" height={142}>
                  <LineChart data={forecastChartPoints} margin={{ top: 8, right: 12, bottom: 4, left: 0 }}>
                    <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="label" tick={{ fontSize: 9, fill: 'var(--muted)' }} tickLine={false} />
                    <YAxis width={38} tick={{ fontSize: 9, fill: 'var(--muted)' }} tickLine={false} axisLine={false} unit="°" />
                    <Tooltip formatter={(value, name) => [`${Number(value).toFixed(1)} °C`, name]} />
                    <Legend />
                    <Line type="monotone" dataKey="temperature" name="Air temperature" stroke="#1268e8" strokeWidth={2} dot={{ r: 2 }} connectNulls={false} />
                    <Line type="monotone" dataKey="apparentTemperature" name="Feels like" stroke="#f97316" strokeWidth={1.8} strokeDasharray="5 4" dot={false} connectNulls={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
              <div className="live-forecast-table-wrap">
                <table className="live-forecast-table">
                  <thead><tr><th>Local time</th>{hourlyPoints.map((point) => <th key={point.time}>{formatForecastHour(point.time)}</th>)}</tr></thead>
                  <tbody>
                    <tr><th>Temp (°C)</th>{hourlyPoints.map((point) => <td key={point.time}>{isNumber(point.temperature_c) ? point.temperature_c.toFixed(1) : '—'}</td>)}</tr>
                    <tr><th>Feels like (°C)</th>{hourlyPoints.map((point) => <td key={point.time}>{isNumber(point.apparent_temperature_c) ? point.apparent_temperature_c.toFixed(1) : '—'}</td>)}</tr>
                    <tr><th>Humidity (%)</th>{hourlyPoints.map((point) => <td key={point.time}>{isNumber(point.relative_humidity_percent) ? point.relative_humidity_percent.toFixed(0) : '—'}</td>)}</tr>
                    <tr><th>Wind (km/h)</th>{hourlyPoints.map((point) => <td key={point.time}>{isNumber(point.wind_speed_kmh) ? point.wind_speed_kmh.toFixed(1) : '—'}</td>)}</tr>
                    <tr><th>Precip (mm)</th>{hourlyPoints.map((point) => <td key={point.time}>{isNumber(point.precipitation_mm) ? point.precipitation_mm.toFixed(1) : '—'}</td>)}</tr>
                  </tbody>
                </table>
              </div>
            </>
          )}
          <div className="live-panel-footer">Provider forecast, not an UrbanHeatAI ML prediction.</div>
        </article>

        <article className="live-panel live-daily-panel">
          <div className="live-panel-heading">
            <h2><Clock3 size={15} /> 7-Day Forecast</h2>
            <span className="live-panel-badge">Daily · provider</span>
          </div>
          <RequestMessage
            loading={forecastLoading ? 'Loading daily forecast…' : ''}
            error={forecastError}
            empty={!forecastLoading && !forecastError && dailyPoints.length === 0 ? 'No daily forecast data was returned.' : ''}
            onRetry={() => setForecastRetry((value) => value + 1)}
          />
          {!forecastLoading && !forecastError && dailyPoints.length > 0 && (
            <div className="live-daily-list">
              <div className="live-daily-header"><span>Day</span><span>Min</span><span>Max</span><span>Rain</span></div>
              {dailyPoints.slice(0, 7).map((day) => (
                <div className="live-daily-row" key={day.date}>
                  <strong>{day.label}</strong>
                  <span>{day.low === null ? '—' : `${day.low.toFixed(1)}°`}</span>
                  <span>{day.high === null ? '—' : `${day.high.toFixed(1)}°`}</span>
                  <span>{day.precipitation === null ? '—' : `${day.precipitation.toFixed(1)} mm`}</span>
                </div>
              ))}
            </div>
          )}
          <div className="live-panel-footer">Daily values summarize the provider's hourly forecast points.</div>
          <button type="button" className="live-link-button" onClick={() => onNavigate('Forecast')}>View forecast details <ArrowRight size={13} /></button>
        </article>
      </section>

      <section className="live-insights-grid">
        <article className="live-panel live-precipitation-panel">
          <div className="live-panel-heading">
            <h2><Droplets size={15} /> Precipitation Probability</h2>
            <span className="live-panel-badge">Next 24 hours</span>
          </div>
          {forecastLoading && <RequestMessage loading="Loading precipitation forecast…" />}
          {!forecastLoading && forecastError && <RequestMessage error={forecastError} onRetry={() => setForecastRetry((value) => value + 1)} />}
          {!forecastLoading && !forecastError && precipitationChartPoints.some((point) => isNumber(point.probability)) && (
            <div className="live-precipitation-chart" role="img" aria-label="Hourly precipitation probability forecast as a percentage">
              <ResponsiveContainer width="100%" height={150}>
                <BarChart data={precipitationChartPoints} margin={{ top: 8, right: 8, bottom: 0, left: -18 }}>
                  <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="label" tick={{ fontSize: 9, fill: 'var(--muted)' }} tickLine={false} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 9, fill: 'var(--muted)' }} tickLine={false} axisLine={false} unit="%" />
                  <Tooltip formatter={(value) => [`${Number(value).toFixed(0)}%`, 'Precipitation probability']} />
                  <Bar dataKey="probability" name="Precipitation probability" fill="#4388ed" radius={[3, 3, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
          {!forecastLoading && !forecastError && !precipitationChartPoints.some((point) => isNumber(point.probability)) && (
            <RequestMessage empty="Precipitation probability is not available from this forecast response." />
          )}
        </article>

        <section className="live-metrics-panel">
          <div className="live-panel-heading"><h2><Thermometer size={15} /> Current Conditions</h2></div>
          <div className="live-metrics-grid">
            {metrics.map((metric) => <MetricTile key={metric.label} {...metric} />)}
          </div>
        </section>

        <article className="live-panel live-air-panel">
          <div className="live-panel-heading">
            <h2><Wind size={15} /> Air Quality</h2><span className="live-aqi-label">US AQI</span>
          </div>
          <RequestMessage
            loading={airQualityLoading ? 'Loading air-quality readings…' : ''}
            error={airQualityError}
            empty={!airQualityLoading && !airQualityError && !currentAirQuality ? 'No current air-quality readings were returned.' : ''}
            onRetry={() => setAirQualityRetry((value) => value + 1)}
          />
          {!airQualityLoading && !airQualityError && aqi !== null && aqiCategory && (
            <div className="live-aqi-display">
              <div className="live-aqi-meter" aria-label={`US AQI ${Math.round(aqi)}, ${aqiCategory.label}`}>
                <div className="live-aqi-track" />
                <span className="live-aqi-marker" style={{ left: `${Math.min(100, Math.max(0, aqi / 5))}%` }} />
                <strong>{Math.round(aqi)}</strong><small>{aqiCategory.label}</small>
              </div>
            </div>
          )}
          {!airQualityLoading && !airQualityError && pollutants.length > 0 && (
            <div className="live-pollutant-list">
              {pollutants.slice(0, 3).map(([label, value]) => <div key={label}><span>{label}</span><strong>{value.toFixed(1)} µg/m³</strong></div>)}
            </div>
          )}
          <p className="live-provider-note">
            {airQuality?.provider
              ? `Provider estimate from ${String(airQuality.provider).replace(/[_-]+/g, ' ')}; not a certified station reading.`
              : 'Air quality is supplied by a separate provider feed.'}
          </p>
        </article>

        <article className="live-panel live-summary-panel">
          <div className="live-panel-heading"><h2><Activity size={15} /> Next 24 Hours</h2></div>
          {forecastLoading && <RequestMessage loading="Summarizing available forecast…" />}
          {!forecastLoading && forecastError && <RequestMessage error={forecastError} onRetry={() => setForecastRetry((value) => value + 1)} />}
          {!forecastLoading && !forecastError && forecastPoints.length > 0 && (
            <div className="live-summary-content">
              <div><span>Temperature range</span><strong>{lowestForecast === null || highestForecast === null ? 'Unavailable' : `${lowestForecast.toFixed(1)}° – ${highestForecast.toFixed(1)}°C`}</strong></div>
              <div><span>Highest hourly rain chance</span><strong>{highestPrecipitationProbability === null ? 'Not provided' : `${highestPrecipitationProbability.toFixed(0)}%`}</strong></div>
              <div><span>Forecast precipitation total</span><strong>{totalNext24Precipitation === null ? 'Not provided' : `${totalNext24Precipitation.toFixed(1)} mm`}</strong></div>
              <small>Provider forecast; the trained ML model is not connected to this page.</small>
            </div>
          )}
        </article>
      </section>

      <aside className="live-data-note">
        <Info size={16} />
        <span><strong>Current weather estimates, air quality and forecasts are separate provider datasets.</strong><small>Weather values represent provider grid data, not street-level station measurements. Unavailable values remain unavailable; forecasts are not ML predictions.</small></span>
        <button type="button" onClick={() => onNavigate('Air Quality')}>Air quality details <ArrowRight size={12} /></button>
      </aside>

      <footer className="live-status-footer">
        <span><CloudSun size={14} /><small>Weather source<strong>{providerName}</strong></small></span>
        <span><Wind size={14} /><small>Air-quality source<strong>{airQuality?.provider ? String(airQuality.provider).replace(/[_-]+/g, ' ') : airQualityError ? 'Unavailable' : 'Loading'}</strong></small></span>
        <span><Clock3 size={14} /><small>Provider time<strong>{formatTime(weather?.observationTime, timezone)}</strong></small></span>
        <span><Activity size={14} /><small>Forecast coverage<strong>{dailyPoints.length ? `${Math.min(dailyPoints.length, 7)} available days` : forecastLoading ? 'Loading' : 'Unavailable'}</strong></small></span>
        <span className={`live-operational ${weather ? 'is-operational' : ''}`}><CheckCircle2 size={14} />{weather ? 'Weather service available' : loading ? 'Connecting to weather service' : 'Weather service unavailable'}</span>
      </footer>
    </div>
  )
}
