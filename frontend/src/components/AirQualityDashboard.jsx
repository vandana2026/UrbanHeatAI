import { useEffect, useRef, useState } from 'react'
import {
  Activity,
  AlertCircle,
  CheckCircle2,
  Clock3,
  Gauge,
  Globe2,
  Info,
  LoaderCircle,
  MapPin,
  RefreshCw,
  Wind,
} from 'lucide-react'
import {
  CircleMarker,
  MapContainer,
  Popup,
  TileLayer,
  useMap,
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
import './AirQualityDashboard.css'

const POLLUTANTS = [
  { key: 'pm2_5', label: 'PM2.5', unit: 'µg/m³', color: '#22a66a' },
  { key: 'pm10', label: 'PM10', unit: 'µg/m³', color: '#6aae36' },
  { key: 'ozone', label: 'O₃', unit: 'µg/m³', color: '#8b94a3' },
  { key: 'nitrogen_dioxide', label: 'NO₂', unit: 'µg/m³', color: '#f0a82e' },
  { key: 'carbon_monoxide', label: 'CO', unit: 'µg/m³', color: '#42a995' },
]

function isNumber(value) {
  return typeof value === 'number' && Number.isFinite(value)
}

function aqiCategory(value) {
  if (!isNumber(value)) return { label: 'Unavailable', color: '#8492a6', range: '—' }
  if (value <= 50) return { label: 'Good', color: '#22a66a', range: '0–50' }
  if (value <= 100) return { label: 'Moderate', color: '#d6a916', range: '51–100' }
  if (value <= 150) return { label: 'Unhealthy for sensitive groups', color: '#f07828', range: '101–150' }
  if (value <= 200) return { label: 'Unhealthy', color: '#e94c36', range: '151–200' }
  if (value <= 300) return { label: 'Very unhealthy', color: '#9b4fc0', range: '201–300' }
  return { label: 'Hazardous', color: '#7c2455', range: '301+' }
}

function formatProvider(provider) {
  return String(provider || 'Unavailable')
    .replace(/[_-]+/g, ' ')
    .replace(/^open meteo/i, 'Open-Meteo')
    .replace(/\b(?!Meteo\b)[a-z]/g, letter => letter.toUpperCase())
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

function toHourlyPoints(hourly) {
  const times = Array.isArray(hourly?.time) ? hourly.time : []
  return times.map((time, index) => {
    const point = { time }
    for (const pollutant of POLLUTANTS) {
      const values = hourly?.[pollutant.key]
      point[pollutant.key] = Array.isArray(values) && isNumber(values[index])
        ? values[index]
        : null
    }
    point.us_aqi = Array.isArray(hourly?.us_aqi) && isNumber(hourly.us_aqi[index])
      ? hourly.us_aqi[index]
      : null
    point.european_aqi = Array.isArray(hourly?.european_aqi) && isNumber(hourly.european_aqi[index])
      ? hourly.european_aqi[index]
      : null
    return point
  }).filter(point => typeof point.time === 'string')
}

function getNext24Hours(points, currentTime) {
  const match = /^(\d{4}-\d{2}-\d{2})T(\d{2}):/.exec(currentTime || '')
  if (!match) return []
  const start = new Date(`${match[1]}T${match[2]}:00:00Z`)
  if (Number.isNaN(start.getTime())) return []
  const startTime = start.toISOString().slice(0, 16)
  const endTime = new Date(start.getTime() + 24 * 60 * 60 * 1000).toISOString().slice(0, 16)
  return points.filter(point => point.time >= startTime && point.time < endTime)
}

function makeNearbyLocations(latitude, longitude) {
  const longitudeOffset = 0.12 / Math.max(Math.cos(latitude * Math.PI / 180), 0.2)
  return [
    { name: 'Nearby grid point 1', latitude: latitude + 0.12, longitude },
    { name: 'Nearby grid point 2', latitude: latitude - 0.12, longitude },
    { name: 'Nearby grid point 3', latitude, longitude: longitude + longitudeOffset },
    { name: 'Nearby grid point 4', latitude, longitude: longitude - longitudeOffset },
  ].filter(point => Math.abs(point.latitude) <= 90 && Math.abs(point.longitude) <= 180)
}

function getGuidance(value) {
  if (!isNumber(value)) return 'A current AQI-based summary is unavailable until the provider returns an index.'
  if (value <= 50) return 'Air quality is in the Good category. Routine outdoor activity is generally appropriate.'
  if (value <= 100) return 'Air quality is Moderate. Unusually sensitive people may choose to reduce prolonged outdoor exertion.'
  if (value <= 150) return 'Sensitive groups may consider limiting prolonged or heavy outdoor exertion.'
  if (value <= 200) return 'Air quality is Unhealthy. Consider reducing prolonged outdoor exertion, especially if sensitive.'
  if (value <= 300) return 'Air quality is Very Unhealthy. Consider limiting outdoor exposure and follow local advisories.'
  return 'Air quality is Hazardous. Limit outdoor exposure and follow local public-health guidance.'
}

function MiniTrend({ points, field, color }) {
  const values = points.filter(point => isNumber(point[field]))
  if (values.length < 2) return <span className="aq-mini-unavailable">Hourly outlook unavailable</span>
  return (
    <div className="aq-mini-chart" aria-label={`${field.replaceAll('_', ' ')} hourly provider outlook`}>
      <ResponsiveContainer width="100%" height={30}>
        <LineChart data={values}>
          <Line type="monotone" dataKey={field} stroke={color} strokeWidth={1.5} dot={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}

function MapSizeObserver() {
  const map = useMap()

  useEffect(() => {
    const container = map.getContainer()
    const observer = new ResizeObserver(() => map.invalidateSize({ pan: false }))
    observer.observe(container)
    const frame = window.requestAnimationFrame(() => map.invalidateSize({ pan: false }))

    return () => {
      window.cancelAnimationFrame(frame)
      observer.disconnect()
    }
  }, [map])

  return null
}

export default function AirQualityDashboard({ location, onRefreshWeather }) {
  const { latitude, longitude } = location
  const [refreshKey, setRefreshKey] = useState(0)
  const [snapshot, setSnapshot] = useState({ key: '', value: null, error: '', nearbyFailures: 0 })
  const refreshCallback = useRef(onRefreshWeather)
  const requestKey = `${latitude}:${longitude}:${refreshKey}`
  const loading = snapshot.key !== requestKey
  const response = loading ? null : snapshot.value
  const error = loading ? '' : snapshot.error
  const current = response?.data?.current
  const timezone = response?.data?.location?.timezone || location.timezone || ''
  const hourlyPoints = getNext24Hours(
    toHourlyPoints(response?.data?.hourly),
    current?.time,
  )
  const currentAqi = isNumber(current?.us_aqi) ? current.us_aqi : null
  const category = aqiCategory(currentAqi)
  const providerName = formatProvider(response?.provider)
  const latitudeValue = isNumber(response?.latitude) ? response.latitude : Number(latitude)
  const longitudeValue = isNumber(response?.longitude) ? response.longitude : Number(longitude)
  const coordinates = `${Math.abs(latitudeValue).toFixed(4)}°${latitudeValue < 0 ? 'S' : 'N'}, ${Math.abs(longitudeValue).toFixed(4)}°${longitudeValue < 0 ? 'W' : 'E'}`
  const observedAt = current?.time || ''
  const pollutantCards = POLLUTANTS.map(pollutant => ({
    ...pollutant,
    value: isNumber(current?.[pollutant.key]) ? current[pollutant.key] : null,
  }))
  const chartPoints = hourlyPoints.map(point => ({
    time: point.time,
    aqi: point.us_aqi,
    ...Object.fromEntries(POLLUTANTS.map(pollutant => [pollutant.key, point[pollutant.key]])),
  }))
  const forecastAqiValues = hourlyPoints.map(point => point.us_aqi).filter(isNumber)
  const forecastPeak = forecastAqiValues.length ? Math.max(...forecastAqiValues) : null
  const forecastPeakPoint = hourlyPoints.find(point => point.us_aqi === forecastPeak)
  const nearbyPoints = loading || !response ? [] : [
    {
      name: 'Selected location',
      latitude: latitudeValue,
      longitude: longitudeValue,
      aqi: currentAqi,
      category,
      time: observedAt,
    },
    ...(Array.isArray(response.nearby) ? response.nearby : []),
  ]

  useEffect(() => {
    refreshCallback.current = onRefreshWeather
  }, [onRefreshWeather])

  useEffect(() => {
    const controller = new AbortController()
    const nearbyLocations = makeNearbyLocations(Number(latitude), Number(longitude))
    const queryFor = (point, includeHourly = false) => {
      const params = new URLSearchParams({
        latitude: String(point.latitude),
        longitude: String(point.longitude),
        ...(includeHourly ? { include_hourly: 'true' } : {}),
      })
      return apiRequest(`/api/v1/air-quality?${params.toString()}`, { signal: controller.signal })
    }

    Promise.all([
      queryFor({ latitude, longitude }, true).then(
        result => ({ result }),
        requestError => ({ requestError }),
      ),
      Promise.allSettled(nearbyLocations.map(async point => {
        const result = await queryFor(point)
        const value = result?.data?.current?.us_aqi
        if (!isNumber(value)) throw new Error('Provider did not return a US AQI value for this point.')
        return {
          ...point,
          aqi: value,
          category: aqiCategory(value),
          time: result?.data?.current?.time || '',
        }
      })),
    ]).then(([primary, nearbyResults]) => {
      if (controller.signal.aborted) return
      const fulfilledNearby = nearbyResults
        .filter(result => result.status === 'fulfilled')
        .map(result => result.value)
      const nearbyFailures = nearbyResults.length - fulfilledNearby.length
      const selectedResult = primary.result
      if (primary.requestError) {
        setSnapshot({
          key: requestKey,
          value: { nearby: fulfilledNearby },
          error: primary.requestError.message || 'Air-quality provider request failed.',
          nearbyFailures,
        })
        return
      }
      const currentReading = selectedResult?.data?.current
      if (!currentReading || !isNumber(currentReading.us_aqi)) {
        setSnapshot({
          key: requestKey,
          value: { ...selectedResult, nearby: fulfilledNearby },
          error: 'The provider response did not include a valid current US AQI value.',
          nearbyFailures,
        })
        return
      }
      setSnapshot({
        key: requestKey,
        value: { ...selectedResult, nearby: fulfilledNearby },
        error: '',
        nearbyFailures,
      })
    })

    return () => controller.abort()
  }, [latitude, longitude, requestKey])

  useEffect(() => {
    const intervalId = window.setInterval(() => {
      setRefreshKey(value => value + 1)
      refreshCallback.current?.()
    }, 15 * 60 * 1000)
    return () => window.clearInterval(intervalId)
  }, [latitude, longitude])

  function refreshAirQuality() {
    setRefreshKey(value => value + 1)
    refreshCallback.current?.()
  }

  const recommendation = getGuidance(currentAqi)
  const forecastCategory = aqiCategory(forecastPeak)
  const statusLabel = error ? 'Provider unavailable' : current ? 'Live provider estimate' : loading ? 'Updating' : 'Unavailable'

  return (
    <div className="analysis-page air-quality-dashboard">
      <header className="aq-dashboard-heading">
        <div>
          <h1><Activity size={20} /> Air Quality Index <span /></h1>
          <p>Current air quality and pollutant outlook for your selected location.</p>
        </div>
        <button type="button" className="aq-refresh-button" onClick={refreshAirQuality} disabled={loading}>
          {loading ? <LoaderCircle size={14} className="refresh-spinning" /> : <RefreshCw size={14} />}
          {loading ? 'Updating…' : 'Refresh air quality'}
        </button>
      </header>

      <section className="aq-meta-strip" aria-label="Air-quality data status">
        <div><MapPin size={15} /><span><small>Location</small><strong>{[location.name, location.admin2, location.admin1, location.country].filter(Boolean).join(', ')}</strong></span></div>
        <div><Gauge size={15} /><span><small>Coordinates</small><strong>{coordinates}</strong></span></div>
        <div><Globe2 size={15} /><span><small>AQI source</small><strong>{providerName}</strong></span></div>
        <div><Clock3 size={15} /><span><small>Last updated{timezone ? ` · ${timezone}` : ''}</small><strong>{formatLocalTime(observedAt)}</strong></span></div>
        <div><span className={`aq-status-dot ${error ? 'is-error' : current ? 'is-live' : 'is-loading'}`} /><span><small>Data status</small><strong>{statusLabel}</strong></span></div>
      </section>

      {error && (
        <div className="aq-error-banner" role="alert">
          <AlertCircle size={16} /><span>{error}</span>
          <button type="button" onClick={refreshAirQuality}>Retry</button>
        </div>
      )}

      <section className="aq-pollutant-grid">
        <article className="aq-index-card">
          <div className="aq-card-title"><h2>Current Air Quality Index</h2><span className="aq-card-info" title="US AQI category from the selected-coordinate provider response"><Info size={13} /></span></div>
          {loading && !current ? (
            <div className="aq-index-loading"><LoaderCircle size={22} className="refresh-spinning" /><span>Loading current AQI…</span></div>
          ) : currentAqi !== null ? (
            <>
              <div className="aq-gauge" style={{ '--aq-gauge-color': category.color, '--aq-gauge-angle': `${Math.min(500, Math.max(0, currentAqi)) / 500 * 180}deg` }}>
                <div className="aq-gauge-track" />
                <strong>{Math.round(currentAqi)}</strong>
                <span className="aq-gauge-category">{category.label}</span>
              </div>
              <p className="aq-index-caption">
                {isNumber(current?.european_aqi) ? `European AQI ${Math.round(current.european_aqi)} · ` : ''}
                {current?.time ? `Provider time · ${formatLocalTime(current.time)}` : 'Current provider estimate'}
              </p>
            </>
          ) : <div className="aq-index-loading">Current AQI is unavailable.</div>}
        </article>

        {pollutantCards.map(pollutant => (
          <article className="aq-pollutant-card" key={pollutant.key}>
            <div className="aq-pollutant-label">
              <span style={{ '--aq-pollutant-color': pollutant.color }}><Wind size={14} /></span>
              <strong>{pollutant.label}</strong>
              <small>{pollutant.unit}</small>
            </div>
            <strong className="aq-pollutant-value">
              {pollutant.value === null
                ? '—'
                : `${pollutant.isIndex ? Math.round(pollutant.value) : pollutant.value.toFixed(1)}`}
            </strong>
            <span className="aq-pollutant-subtitle">{pollutant.value === null ? 'Not returned' : 'Provider estimate'}</span>
            <MiniTrend points={hourlyPoints} field={pollutant.key} color={pollutant.color} />
          </article>
        ))}
      </section>

      <section className="aq-main-grid">
        <article className="aq-dashboard-card aq-trend-card">
          <div className="aq-card-title">
            <h2><Activity size={15} /> AQI Outlook · Next 24 Hours</h2>
            <div className="aq-period-tabs">
              <button type="button" className="active" aria-current="true">24H</button>
              <button type="button" disabled title="The configured endpoint does not provide seven-day AQI history">7D</button>
              <button type="button" disabled title="No historical air-quality endpoint is configured">30D</button>
            </div>
          </div>
          {loading && hourlyPoints.length === 0 ? (
            <div className="aq-chart-state"><LoaderCircle size={18} className="refresh-spinning" /> Loading provider AQI outlook…</div>
          ) : chartPoints.some(point => isNumber(point.aqi)) ? (
            <div className="aq-trend-chart" role="img" aria-label="Provider hourly US AQI outlook for the next 24 hours">
              <ResponsiveContainer width="100%" height={208}>
                <LineChart data={chartPoints} margin={{ top: 10, right: 12, bottom: 4, left: -12 }}>
                  <CartesianGrid stroke="var(--border, #e5edef)" strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="time" tickFormatter={value => formatLocalTime(value).replace(/^.+ · /, '')} tickLine={false} axisLine={false} minTickGap={20} tick={{ fontSize: 9, fill: 'var(--muted, #71838b)' }} />
                  <YAxis domain={[0, 500]} tickLine={false} axisLine={false} tick={{ fontSize: 9, fill: 'var(--muted, #71838b)' }} />
                  <Tooltip labelFormatter={value => formatLocalTime(value)} formatter={value => [isNumber(value) ? `${Math.round(value)} US AQI` : 'Unavailable', 'Provider outlook']} />
                  <Line type="monotone" dataKey="aqi" name="US AQI" stroke="#36aa68" strokeWidth={2} dot={{ r: 2 }} connectNulls={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="aq-chart-state">{error || 'The provider did not return an hourly US AQI outlook.'}</div>
          )}
          <p className="aq-panel-note">This is a provider forecast, not an observed historical trend. 7-day/30-day history is not available from the configured endpoint.</p>
        </article>

        <article className="aq-dashboard-card aq-map-card">
          <div className="aq-card-title">
            <h2><MapPin size={15} /> Air Quality Map</h2>
            <span className="aq-map-badge">Provider grid estimates</span>
          </div>
          <div className="aq-map-wrap">
            <MapContainer
              key={`${latitude}:${longitude}`}
              center={[Number(latitude), Number(longitude)]}
              zoom={9}
              minZoom={4}
              maxZoom={17}
              scrollWheelZoom
              className="aq-leaflet-map"
            >
              <MapSizeObserver />
              <TileLayer
                attribution='&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a> contributors'
                url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
                maxZoom={19}
              />
              {nearbyPoints.map(point => (
                <CircleMarker
                  key={`${point.name}-${point.latitude}-${point.longitude}`}
                  center={[point.latitude, point.longitude]}
                  radius={point.name === 'Selected location' ? 10 : 7}
                  pathOptions={{
                    color: '#fff',
                    weight: 2,
                    fillColor: point.category?.color || '#8492a6',
                    fillOpacity: 0.92,
                  }}
                >
                  <Popup>
                    <strong>{point.name}</strong>
                    <p>US AQI: {isNumber(point.aqi) ? Math.round(point.aqi) : 'Unavailable'}</p>
                    <p>Category: {point.category?.label || 'Unavailable'}</p>
                    <p>Coordinates: {Number(point.latitude).toFixed(4)}, {Number(point.longitude).toFixed(4)}</p>
                    {point.time && <p>Provider time: {formatLocalTime(point.time)}</p>}
                  </Popup>
                </CircleMarker>
              ))}
            </MapContainer>
            {loading && <div className="aq-map-loading"><LoaderCircle size={17} className="refresh-spinning" /> Loading nearby data…</div>}
          </div>
          <div className="aq-map-legend">
            {[['Good', '#22a66a'], ['Moderate', '#d6a916'], ['Unhealthy', '#e94c36'], ['Very unhealthy+', '#9b4fc0']].map(([label, color]) => (
              <span key={label}><i style={{ background: color }} />{label}</span>
            ))}
          </div>
          <p className="aq-panel-note">
            {!loading && snapshot.nearbyFailures
              ? `${nearbyPoints.length} provider points loaded; ${snapshot.nearbyFailures} nearby requests failed.`
              : `${Math.max(0, nearbyPoints.length - 1)} nearby points loaded.`}
            {' '}Points are coordinate-based provider estimates, not named neighborhoods or monitoring stations.
          </p>
        </article>

        <article className="aq-dashboard-card aq-breakdown-card">
          <div className="aq-card-title"><h2><Gauge size={15} /> Pollutant Breakdown</h2><span className="aq-map-badge">Reported concentrations</span></div>
          <div className="aq-breakdown-list">
            {POLLUTANTS.map(pollutant => {
              const value = current?.[pollutant.key]
              const hourlyValues = hourlyPoints.map(point => point[pollutant.key]).filter(isNumber)
              const maximum = hourlyValues.length ? Math.max(...hourlyValues) : null
              const scale = isNumber(value) && maximum > 0 ? Math.min(100, Number(value) / maximum * 100) : 0
              return (
                <div className="aq-breakdown-row" key={pollutant.key}>
                  <div><span><i style={{ background: pollutant.color }} />{pollutant.label}</span><strong>{isNumber(value) ? `${value.toFixed(1)} ${pollutant.unit}` : 'Unavailable'}</strong></div>
                  <div className="aq-breakdown-track"><span style={{ width: `${scale}%`, background: pollutant.color }} /></div>
                </div>
              )
            })}
          </div>
          <p className="aq-panel-note">Bars are scaled to each pollutant's own hourly outlook maximum; they do not represent health contribution or relative toxicity.</p>
        </article>
      </section>

      <section className="aq-bottom-grid">
        <article className="aq-dashboard-card aq-guidance-card">
          <div className="aq-card-title"><h2><Info size={15} /> General AQI Guidance</h2><span className="aq-map-badge">Based on current US AQI</span></div>
          <div className="aq-guidance-current">
            <span className="aq-guidance-dot" style={{ background: category.color }} />
            <div><strong>{category.label}{currentAqi !== null ? ` · ${Math.round(currentAqi)}` : ''}</strong><p>{recommendation}</p></div>
          </div>
          <div className="aq-guidance-foot"><Info size={13} /> General category information only; not a medical assessment or official local alert.</div>
        </article>

        <article className="aq-dashboard-card aq-comparison-card">
          <div className="aq-card-title"><h2><MapPin size={15} /> Nearby Provider Points</h2><span className="aq-map-badge">Current US AQI</span></div>
          {nearbyPoints.length > 0 ? (
            <div className="aq-nearby-list">
              {nearbyPoints.map(point => (
                <div className="aq-nearby-row" key={`${point.name}-${point.latitude}-${point.longitude}`}>
                  <MapPin size={13} />
                  <span><strong>{point.name}</strong><small>{Number(point.latitude).toFixed(3)}, {Number(point.longitude).toFixed(3)}</small></span>
                  <b style={{ color: point.category?.color }}>{isNumber(point.aqi) ? Math.round(point.aqi) : '—'}</b>
                  <em style={{ color: point.category?.color }}>{point.category?.label || 'Unavailable'}</em>
                </div>
              ))}
            </div>
          ) : <div className="aq-chart-state">{loading ? 'Loading nearby coordinate readings…' : 'Nearby readings are unavailable.'}</div>}
        </article>

        <article className="aq-dashboard-card aq-alerts-card">
          <div className="aq-card-title"><h2><AlertCircle size={15} /> AQI Status & Outlook</h2><span className="aq-map-badge">Provider data</span></div>
          <div className="aq-alert-list">
            <div className="aq-alert-item">
              <span className="aq-alert-icon" style={{ color: category.color, background: `${category.color}18` }}><Activity size={14} /></span>
              <span><strong>Current US AQI: {currentAqi === null ? 'Unavailable' : `${Math.round(currentAqi)} · ${category.label}`}</strong><small>{current?.time ? `Provider time ${formatLocalTime(current.time)}` : 'Current provider estimate'}</small></span>
            </div>
            <div className="aq-alert-item">
              <span className="aq-alert-icon" style={{ color: forecastCategory.color, background: `${forecastCategory.color}18` }}><Clock3 size={14} /></span>
              <span><strong>24-hour outlook peak: {forecastPeak === null ? 'Unavailable' : `${Math.round(forecastPeak)} · ${forecastCategory.label}`}</strong><small>{forecastPeakPoint ? `Provider forecast near ${formatLocalTime(forecastPeakPoint.time)}` : 'No hourly AQI outlook returned'}</small></span>
            </div>
          </div>
          {snapshot.nearbyFailures > 0 && !loading && <p className="aq-panel-note">{snapshot.nearbyFailures} nearby provider point(s) could not be loaded.</p>}
        </article>
      </section>

      <aside className="aq-disclaimer">
        <Info size={15} />
        <span><strong>Air-quality values are provider model estimates for the selected coordinates.</strong><small>They are not certified monitoring-station measurements. Missing values are not estimated by this interface.</small></span>
      </aside>

      <footer className="aq-dashboard-footer">
        <span><Globe2 size={15} /><small>Data provider<strong>{providerName}</strong></small></span>
        <span><RefreshCw size={15} /><small>Update frequency<strong>Every 15 minutes · manual refresh</strong></small></span>
        <span><MapPin size={15} /><small>Map coverage<strong>Selected coordinates + nearby requests</strong></small></span>
        <span><Wind size={15} /><small>Parameters<strong>{POLLUTANTS.filter(pollutant => isNumber(current?.[pollutant.key])).length} pollutants · {currentAqi === null ? 0 : 1} AQI index</strong></small></span>
        <span className={`aq-system-status ${currentAqi !== null && !error ? 'is-ready' : ''}`}>
          {loading ? <LoaderCircle size={13} className="refresh-spinning" /> : <CheckCircle2 size={13} />}
          {loading ? 'Updating data' : currentAqi !== null && !error ? 'Provider connected' : 'Data unavailable'}
        </span>
      </footer>
    </div>
  )
}
