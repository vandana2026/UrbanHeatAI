import { useEffect, useRef, useState } from 'react'
import {
  Activity,
  AlertCircle,
  CheckCircle2,
  Clock3,
  CloudRain,
  Droplets,
  Flame,
  Gauge,
  Globe2,
  Info,
  LoaderCircle,
  MapPin,
  RefreshCw,
  ShieldAlert,
  Sun,
  Thermometer,
  Wind,
} from 'lucide-react'
import {
  CircleMarker,
  MapContainer,
  Popup,
  TileLayer,
} from 'react-leaflet'
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { apiRequest } from '../api'
import 'leaflet/dist/leaflet.css'
import './HeatRiskDashboard.css'

const RISK_LEVELS = {
  LOW: { label: 'Low', color: '#249b68', range: 'Below 32°C' },
  MODERATE: { label: 'Moderate', color: '#d3a21a', range: '32–<35°C' },
  HIGH: { label: 'High', color: '#ef722b', range: '35–<38°C' },
  EXTREME: { label: 'Extreme', color: '#dc443d', range: '38°C and above' },
}

function isNumber(value) {
  return value !== null && value !== undefined && value !== '' && Number.isFinite(Number(value))
}

function getRisk(level) {
  return RISK_LEVELS[String(level || '').toUpperCase()] || {
    label: 'Unavailable',
    color: '#839198',
    range: 'Not returned',
  }
}

function formatLocalTime(value) {
  const match = /^(\d{4}-\d{2}-\d{2})T(\d{2}):(\d{2})/.exec(value || '')
  if (!match) return value || 'Unavailable'
  const date = new Date(`${match[1]}T00:00:00Z`)
  const dateLabel = Number.isNaN(date.getTime())
    ? match[1]
    : new Intl.DateTimeFormat('en-IN', {
        month: 'short',
        day: 'numeric',
        timeZone: 'UTC',
      }).format(date)
  const hour = Number(match[2])
  return `${dateLabel} · ${hour % 12 || 12}:${match[3]} ${hour < 12 ? 'AM' : 'PM'}`
}

function makeNearbyPoints(latitude, longitude) {
  const longitudeOffset = 0.12 / Math.max(Math.cos(latitude * Math.PI / 180), 0.2)
  return [
    { name: 'Nearby grid point 1', latitude: latitude + 0.12, longitude },
    { name: 'Nearby grid point 2', latitude: latitude - 0.12, longitude },
    { name: 'Nearby grid point 3', latitude, longitude: longitude + longitudeOffset },
    { name: 'Nearby grid point 4', latitude, longitude: longitude - longitudeOffset },
  ].filter(point => Math.abs(point.latitude) <= 90 && Math.abs(point.longitude) <= 180)
}

function toForecastPoints(points) {
  return (Array.isArray(points) ? points : [])
    .filter(point => typeof point?.time === 'string')
    .map(point => ({
      ...point,
      chartTime: point.time,
      temperature: isNumber(point.temperature_c) ? Number(point.temperature_c) : null,
      apparent: isNumber(point.apparent_temperature_c) ? Number(point.apparent_temperature_c) : null,
    }))
}

function formatTemperature(value, unit = '°C') {
  return isNumber(value) ? `${Number(value).toFixed(1)} ${unit}` : 'Unavailable'
}

export default function HeatRiskDashboard({ location, weather, onRefreshWeather }) {
  const { latitude, longitude } = location
  const [refreshKey, setRefreshKey] = useState(0)
  const [scenarioTemperature, setScenarioTemperature] = useState(weather?.temperature ?? '')
  const [scenarioHumidity, setScenarioHumidity] = useState(weather?.humidity ?? '')
  const [scenario, setScenario] = useState(null)
  const [scenarioLoading, setScenarioLoading] = useState(false)
  const [scenarioError, setScenarioError] = useState('')
  const [snapshot, setSnapshot] = useState({
    key: '',
    risk: null,
    recommendations: null,
    forecast: null,
    airQuality: null,
    nearby: [],
    errors: [],
    nearbyFailures: 0,
  })
  const refreshCallback = useRef(onRefreshWeather)
  const requestKey = `${latitude}:${longitude}:${weather?.temperature}:${weather?.humidity}:${refreshKey}`
  const loading = snapshot.key !== requestKey
  const currentRisk = loading ? null : snapshot.risk
  const recommendations = loading ? null : snapshot.recommendations
  const forecast = loading ? null : snapshot.forecast
  const currentTemperature = isNumber(weather?.temperature) ? Number(weather.temperature) : null
  const humidity = isNumber(weather?.humidity) ? Number(weather.humidity) : null
  const pm25 = isNumber(snapshot.airQuality?.data?.current?.pm2_5)
    ? Number(snapshot.airQuality.data.current.pm2_5)
    : null
  const apparentTemperature = isNumber(weather?.feelsLike) ? Number(weather.feelsLike) : null
  const precipitation = isNumber(weather?.precipitation) ? Number(weather.precipitation) : null
  const heatIndex = isNumber(currentRisk?.heat_index?.heat_index_c)
    ? Number(currentRisk.heat_index.heat_index_c)
    : null
  const risk = getRisk(currentRisk?.risk_level)
  const providerName = String(weather?.provider || forecast?.source || 'Weather provider')
    .replace(/[_-]+/g, ' ')
    .replace(/\b\w/g, letter => letter.toUpperCase())
  const coordinates = `${Math.abs(Number(latitude)).toFixed(4)}°${Number(latitude) < 0 ? 'S' : 'N'}, ${Math.abs(Number(longitude)).toFixed(4)}°${Number(longitude) < 0 ? 'W' : 'E'}`
  const forecastPoints = toForecastPoints(forecast?.points)
  const pointsWithTemperatures = forecastPoints.filter(point => isNumber(point.temperature) || isNumber(point.apparent))
  const nearbyPoints = currentRisk ? [
    {
      name: location.name || 'Selected location',
      latitude: Number(latitude),
      longitude: Number(longitude),
      temperature: currentTemperature,
      humidity,
      heatIndex,
      risk,
      time: weather?.observationTime || '',
    },
    ...snapshot.nearby,
  ] : snapshot.nearby
  const riskLevel = currentRisk?.risk_level
  const dataTime = weather?.observationTime || ''

  useEffect(() => {
    refreshCallback.current = onRefreshWeather
  }, [onRefreshWeather])

  useEffect(() => {
    const controller = new AbortController()
    const params = new URLSearchParams({
      latitude: String(latitude),
      longitude: String(longitude),
    })
    const locationName = [location.name, location.admin1].filter(Boolean).join(', ')
    const riskParams = new URLSearchParams({
      temperature_c: String(weather?.temperature ?? ''),
      humidity_percent: String(weather?.humidity ?? ''),
      location_name: locationName || 'Selected location',
    })
    const nearbyLocations = makeNearbyPoints(Number(latitude), Number(longitude))
    const nearbyPromises = nearbyLocations.map(async point => {
      const currentParams = new URLSearchParams({
        latitude: String(point.latitude),
        longitude: String(point.longitude),
      })
      const result = await apiRequest(
        `/api/v1/weather/current?${currentParams.toString()}`,
        { signal: controller.signal },
      )
      const current = result?.data?.current
      if (!isNumber(current?.temperature_c) || !isNumber(current?.relative_humidity_percent)) {
        throw new Error('Provider did not return temperature and humidity.')
      }
      const nearbyRiskParams = new URLSearchParams({
        temperature_c: String(current.temperature_c),
        humidity_percent: String(current.relative_humidity_percent),
        location_name: point.name,
      })
      const riskResult = await apiRequest(
        `/api/v1/heat-risk?${nearbyRiskParams.toString()}`,
        { signal: controller.signal },
      )
      return {
        ...point,
        temperature: Number(current.temperature_c),
        humidity: Number(current.relative_humidity_percent),
        heatIndex: isNumber(riskResult?.heat_index?.heat_index_c)
          ? Number(riskResult.heat_index.heat_index_c)
          : null,
        risk: getRisk(riskResult?.risk_level),
        time: current.time || '',
        provider: result.provider,
      }
    })

    Promise.all([
      apiRequest(`/api/v1/heat-risk?${riskParams.toString()}`, { signal: controller.signal })
        .then(value => ({ value }), error => ({ error })),
      apiRequest(`/api/v1/forecast?${params.toString()}&hours=24`, { signal: controller.signal })
        .then(value => ({ value }), error => ({ error })),
      apiRequest(`/api/v1/air-quality?${params.toString()}`, { signal: controller.signal })
        .then(value => ({ value }), error => ({ error })),
      Promise.allSettled(nearbyPromises),
    ]).then(([riskResult, forecastResult, airQualityResult, nearbyResults]) => {
      if (controller.signal.aborted) return
      const nearby = nearbyResults
        .filter(result => result.status === 'fulfilled')
        .map(result => result.value)
      const nearbyFailures = nearbyResults.length - nearby.length
      const errors = []
      if (riskResult.error) errors.push(`Heat-risk calculation failed: ${riskResult.error.message}`)
      if (forecastResult.error) errors.push(`Hourly forecast unavailable: ${forecastResult.error.message}`)
      if (airQualityResult.error) errors.push(`PM2.5 reading unavailable: ${airQualityResult.error.message}`)
      setSnapshot({
        key: requestKey,
        risk: riskResult.value || null,
        recommendations: null,
        forecast: forecastResult.value || null,
        airQuality: airQualityResult.value || null,
        nearby,
        errors,
        nearbyFailures,
      })
      if (riskResult.value) {
        const recommendationPayload = {
          temperature_c: Number(weather?.temperature),
          humidity_percent: Number(weather?.humidity),
          risk_level: riskResult.value.risk_level,
        }
        apiRequest('/api/v1/recommendations', {
          method: 'POST',
          body: JSON.stringify(recommendationPayload),
          signal: controller.signal,
        }).then(value => {
          if (!controller.signal.aborted) {
            setSnapshot(previous => previous.key === requestKey
              ? { ...previous, recommendations: value }
              : previous)
          }
        }).catch(error => {
          if (!controller.signal.aborted) {
            setSnapshot(previous => previous.key === requestKey
              ? {
                  ...previous,
                  errors: [...previous.errors, `Recommendations unavailable: ${error.message}`],
                }
              : previous)
          }
        })
      }
    })

    return () => controller.abort()
  }, [latitude, longitude, location.name, location.admin1, weather?.temperature, weather?.humidity, requestKey])

  useEffect(() => {
    const intervalId = window.setInterval(() => {
      setRefreshKey(value => value + 1)
      refreshCallback.current?.()
    }, 15 * 60 * 1000)
    return () => window.clearInterval(intervalId)
  }, [latitude, longitude])

  function refreshData() {
    setRefreshKey(value => value + 1)
    refreshCallback.current?.()
  }

  async function runScenario(event) {
    event.preventDefault()
    setScenarioLoading(true)
    setScenarioError('')
    try {
      const params = new URLSearchParams({
        temperature_c: String(scenarioTemperature),
        humidity_percent: String(scenarioHumidity),
        location_name: `${location.name || 'Selected location'} (scenario)`,
      })
      const result = await apiRequest(`/api/v1/heat-risk?${params.toString()}`)
      const advice = await apiRequest('/api/v1/recommendations', {
        method: 'POST',
        body: JSON.stringify({
          temperature_c: Number(scenarioTemperature),
          humidity_percent: Number(scenarioHumidity),
          risk_level: result.risk_level,
        }),
      })
      setScenario({ risk: result, recommendations: advice })
    } catch (error) {
      setScenarioError(error.message || 'Scenario calculation failed.')
    } finally {
      setScenarioLoading(false)
    }
  }

  const availableFactorCount = [currentTemperature, humidity].filter(isNumber).length
  const mapCenter = [Number(latitude), Number(longitude)]
  const recommendationsList = [
    ...(Array.isArray(recommendations?.recommendations) ? recommendations.recommendations : []),
    ...(Array.isArray(recommendations?.additional_notes) ? recommendations.additional_notes : []),
  ]

  return (
    <div className="analysis-page heat-risk-dashboard">
      <header className="hr-dashboard-heading">
        <div>
          <h1><ShieldAlert size={20} /> Heat Risk <span /></h1>
          <p>Real-time heat-risk assessment and provider forecast for your selected location.</p>
        </div>
        <button type="button" className="hr-refresh-button" onClick={refreshData} disabled={loading}>
          {loading ? <LoaderCircle size={14} className="hr-spin" /> : <RefreshCw size={14} />}
          {loading ? 'Updating…' : 'Refresh data'}
        </button>
      </header>

      <section className="hr-meta-strip" aria-label="Heat-risk data status">
        <div><MapPin size={15} /><span><small>Location</small><strong>{[location.name, location.admin1, location.country].filter(Boolean).join(', ')}</strong></span></div>
        <div><Gauge size={15} /><span><small>Coordinates</small><strong>{coordinates}</strong></span></div>
        <div><Clock3 size={15} /><span><small>Local time{weather?.timezone ? ` · ${weather.timezone}` : ''}</small><strong>{formatLocalTime(dataTime)}</strong></span></div>
        <div><Globe2 size={15} /><span><small>Weather source</small><strong>{providerName}</strong></span></div>
        <div><RefreshCw size={15} /><span><small>Last updated</small><strong>{formatLocalTime(dataTime)}</strong></span></div>
      </section>

      {!loading && snapshot.errors.length > 0 && (
        <div className="hr-error-banner" role="status">
          <AlertCircle size={15} />
          <span>{snapshot.errors.join(' ')}</span>
          <button type="button" onClick={refreshData}>Retry</button>
        </div>
      )}

      <section className="hr-summary-grid">
        <article className="hr-risk-card">
          <div className="hr-card-title"><h2>Current Heat Risk Level</h2><span title="Backend rule-based classification from air temperature and relative humidity"><Info size={13} /></span></div>
          {loading ? (
            <div className="hr-state"><LoaderCircle size={20} className="hr-spin" /> Calculating current risk…</div>
          ) : currentRisk ? (
            <>
              <div className="hr-risk-gauge" style={{ '--hr-risk-color': risk.color }}>
                <div className="hr-gauge-track" />
                <strong><Flame size={15} />{risk.label}</strong>
                <span>Heat index: {formatTemperature(heatIndex)}</span>
              </div>
            </>
          ) : (
            <div className="hr-state">Current weather inputs are unavailable.</div>
          )}
        </article>

        <MetricCard icon={Thermometer} title="Temperature" value={formatTemperature(currentTemperature)} note={apparentTemperature === null ? 'Provider estimate at selected coordinates' : `Feels like ${formatTemperature(apparentTemperature)}`} tone="red" />
        <MetricCard icon={Droplets} title="Relative Humidity" value={isNumber(humidity) ? `${Number(humidity).toFixed(0)}%` : 'Unavailable'} note="Provider estimate at selected coordinates" tone="blue" />
        <MetricCard icon={Thermometer} title="Heat Index" value={formatTemperature(heatIndex)} note={heatIndex === null ? 'Not calculated in current conditions' : 'Backend calculation'} tone="orange" />
        <MetricCard icon={Sun} title="UV Index" value={isNumber(weather?.uvIndex) ? Number(weather.uvIndex).toFixed(1) : 'Unavailable'} note="Provider estimate · not used in risk formula" tone="amber" />
        <MetricCard icon={Wind} title="Wind Speed" value={isNumber(weather?.windSpeed) ? `${Number(weather.windSpeed).toFixed(1)} km/h` : 'Unavailable'} note="Provider estimate at selected coordinates" tone="green" />
        <MetricCard icon={CloudRain} title="Precipitation" value={precipitation === null ? 'Unavailable' : `${precipitation.toFixed(1)} mm`} note="Provider estimate at selected coordinates" tone="blue" />
      </section>

      {currentRisk && (
        <div className="hr-risk-callout" style={{ '--hr-risk-color': risk.color }}>
          <Flame size={14} />
          <span><strong>{risk.label} heat risk</strong><small>{currentRisk.explanation?.summary || currentRisk.heat_index?.message}</small></span>
        </div>
      )}

      <section className="hr-main-grid">
        <article className="hr-panel hr-trend-panel">
          <div className="hr-card-title">
            <h2><Activity size={15} /> Heat Conditions Trend · Next 24 Hours</h2>
            <span className="hr-panel-badge">Hourly · °C</span>
          </div>
          {loading && forecastPoints.length === 0 ? (
            <div className="hr-chart-state"><LoaderCircle size={17} className="hr-spin" /> Loading hourly forecast…</div>
          ) : pointsWithTemperatures.length > 0 ? (
            <div className="hr-chart" role="img" aria-label="Provider forecast of air temperature and apparent temperature for the next 24 hours">
              <ResponsiveContainer width="100%" height={160}>
                <LineChart data={pointsWithTemperatures} margin={{ top: 10, right: 12, bottom: 4, left: -12 }}>
                  <CartesianGrid stroke="var(--border, #e5edef)" strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="chartTime" tickFormatter={value => formatLocalTime(value).replace(/^.+ · /, '')} tickLine={false} axisLine={false} minTickGap={20} tick={{ fontSize: 9, fill: 'var(--muted, #71838b)' }} />
                  <YAxis tickLine={false} axisLine={false} tick={{ fontSize: 9, fill: 'var(--muted, #71838b)' }} />
                  <Tooltip
                    labelFormatter={value => formatLocalTime(value)}
                    formatter={(value, name) => [isNumber(value) ? `${Number(value).toFixed(1)} °C` : 'Unavailable', name]}
                  />
                  <Line type="monotone" dataKey="temperature" name="Air temperature" stroke="#ef6a50" strokeWidth={2} dot={false} connectNulls={false} />
                  <Line type="monotone" dataKey="apparent" name="Apparent temperature" stroke="#e5a331" strokeWidth={2} strokeDasharray="5 4" dot={false} connectNulls={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="hr-chart-state">{snapshot.errors.find(message => message.startsWith('Hourly forecast')) || 'The provider did not return hourly temperature data.'}</div>
          )}
          <p className="hr-panel-note">Provider forecast · risk is calculated for current conditions only.</p>
        </article>

        <article className="hr-panel hr-map-panel">
          <div className="hr-card-title">
            <h2><MapPin size={15} /> Heat Risk Map</h2>
            <span className="hr-panel-badge">Coordinate grid points</span>
          </div>
          <div className="hr-map-wrap">
            <MapContainer center={mapCenter} zoom={9} minZoom={4} maxZoom={17} scrollWheelZoom className="hr-leaflet-map">
              <TileLayer
                attribution='&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a> contributors'
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                maxZoom={19}
              />
              {nearbyPoints.map(point => (
                <CircleMarker
                  key={`${point.name}-${point.latitude}-${point.longitude}`}
                  center={[point.latitude, point.longitude]}
                  radius={point.name === location.name ? 10 : 7}
                  pathOptions={{ color: '#fff', weight: 2, fillColor: point.risk?.color || '#849198', fillOpacity: 0.92 }}
                >
                  <Popup>
                    <strong>{point.name}</strong>
                    <p>Risk level: {point.risk?.label || 'Unavailable'}</p>
                    <p>Temperature: {formatTemperature(point.temperature)}</p>
                    <p>Humidity: {isNumber(point.humidity) ? `${Number(point.humidity).toFixed(0)}%` : 'Unavailable'}</p>
                    <p>Coordinates: {Number(point.latitude).toFixed(4)}, {Number(point.longitude).toFixed(4)}</p>
                    {point.time && <p>Provider time: {formatLocalTime(point.time)}</p>}
                  </Popup>
                </CircleMarker>
              ))}
            </MapContainer>
            {loading && <div className="hr-map-loading"><LoaderCircle size={15} className="hr-spin" /> Loading nearby data…</div>}
          </div>
          <div className="hr-legend">
            {Object.entries(RISK_LEVELS).map(([key, item]) => (
              <span key={key}><i style={{ background: item.color }} />{item.label}</span>
            ))}
          </div>
          <p className="hr-panel-note">
            {loading
              ? 'Loading nearby coordinates.'
              : `${snapshot.nearby.length} nearby estimates${snapshot.nearbyFailures ? ` · ${snapshot.nearbyFailures} unavailable` : ''}.`}
            {' '}Provider grid, not street monitors.
          </p>
        </article>

        <article className="hr-panel hr-factors-panel">
          <div className="hr-card-title"><h2><Gauge size={15} /> Heat Risk by Factors</h2><span className="hr-panel-badge">{availableFactorCount}/2 inputs</span></div>
          <div className="hr-factor-list">
            <FactorRow icon={Thermometer} label="Air temperature" value={formatTemperature(currentTemperature)} color="#ef6256" />
            <FactorRow icon={Droplets} label="Relative humidity" value={isNumber(humidity) ? `${Number(humidity).toFixed(0)}%` : 'Unavailable'} color="#4388df" />
            <FactorRow icon={Sun} label="UV index" value={isNumber(weather?.uvIndex) ? Number(weather.uvIndex).toFixed(1) : 'Unavailable'} color="#e2a62c" />
            <FactorRow icon={Wind} label="Wind speed" value={isNumber(weather?.windSpeed) ? `${Number(weather.windSpeed).toFixed(1)} km/h` : 'Unavailable'} color="#4caa68" />
            <FactorRow icon={Activity} label="PM2.5" value={pm25 === null ? 'Unavailable' : `${pm25.toFixed(1)} µg/m³`} color="#3eaa79" />
          </div>
          <p className="hr-panel-note">Risk formula uses temperature + humidity only.</p>
          <details className="hr-scenario-details">
            <summary>Run a manual scenario</summary>
            <form className="hr-scenario-form" onSubmit={runScenario}>
              <label>
                Temperature (°C)
                <input
                  type="number"
                  min="-50"
                  max="60"
                  step="0.1"
                  value={scenarioTemperature}
                  onChange={event => setScenarioTemperature(event.target.value)}
                  required
                />
              </label>
              <label>
                Relative humidity (%)
                <input
                  type="number"
                  min="0"
                  max="100"
                  step="1"
                  value={scenarioHumidity}
                  onChange={event => setScenarioHumidity(event.target.value)}
                  required
                />
              </label>
              <button type="submit" disabled={scenarioLoading}>
                {scenarioLoading ? <LoaderCircle size={13} className="hr-spin" /> : <Gauge size={13} />}
                {scenarioLoading ? 'Calculating…' : 'Calculate scenario'}
              </button>
            </form>
            {scenarioError && <p className="hr-scenario-error" role="alert">{scenarioError}</p>}
            {scenario && (
              <div className="hr-scenario-result">
                <strong style={{ color: getRisk(scenario.risk.risk_level).color }}>
                  {getRisk(scenario.risk.risk_level).label} · Heat index {formatTemperature(scenario.risk.heat_index?.heat_index_c)}
                </strong>
                <small>Separate what-if calculation; live weather cards above are unchanged.</small>
                {scenario.recommendations.recommendations?.[0] && <small>{scenario.recommendations.recommendations[0]}</small>}
              </div>
            )}
          </details>
        </article>
      </section>

      <section className="hr-bottom-grid">
        <article className="hr-panel hr-threshold-panel">
          <div className="hr-card-title"><h2>Heat Risk Levels</h2><span className="hr-panel-badge">Project thresholds</span></div>
          <div className="hr-threshold-list">
            {Object.entries(RISK_LEVELS).map(([key, item]) => (
              <div key={key} className={`hr-threshold-row ${String(riskLevel).toUpperCase() === key ? 'is-current' : ''}`} style={{ '--hr-threshold-color': item.color }}>
                <span><i style={{ background: item.color }} />{item.label}</span>
                <strong>{item.range}</strong>
              </div>
            ))}
          </div>
          <p className="hr-panel-note">Project thresholds, not official alerts.</p>
        </article>

        <article className="hr-panel hr-vulnerable-panel">
          <div className="hr-card-title"><h2><Info size={15} /> Heat-Sensitive Groups</h2><span className="hr-panel-badge">General guidance</span></div>
          <div className="hr-groups-grid">
            <GroupCard icon={Activity} title="Children" note="May need extra care in hot conditions." />
            <GroupCard icon={Activity} title="Older adults" note="Consider more frequent rest and hydration." />
            <GroupCard icon={Activity} title="Outdoor workers" note="Take suitable breaks in cooler or shaded places." />
            <GroupCard icon={Activity} title="People with health conditions" note="Follow advice from their healthcare provider." />
          </div>
          <p className="hr-panel-note">General guidance; not a personal medical assessment.</p>
        </article>

        <article className="hr-panel hr-recommendations-panel">
          <div className="hr-card-title"><h2><ShieldAlert size={15} /> Recommendations</h2><span className="hr-panel-badge">Backend guidance</span></div>
          {loading && !recommendations ? (
            <div className="hr-recommendation-state"><LoaderCircle size={16} className="hr-spin" /> Loading guidance…</div>
          ) : recommendationsList.length > 0 ? (
            <ul className="hr-recommendations-list">
              {recommendationsList.map((item, index) => <li key={`${item}-${index}`}><CheckCircle2 size={13} />{item}</li>)}
            </ul>
          ) : (
            <div className="hr-recommendation-state">{currentRisk ? 'No recommendations returned.' : 'Recommendations unavailable until current risk is calculated.'}</div>
          )}
          <p className="hr-panel-note">{recommendations?.note || currentRisk?.disclaimer || 'General guidance only. Follow official local advisories.'}</p>
        </article>
      </section>

      <footer className="hr-dashboard-footer">
        <span><ShieldAlert size={14} /><small>Model<strong>Rule-based heat-index service</strong></small></span>
        <span><Thermometer size={14} /><small>Risk inputs<strong>{availableFactorCount}/2 current inputs</strong></small></span>
        <span><RefreshCw size={14} /><small>Refresh<strong>Every 15 minutes · manual refresh</strong></small></span>
        <span><MapPin size={14} /><small>Coverage<strong>Selected + nearby coordinates</strong></small></span>
        <span className={`hr-system-status ${currentRisk && !loading ? 'is-ready' : ''}`}>
          {loading ? <LoaderCircle size={13} className="hr-spin" /> : currentRisk ? <CheckCircle2 size={13} /> : <AlertCircle size={13} />}
          {loading ? 'Updating data' : currentRisk ? 'Assessment available' : 'Data unavailable'}
        </span>
      </footer>
    </div>
  )
}

function MetricCard({ icon: Icon, title, value, note, tone }) {
  return (
    <article className={`hr-metric-card tone-${tone}`}>
      <div className="hr-metric-title"><span><Icon size={15} /></span><strong>{title}</strong></div>
      <strong className="hr-metric-value">{value}</strong>
      <small>{note}</small>
    </article>
  )
}

function FactorRow({ icon: Icon, label, value, color }) {
  return (
    <div className="hr-factor-row">
      <span className="hr-factor-icon" style={{ color, background: `${color}18` }}><Icon size={14} /></span>
      <strong>{label}</strong>
      <b>{value}</b>
    </div>
  )
}

function GroupCard({ icon: Icon, title, note }) {
  return (
    <div className="hr-group-card">
      <span><Icon size={13} /></span>
      <strong>{title}</strong>
      <small>{note}</small>
    </div>
  )
}
