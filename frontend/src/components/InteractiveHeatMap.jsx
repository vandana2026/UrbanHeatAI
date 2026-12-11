import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { CircleMarker, MapContainer, Popup, TileLayer, Tooltip, useMap, useMapEvents } from 'react-leaflet'
import { AlertCircle, Activity, Crosshair, Layers, LoaderCircle, MapPin, RefreshCw, Thermometer } from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip as ChartTooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { apiRequest } from '../api'
import 'leaflet/dist/leaflet.css'
import './InteractiveHeatMap.css'

const INDIA_CENTER = [22.9734, 78.6569]
const INDIA_ZOOM = 5

const SAMPLE_CITIES = [
  { name: 'Delhi', latitude: 28.6139, longitude: 77.209 },
  { name: 'Jaipur', latitude: 26.9124, longitude: 75.7873 },
  { name: 'Bhopal', latitude: 23.2599, longitude: 77.4126 },
  { name: 'Indore', latitude: 22.7196, longitude: 75.8577 },
  { name: 'Jabalpur', latitude: 23.1815, longitude: 79.9864 },
  { name: 'Mumbai', latitude: 19.076, longitude: 72.8777 },
  { name: 'Nagpur', latitude: 21.1458, longitude: 79.0882 },
  { name: 'Gwalior', latitude: 26.2183, longitude: 78.1828 },
  { name: 'Lucknow', latitude: 26.8467, longitude: 80.9462 },
  { name: 'Pune', latitude: 18.5204, longitude: 73.8567 },
  { name: 'Chennai', latitude: 13.0827, longitude: 80.2707 },
  { name: 'Kolkata', latitude: 22.5726, longitude: 88.3639 },
  { name: 'Hyderabad', latitude: 17.385, longitude: 78.4867 },
  { name: 'Ahmedabad', latitude: 23.0225, longitude: 72.5714 },
  { name: 'Satna', latitude: 24.6005, longitude: 80.8322 },
]

function getMapLocations(location) {
  const hasSelectedCoordinates = location
    && location.name !== 'India'
    && validNumber(location.latitude)
    && validNumber(location.longitude)
  const key = hasSelectedCoordinates
    ? `${Number(location.latitude).toFixed(5)},${Number(location.longitude).toFixed(5)}`
    : null
  const presetLocations = SAMPLE_CITIES.map(city => ({
    ...city,
    isSelectedLocation: key === `${city.latitude.toFixed(5)},${city.longitude.toFixed(5)}`,
  }))
  if (!hasSelectedCoordinates || presetLocations.some(city => city.isSelectedLocation)) {
    return presetLocations
  }
  return [...presetLocations, { ...location, isSelectedLocation: true }]
}

function validNumber(value) {
  return value !== null && value !== undefined && value !== '' && Number.isFinite(Number(value))
}

function displayNumber(value, suffix = '') {
  return validNumber(value) ? `${Number(value).toFixed(1)}${suffix}` : '—'
}

function getRisk(apparentTemperature) {
  if (!validNumber(apparentTemperature)) return { label: 'UNAVAILABLE', color: '#8795a5' }
  if (Number(apparentTemperature) >= 38) return { label: 'EXTREME', color: riskColor('EXTREME') }
  if (Number(apparentTemperature) >= 35) return { label: 'HIGH', color: riskColor('HIGH') }
  if (Number(apparentTemperature) >= 32) return { label: 'MODERATE', color: riskColor('MODERATE') }
  return { label: 'LOW', color: riskColor('LOW') }
}

function MapViewport({ location, viewVersion }) {
  const map = useMap()
  const firstRender = useRef(true)

  useEffect(() => {
    // Initial render stays at India overview. Fly only after a user selection.
    if (firstRender.current) {
      firstRender.current = false
      return
    }
    if (location && validNumber(location.latitude) && validNumber(location.longitude)) {
      const isIndiaView = location.name === 'India'
      map.flyTo(
        [Number(location.latitude), Number(location.longitude)],
        isIndiaView ? INDIA_ZOOM : 11,
        { animate: true, duration: 0.7 },
      )
    }
  }, [location, viewVersion, map])

  return null
}

function MapInteractionHandler({ onMapClick }) {
  useMapEvents({
    click(event) {
      onMapClick({ name: 'Selected map location', latitude: event.latlng.lat, longitude: event.latlng.lng })
    },
  })
  return null
}

function riskColor(label) {
  return ({
    LOW: '#21a36a',
    MODERATE: '#e6b21e',
    HIGH: '#f17b24',
    EXTREME: '#df3f35',
  })[String(label).toUpperCase()] || '#8795a5'
}

function formatObservation(value) {
  if (!value) return 'Unavailable'
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? value
    : new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium', timeStyle: 'short' }).format(date)
}

function getPointColor(point, mode) {
  if (mode === 'risk') return point.risk.color
  if (mode === 'humidity') {
    if (!validNumber(point.humidity)) return '#8795a5'
    if (point.humidity >= 75) return '#df3f35'
    if (point.humidity >= 60) return '#f17b24'
    if (point.humidity >= 40) return '#e6b21e'
    return '#21a36a'
  }
  if (mode === 'temperature') {
    if (!validNumber(point.temperature)) return '#8795a5'
    if (point.temperature >= 38) return '#df3f35'
    if (point.temperature >= 35) return '#f17b24'
    if (point.temperature >= 32) return '#e6b21e'
    return '#21a36a'
  }
  if (!validNumber(point.apparentTemperature)) return '#8795a5'
  if (point.apparentTemperature >= 38) return '#df3f35'
  if (point.apparentTemperature >= 35) return '#f17b24'
  if (point.apparentTemperature >= 32) return '#e6b21e'
  return '#21a36a'
}

export default function InteractiveHeatMap({ selectedLocation, onSelectLocation }) {
  const [query, setQuery] = useState('')
  const [suggestions, setSuggestions] = useState([])
  const [searching, setSearching] = useState(false)
  const [searchError, setSearchError] = useState('')
  const [points, setPoints] = useState([])
  const [mapLoading, setMapLoading] = useState(true)
  const [mapError, setMapError] = useState('')
  const [selectedWeather, setSelectedWeather] = useState(null)
  const [selectedLoading, setSelectedLoading] = useState(false)
  const [viewVersion, setViewVersion] = useState(0)
  const [forecastState, setForecastState] = useState(null)
  const [mapMode, setMapMode] = useState('apparentTemperature')
  const [markerOpacity, setMarkerOpacity] = useState(85)
  const [showCityLabels, setShowCityLabels] = useState(true)

  function updateQuery(event) {
    const nextQuery = event.target.value
    setQuery(nextQuery)
    if (nextQuery.trim().length < 2) {
      setSuggestions([])
      setSearchError('')
      setSearching(false)
    }
  }

  const currentLocation = useMemo(() => {
    if (selectedLocation && validNumber(selectedLocation.latitude) && validNumber(selectedLocation.longitude)) {
      return { ...selectedLocation, latitude: Number(selectedLocation.latitude), longitude: Number(selectedLocation.longitude) }
    }
    return { name: 'India', latitude: INDIA_CENTER[0], longitude: INDIA_CENTER[1] }
  }, [selectedLocation])
  const forecastKey = `${currentLocation.latitude},${currentLocation.longitude}`
  const forecastForLocation = forecastState?.key === forecastKey ? forecastState : null
  const forecast = forecastForLocation?.forecast || null
  const forecastError = forecastForLocation?.error || ''
  const forecastLoading = !forecastForLocation || forecastForLocation.loading

  const fetchPointWeather = useCallback(async (location, signal) => {
    const params = new URLSearchParams({
      latitude: String(location.latitude),
      longitude: String(location.longitude),
    })
    const result = await apiRequest(`/api/v1/weather/current?${params.toString()}`, { signal })
    const current = result?.data?.current
    const resolved = result?.data?.location
    if (!current || (!validNumber(current.temperature_c) && !validNumber(current.apparent_temperature_c))) {
      throw new Error('The provider returned neither a valid air temperature nor apparent temperature.')
    }

    const temperature = validNumber(current.temperature_c) ? Number(current.temperature_c) : null
    const feelsLike = validNumber(current.apparent_temperature_c) ? Number(current.apparent_temperature_c) : null
    const humidity = validNumber(current.relative_humidity_percent) ? Number(current.relative_humidity_percent) : null
    return {
      ...location,
      latitude: Number(resolved?.latitude ?? location.latitude),
      longitude: Number(resolved?.longitude ?? location.longitude),
      temperature,
      apparentTemperature: feelsLike,
      feelsLike,
      humidity,
      windSpeed: validNumber(current.wind_speed_kmh) ? Number(current.wind_speed_kmh) : null,
      precipitation: validNumber(current.precipitation_mm) ? Number(current.precipitation_mm) : null,
      observationTime: current.time || null,
      risk: getRisk(feelsLike),
      provider: result?.provider || 'Weather API',
    }
  }, [])

  const loadMapWeather = useCallback(async (signal) => {
    const mapLocations = getMapLocations(currentLocation)
    try {
      const results = await Promise.allSettled(mapLocations.map(city => fetchPointWeather(city, signal)))
      const successful = results.filter(item => item.status === 'fulfilled').map(item => item.value)
      if (signal?.aborted) return
      if (successful.length === 0) {
        const failure = results.find(item => item.status === 'rejected')
        throw new Error(failure?.reason?.message || 'No live weather data returned. Check the backend and internet connection.')
      }
      const pointsByWeatherGrid = new Map()
      for (const point of successful) {
        const key = `${point.latitude.toFixed(5)},${point.longitude.toFixed(5)}`
        const existing = pointsByWeatherGrid.get(key)
        if (!existing || (point.isSelectedLocation && !existing.isSelectedLocation)) {
          pointsByWeatherGrid.set(key, point)
        }
      }
      const uniquePoints = [...pointsByWeatherGrid.values()]
      const heatmap = await apiRequest('/api/v1/heatmap', {
        method: 'POST',
        body: JSON.stringify(uniquePoints.map(point => ({
          latitude: point.latitude,
          longitude: point.longitude,
          temperature_c: point.temperature,
          humidity_percent: point.humidity,
          apparent_temperature_c: point.apparentTemperature,
        }))),
        signal,
      })
      if (signal?.aborted) return
      const analyzedPoints = uniquePoints.map((point, index) => {
        const heat = heatmap.locations?.[index]
        return {
          ...point,
          apparentTemperature: validNumber(heat?.apparent_temperature_c)
            ? Number(heat.apparent_temperature_c)
            : point.apparentTemperature,
          heatIndex: validNumber(heat?.heat_index_c) ? Number(heat.heat_index_c) : null,
          heatIndexUnavailableReason: heat?.heat_index_unavailable_reason || '',
          risk: heat?.risk_basis === 'provider_apparent_temperature' && heat?.risk_level
            ? {
                label: heat.risk_level,
                color: riskColor(heat.risk_level),
              }
            : getRisk(point.apparentTemperature),
        }
      })
      setPoints(analyzedPoints)
      if (successful.length < mapLocations.length) {
        setMapError(`${successful.length} of ${mapLocations.length} locations returned live weather; some are unavailable.`)
      } else {
        setMapError('')
      }
    } catch (error) {
      if (error.name !== 'AbortError' && !signal?.aborted) {
        setMapError(error.message || 'Map weather could not be loaded.')
      }
    } finally {
      if (!signal?.aborted) setMapLoading(false)
    }
  }, [currentLocation, fetchPointWeather])

  useEffect(() => {
    const controller = new AbortController()
    const key = `${currentLocation.latitude},${currentLocation.longitude}`
    const params = new URLSearchParams({
      latitude: String(currentLocation.latitude),
      longitude: String(currentLocation.longitude),
      hours: '24',
    })
    apiRequest(`/api/v1/forecast?${params.toString()}`, { signal: controller.signal })
      .then(result => {
        if (!controller.signal.aborted) setForecastState({ key, forecast: result, error: '', loading: false })
      })
      .catch(error => {
        if (error.name !== 'AbortError' && !controller.signal.aborted) {
          setForecastState({ key, forecast: null, error: error.message || 'Forecast provider request failed.', loading: false })
        }
      })
    return () => controller.abort()
  }, [currentLocation.latitude, currentLocation.longitude, viewVersion])

  useEffect(() => {
    const controller = new AbortController()
    const request = window.setTimeout(() => {
      loadMapWeather(controller.signal)
    }, 0)
    return () => {
      window.clearTimeout(request)
      controller.abort()
    }
  }, [loadMapWeather])

  useEffect(() => {
    const controller = new AbortController()
    const timer = setTimeout(async () => {
      const term = query.trim()
      if (term.length < 2) return
      setSearching(true)
      setSearchError('')
      try {
        const params = new URLSearchParams({ name: term })
        const payload = await apiRequest(`/api/v1/geocoding/search?${params.toString()}`, { signal: controller.signal })
        const rawResults = Array.isArray(payload) ? payload : payload?.results ?? payload?.data?.results ?? payload?.data ?? []
        const filtered = (Array.isArray(rawResults) ? rawResults : [])
          .filter(item => {
            const country = String(item.country_code ?? item.countryCode ?? '').toUpperCase()
            return (!country || country === 'IN' || country === 'IND')
              && validNumber(item.latitude)
              && validNumber(item.longitude)
          })
          .slice(0, 8)
          .map(item => ({
            ...item,
            name: item.name || item.city || 'Unknown location',
            latitude: Number(item.latitude),
            longitude: Number(item.longitude),
            admin1: item.admin1 || item.state || '',
            admin2: item.admin2 || '',
            admin3: item.admin3 || '',
            country: item.country || 'India',
            country_code: item.country_code || item.countryCode || 'IN',
            feature_code: item.feature_code || '',
            identifier: item.identifier ?? item.id ?? null,
            population: validNumber(item.population) ? Number(item.population) : null,
            elevation: validNumber(item.elevation) ? Number(item.elevation) : null,
            timezone: item.timezone || '',
          }))
        setSuggestions(filtered)
        if (filtered.length === 0) setSearchError('No matching location was found in the available catalogs. Try a nearby town or shorter place name; no coordinates were guessed.')
      } catch (error) {
        if (error.name !== 'AbortError') setSearchError('Location search failed. Check that the backend is running.')
      } finally {
        if (!controller.signal.aborted) setSearching(false)
      }
    }, 400)
    return () => { clearTimeout(timer); controller.abort() }
  }, [query])

  useEffect(() => {
    const controller = new AbortController()
    async function loadSelectedWeather() {
      setSelectedLoading(true)
      setSelectedWeather(null)
      try {
        const point = await fetchPointWeather(currentLocation, controller.signal)
        let heatIndex = null
        let heatIndexUnavailableReason = !validNumber(point.temperature)
          ? 'Air temperature is unavailable.'
          : !validNumber(point.humidity)
            ? 'Relative humidity is unavailable.'
            : ''
        if (validNumber(point.temperature) && validNumber(point.humidity)) {
          const params = new URLSearchParams({
            temperature_c: String(point.temperature),
            humidity_percent: String(point.humidity),
          })
          const heat = await apiRequest(`/api/v1/heat-index?${params.toString()}`, { signal: controller.signal })
          heatIndex = validNumber(heat.heat_index_c) ? Number(heat.heat_index_c) : null
          heatIndexUnavailableReason = heatIndex === null
            ? 'Conditions are below the valid operating range for the Heat Index calculation.'
            : ''
        }
        setSelectedWeather({
          ...point,
          heatIndex,
          heatIndexUnavailableReason,
        })
      } catch (error) {
        if (error.name !== 'AbortError') {
          setSelectedWeather(null)
          setMapError(error.message || 'Selected location analysis failed.')
        }
      } finally {
        if (!controller.signal.aborted) setSelectedLoading(false)
      }
    }
    loadSelectedWeather()
    return () => controller.abort()
  }, [currentLocation, fetchPointWeather])

  function chooseLocation(location) {
    const chosen = {
      name: location.name || 'Selected map location',
      admin1: location.admin1 || '',
      admin2: location.admin2 || '',
      admin3: location.admin3 || '',
      place_type: location.place_type || '',
      alternate_names: Array.isArray(location.alternate_names) ? location.alternate_names : [],
      source: location.source || '',
      country: location.country || 'India',
      country_code: location.country_code || 'IN',
      feature_code: location.feature_code || '',
      identifier: location.identifier ?? null,
      population: location.population ?? null,
      elevation: location.elevation ?? null,
      timezone: location.timezone || '',
      latitude: Number(location.latitude),
      longitude: Number(location.longitude),
    }
    setQuery('')
    setSuggestions([])
    setSearchError('')
    setViewVersion(version => version + 1)
    onSelectLocation(chosen)
  }

  function returnToIndia() {
    setQuery('')
    setSuggestions([])
    setSearchError('')
    setViewVersion(version => version + 1)
    onSelectLocation({ name: 'India', latitude: INDIA_CENTER[0], longitude: INDIA_CENTER[1] })
  }

  const apparentTemperatureValues = points.map(point => point.apparentTemperature).filter(validNumber)
  const sortedByApparentTemperature = [...points]
    .filter(point => validNumber(point.apparentTemperature))
    .sort((a, b) => b.apparentTemperature - a.apparentTemperature)
  const highRiskPoints = points.filter(point => ['HIGH', 'EXTREME'].includes(point.risk.label.toUpperCase()))
  const classifiedRiskPoints = points.filter(point => point.risk.label.toUpperCase() !== 'UNAVAILABLE')
  const providerName = [...new Set(points.map(point => point.provider).filter(Boolean))]
    .map(name => name.replace(/_/g, ' ').replace(/(^\w|\s\w)/g, letter => letter.toUpperCase()))
    .join(', ') || 'Weather provider'
  const lastObservation = selectedWeather?.observationTime || points.find(point => point.observationTime)?.observationTime
  const forecastChartData = (Array.isArray(forecast?.points) ? forecast.points : [])
    .map(point => {
      const timestamp = point.time || point.timestamp
      const date = timestamp ? new Date(timestamp) : null
      return {
        time: date && !Number.isNaN(date.getTime())
          ? new Intl.DateTimeFormat('en-IN', { hour: 'numeric', timeZone: forecast?.timezone || undefined }).format(date)
          : '—',
        temperature: validNumber(point.temperature_c) ? Number(point.temperature_c) : null,
        feelsLike: validNumber(point.apparent_temperature_c) ? Number(point.apparent_temperature_c) : null,
      }
    })
    .filter(point => point.temperature !== null || point.feelsLike !== null)
    .slice(0, 24)
  const cityTemperatureData = [...points]
    .filter(point => validNumber(point.temperature))
    .sort((a, b) => b.temperature - a.temperature)
    .slice(0, 6)
    .map(point => ({ name: point.name, temperature: point.temperature, risk: point.risk.label }))
  const apparentTemperatureAverage = apparentTemperatureValues.length
    ? apparentTemperatureValues.reduce((sum, value) => sum + value, 0) / apparentTemperatureValues.length
    : null
  const rangeLabel = mapMode === 'risk'
    ? 'Project risk levels · apparent temperature'
    : mapMode === 'temperature'
      ? 'Temperature (°C)'
      : mapMode === 'humidity'
        ? 'Humidity (%)'
        : 'Feels Like / Apparent Temperature (°C)'
  const mapLegend = mapMode === 'humidity'
    ? [['0–39', '', '#21a36a'], ['40–59', '', '#e6b21e'], ['60–74', '', '#f17b24'], ['75–100', '', '#df3f35'], ['—', 'Unavailable', '#8795a5']]
    : mapMode === 'risk'
      ? [['< 32°C', 'Low', '#21a36a'], ['32–35°C', 'Moderate', '#e6b21e'], ['35–38°C', 'High', '#f17b24'], ['≥ 38°C', 'Extreme', '#df3f35'], ['—', 'Unavailable', '#8795a5']]
      : mapMode === 'temperature'
        ? [['< 32°C', '', '#21a36a'], ['32–35°C', '', '#e6b21e'], ['35–38°C', '', '#f17b24'], ['≥ 38°C', '', '#df3f35'], ['—', 'Unavailable', '#8795a5']]
        : [['< 32°C', 'Low', '#21a36a'], ['32–35°C', 'Moderate', '#e6b21e'], ['35–38°C', 'High', '#f17b24'], ['≥ 38°C', 'Extreme', '#df3f35'], ['—', 'Unavailable', '#8795a5']]
  const legendTitle = mapMode === 'risk' ? 'Project risk · apparent temperature' : rangeLabel
  const activeLocationName = [currentLocation.name, currentLocation.admin1].filter(Boolean).join(', ')

  return (
    <section className="interactive-heat-map heat-map-dashboard">
      <header className="heat-map-page-heading">
        <div>
          <h1>Heat Map <span /></h1>
          <p>Visualize live heat intensity and risk levels across your selected region.</p>
        </div>
        <button type="button" className="heat-map-refresh" onClick={() => {
          setMapError('')
          setMapLoading(true)
          loadMapWeather()
        }} disabled={mapLoading}>
          {mapLoading ? <LoaderCircle size={14} className="heat-map-spin" /> : <RefreshCw size={14} />}
          Refresh Map Data
        </button>
      </header>

      <div className="heat-map-filter-bar">
        <label className="heat-map-filter-region">
          <MapPin size={14} />
          <span><small>Select Region</small>
            <input
              value={query}
              onChange={updateQuery}
              placeholder={activeLocationName || 'Search region'}
              aria-label="Search map region"
              autoComplete="off"
            />
          </span>
          {searching && <LoaderCircle size={13} className="heat-map-spin" />}
          {suggestions.length > 0 && (
            <div className="heat-map-suggestions">
              {suggestions.map((item, index) => (
                <button type="button" key={`${item.name}-${item.latitude}-${item.longitude}-${index}`} onClick={() => chooseLocation(item)}>
                  <MapPin size={14} />
                  <span><strong>{item.name}</strong><small>{[item.place_type, item.admin3, item.admin2, item.admin1, item.country || 'India'].filter(Boolean).join(' · ')}</small></span>
                </button>
              ))}
            </div>
          )}
        </label>
        <label><Layers size={14} /><span><small>Map Type</small>
          <select value={mapMode} onChange={event => setMapMode(event.target.value)}>
            <option value="apparentTemperature">Feels Like / Apparent Temperature</option>
            <option value="temperature">Temperature</option>
            <option value="humidity">Humidity</option>
            <option value="risk">Risk Level</option>
          </select>
        </span></label>
        <div><Activity size={14} /><span><small>Time Layer</small><strong>Current provider estimates</strong></span></div>
        <div><RefreshCw size={14} /><span><small>Date &amp; Time</small><strong>{formatObservation(lastObservation)}</strong></span></div>
        <div><Layers size={14} /><span><small>Data Source</small><strong>{providerName}</strong></span></div>
      </div>

      {(searchError || mapError) && (
        <div className="heat-map-notice" role="status">
          <AlertCircle size={14} />
          {searchError || mapError}
          <button type="button" onClick={() => {
            setMapError('')
            setMapLoading(true)
            loadMapWeather()
          }}>Retry</button>
        </div>
      )}

      <section className="heat-map-metrics" aria-label="Live heat map summary">
        <MetricCard title="Avg. Apparent Temp" value={apparentTemperatureAverage === null ? 'Unavailable' : `${apparentTemperatureAverage.toFixed(1)}°C`} detail={`Provider feels-like value · ${apparentTemperatureValues.length}/${points.length} valid`} color="red" icon={<Thermometer size={17} />} />
        <MetricCard title="Max. Apparent Temp" value={apparentTemperatureValues.length ? `${Math.max(...apparentTemperatureValues).toFixed(1)}°C` : 'Unavailable'} detail={`${apparentTemperatureValues.length} valid provider estimates`} color="red" icon={<Thermometer size={17} />} />
        <MetricCard title="Min. Apparent Temp" value={apparentTemperatureValues.length ? `${Math.min(...apparentTemperatureValues).toFixed(1)}°C` : 'Unavailable'} detail={`${apparentTemperatureValues.length} valid provider estimates`} color="orange" icon={<Thermometer size={17} />} />
        <MetricCard title="High-Risk Locations" value={classifiedRiskPoints.length ? `${highRiskPoints.length} / ${classifiedRiskPoints.length}` : 'Unavailable'} detail="Project risk based on provider apparent temperature" color="purple" icon={<Activity size={17} />} />
        <MetricCard title="Live Locations" value={String(points.length)} detail="Preset cities plus the selected location when distinct" color="green" icon={<MapPin size={17} />} />
        <MetricCard title="Selected Apparent Temp" value={validNumber(selectedWeather?.apparentTemperature) ? `${selectedWeather.apparentTemperature.toFixed(1)}°C` : 'Unavailable'} detail={selectedWeather?.name || 'Provider feels-like value'} color="blue" icon={<Thermometer size={17} />} />
      </section>

      <section className="heat-map-workspace">
        <div className="heat-map-canvas">
          <div className="heat-map-layer-tabs" role="group" aria-label="Map display">
            {[
              ['apparentTemperature', 'Feels Like'],
              ['temperature', 'Temperature'],
              ['humidity', 'Humidity'],
              ['risk', 'Risk Level'],
            ].map(([value, label]) => (
              <button type="button" key={value} className={mapMode === value ? 'is-active' : ''} onClick={() => setMapMode(value)}>{label}</button>
            ))}
          </div>
          {mapLoading && <div className="heat-map-map-loading"><LoaderCircle size={15} className="heat-map-spin" />Loading provider estimates</div>}
          <MapContainer center={INDIA_CENTER} zoom={INDIA_ZOOM} minZoom={4} maxZoom={18} scrollWheelZoom zoomControl dragging doubleClickZoom touchZoom boxZoom keyboard className="heat-map-leaflet">
            <TileLayer
              attribution='&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a> contributors'
              url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              maxZoom={19}
              updateWhenZooming={false}
              updateWhenIdle
              keepBuffer={4}
              eventHandlers={{ tileerror: () => setMapError('Map tiles could not be loaded. Check your internet connection.') }}
            />
            <MapViewport location={currentLocation} viewVersion={viewVersion} />
            <MapInteractionHandler onMapClick={chooseLocation} />
            {points.map(point => (
              <CircleMarker
                key={`${point.name}-${point.latitude}-${point.longitude}`}
                center={[point.latitude, point.longitude]}
                  radius={point.isSelectedLocation ? 10 : 7}
                  pathOptions={{ color: point.isSelectedLocation ? '#1459d9' : '#ffffff', weight: point.isSelectedLocation ? 3 : 2, fillColor: getPointColor(point, mapMode), fillOpacity: markerOpacity / 100 }}
              >
                {showCityLabels && <Tooltip permanent direction="top" offset={[0, -6]}>{point.name}</Tooltip>}
                <Popup>
                  <div className="heat-map-popup">
                    <strong>{point.name}</strong>
                    <p>Feels Like / Apparent Temperature: {displayNumber(point.apparentTemperature, ' °C')}</p>
                    <p>Air temperature: {displayNumber(point.temperature, ' °C')}</p>
                    <p>Humidity: {displayNumber(point.humidity, '%')}</p>
                    <p>Project risk (apparent temperature): {point.risk.label}</p>
                    <p>Heat Index (Rothfusz): {displayNumber(point.heatIndex, ' °C')}</p>
                    {point.heatIndexUnavailableReason && <p>{point.heatIndexUnavailableReason}</p>}
                    <p className="heat-map-popup-time">Provider time: {point.observationTime || 'Unavailable'}</p>
                    <button type="button" onClick={() => chooseLocation(point)}>View this location</button>
                  </div>
                </Popup>
              </CircleMarker>
            ))}
            {selectedWeather && !points.some(point => point.latitude === selectedWeather.latitude && point.longitude === selectedWeather.longitude) && (
              <CircleMarker center={[selectedWeather.latitude, selectedWeather.longitude]} radius={10} pathOptions={{ color: '#1459d9', weight: 3, fillColor: getPointColor(selectedWeather, mapMode), fillOpacity: markerOpacity / 100 }}>
                {showCityLabels && <Tooltip permanent direction="top" offset={[0, -6]}>{selectedWeather.name}</Tooltip>}
                <Popup><div className="heat-map-popup">
                  <strong>{selectedWeather.name}</strong>
                  <p>Feels Like / Apparent Temperature: {displayNumber(selectedWeather.apparentTemperature, ' °C')}</p>
                  <p>Air temperature: {displayNumber(selectedWeather.temperature, ' °C')}</p>
                  <p>Humidity: {displayNumber(selectedWeather.humidity, '%')}</p>
                  <p>Project risk (apparent temperature): {selectedWeather.risk.label}</p>
                  <p>Heat Index (Rothfusz): {displayNumber(selectedWeather.heatIndex, ' °C')}</p>
                  {selectedWeather.heatIndexUnavailableReason && <p>{selectedWeather.heatIndexUnavailableReason}</p>}
                </div></Popup>
              </CircleMarker>
            )}
          </MapContainer>
          <div className="heat-map-map-legend">
            <strong>{legendTitle}</strong>
            {mapLegend.map(([range, label, color]) => <span key={`${range}-${label}`}><i style={{ background: color }} />{range && label ? `${range} · ${label}` : range || label}</span>)}
          </div>
        </div>

        <aside className="heat-map-controls">
          <h2>Map Controls</h2>
          <label className="heat-map-range-control"><span>Marker opacity</span><strong>{markerOpacity}%</strong>
            <input type="range" min="25" max="100" step="5" value={markerOpacity} onChange={event => setMarkerOpacity(Number(event.target.value))} />
            <small>25% <span>100%</span></small>
          </label>
          <label className="heat-map-checkbox"><input type="checkbox" checked={showCityLabels} onChange={event => setShowCityLabels(event.target.checked)} /> City labels</label>
          <div className="heat-map-control-current">
            <small>Selected region</small>
            <strong>{activeLocationName}</strong>
            <span>{currentLocation.latitude.toFixed(4)}°, {currentLocation.longitude.toFixed(4)}°</span>
            {selectedLoading
              ? <small className="heat-map-inline-loading"><LoaderCircle size={12} className="heat-map-spin" /> Updating location</small>
              : selectedWeather
                ? <span className="heat-map-selected-risk" style={{ color: selectedWeather.risk.color }}>
                    {selectedWeather.risk.label} · {displayNumber(selectedWeather.apparentTemperature, '°C apparent temperature')}
                  </span>
                : <span>Current weather unavailable</span>}
          </div>
          <button type="button" className="heat-map-current-location" onClick={returnToIndia}><Crosshair size={13} /> India overview</button>
        </aside>

        <aside className="heat-map-insights-side">
          <section className="heat-map-side-panel">
            <h2>{mapMode === 'risk' ? 'Project Risk Levels' : `${mapMode === 'humidity' ? 'Humidity' : mapMode === 'temperature' ? 'Air Temperature' : 'Apparent Temperature'} Legend`}</h2>
            {mapLegend.map(([range, label, color]) => <div className="heat-map-legend-row" key={`${range}-${label}`}><i style={{ background: color }} /><strong>{range || '—'}</strong><span>{label}</span></div>)}
            <small>{mapMode === 'humidity' ? 'Display bands only; humidity is not a heat-risk score.' : mapMode === 'temperature' ? 'Air-temperature display bands only; project risk uses provider apparent temperature.' : 'Risk bands use provider apparent temperature. Missing values are not estimated.'}</small>
          </section>
          <section className="heat-map-side-panel heat-map-hotspots">
            <h2>Hotspots <small>Top {Math.min(5, sortedByApparentTemperature.length)}</small></h2>
            {sortedByApparentTemperature.length ? sortedByApparentTemperature.slice(0, 5).map((point, index) => (
              <button type="button" key={point.name} onClick={() => chooseLocation(point)}>
                <i style={{ background: point.risk.color }}>{index + 1}</i>
                <strong>{point.name}</strong>
                <span>{displayNumber(point.apparentTemperature, '°C')}</span>
              </button>
            )) : <p>{mapLoading ? 'Loading live locations…' : 'Hotspots unavailable.'}</p>}
          </section>
        </aside>
      </section>

      <section className="heat-map-chart-grid">
        <article className="heat-map-chart-panel">
          <div className="heat-map-panel-heading"><h2><Activity size={14} /> Temperature Trend</h2><span>Provider forecast · next 24h</span></div>
          <div className="heat-map-plot-legend"><span><i className="line-temperature" /> Air temperature</span><span><i className="line-feels-like" /> Feels Like / Apparent Temperature</span></div>
          {forecastLoading && forecastChartData.length === 0
            ? <div className="heat-map-chart-state"><LoaderCircle size={16} className="heat-map-spin" /> Loading forecast…</div>
            : forecastChartData.length > 0
              ? <div className="heat-map-chart"><ResponsiveContainer width="100%" height="100%">
                <LineChart data={forecastChartData} margin={{ top: 8, right: 8, bottom: 0, left: -22 }}>
                  <CartesianGrid stroke="#e8edf2" strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="time" tickLine={false} axisLine={false} minTickGap={20} />
                  <YAxis unit="°" tickLine={false} axisLine={false} />
                  <ChartTooltip />
                  <Line type="monotone" dataKey="temperature" name="Temperature (°C)" stroke="#ed4a3c" strokeWidth={2} dot={false} connectNulls />
                  <Line type="monotone" dataKey="feelsLike" name="Feels Like / Apparent Temperature (°C)" stroke="#f1a61a" strokeWidth={1.7} dot={false} connectNulls />
                </LineChart>
              </ResponsiveContainer></div>
              : <div className="heat-map-chart-state">{forecastError ? `Forecast unavailable: ${forecastError}` : 'Provider returned no forecast points.'}</div>}
        </article>
        <article className="heat-map-chart-panel">
          <div className="heat-map-panel-heading"><h2>Live City Temperatures</h2><span>Top available estimates</span></div>
          {cityTemperatureData.length ? <div className="heat-map-chart"><ResponsiveContainer width="100%" height="100%">
            <BarChart data={cityTemperatureData} margin={{ top: 8, right: 8, bottom: 0, left: -22 }}>
              <CartesianGrid stroke="#e8edf2" strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="name" tickLine={false} axisLine={false} interval={0} tick={{ fontSize: 9 }} />
              <YAxis unit="°" tickLine={false} axisLine={false} />
              <ChartTooltip formatter={(value, name) => [`${Number(value).toFixed(1)}°C`, name]} />
              <Bar dataKey="temperature" name="Air temperature (°C)" fill="#f35a31" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer></div> : <div className="heat-map-chart-state">{mapLoading ? 'Loading live locations…' : 'No live location data.'}</div>}
        </article>
        <article className="heat-map-chart-panel heat-map-insights-panel">
          <div className="heat-map-panel-heading"><h2>Insights</h2><span>Provider estimates</span></div>
          <ul>
            <li><i className="insight-hot" />{highRiskPoints.length ? `${highRiskPoints.length} of ${points.length} available locations are classified High or Extreme.` : 'No High or Extreme locations in the currently available city estimates.'}</li>
            <li><i className="insight-sun" />{sortedByApparentTemperature[0] ? `${sortedByApparentTemperature[0].name} has the highest available apparent temperature (${displayNumber(sortedByApparentTemperature[0].apparentTemperature, '°C')}).` : 'Waiting for provider apparent-temperature estimates.'}</li>
            <li><i className="insight-water" />{selectedWeather ? `${selectedWeather.name}: ${displayNumber(selectedWeather.temperature, '°C')} air temperature and ${displayNumber(selectedWeather.humidity, '%')} relative humidity.` : 'Selected-location weather is unavailable.'}</li>
            <li><i className="insight-note" />City-level provider data only; it does not represent street sensors or population exposure.</li>
          </ul>
        </article>
      </section>

      <footer className="heat-map-footer">
        <div><Layers size={13} /><span>Model<strong>Project risk · apparent-temperature bands</strong></span></div>
        <div><MapPin size={13} /><span>Spatial coverage<strong>{points.length} live city points</strong></span></div>
        <div><RefreshCw size={13} /><span>Update<strong>Manual refresh</strong></span></div>
        <div><Activity size={13} /><span>Data status<strong>{points.length ? `${points.length} locations available` : mapLoading ? 'Loading' : 'Unavailable'}</strong></span></div>
        <small>Apparent temperature is the mapped metric; Heat Index is separate and may be unavailable outside its valid range.</small>
      </footer>

    </section>
  )
}

function MetricCard({ title, value, detail, color, icon }) {
  return (
    <article className={`heat-map-metric-card metric-${color}`}>
      <span className="heat-map-metric-icon">{icon}</span>
      <div><small>{title}</small><strong>{value}</strong><span>{detail}</span></div>
    </article>
  )
}
