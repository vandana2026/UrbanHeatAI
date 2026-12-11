import { useCallback, useEffect, useRef, useState } from 'react'
import {
  Activity,
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  Droplets,
  Info,
  LoaderCircle,
  MapPin,
  RefreshCw,
  Thermometer,
  ThermometerSnowflake,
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
import { heatService, microclimateService, weatherService } from '../services/index'
import './MicroClimateView.css'

const NEARBY_POINT_LABELS = [
  'Northwest grid point',
  'North grid point',
  'Northeast grid point',
  'West grid point',
  'Selected location',
  'East grid point',
  'Southwest grid point',
  'South grid point',
  'Southeast grid point',
]

function createNearbyPoints(location) {
  const latitudeStep = 0.05
  const centerLatitude = Number(location.latitude)
  const centerLongitude = Number(location.longitude)
  const longitudeStep = latitudeStep / Math.max(
    Math.cos((centerLatitude * Math.PI) / 180),
    0.25,
  )
  const locationName = typeof location.name === 'string' && location.name.trim()
    ? location.name.trim()
    : `${centerLatitude.toFixed(4)}°, ${centerLongitude.toFixed(4)}°`

  return NEARBY_POINT_LABELS.map((name, index) => {
    const row = Math.floor(index / 3)
    const column = index % 3
    const latitude = centerLatitude + (1 - row) * latitudeStep
    const longitude = centerLongitude + (column - 1) * longitudeStep
    return {
      name: index === 4 ? locationName : name,
      admin1: location.admin1 || '',
      admin2: location.admin2 || '',
      latitude: Math.max(-90, Math.min(90, latitude)),
      longitude: Math.max(-180, Math.min(180, longitude)),
      pointLabel: index === 4 ? 'Selected location' : name,
    }
  })
}

function finiteValue(value, digits) {
  if (value === null || value === undefined || value === '') return null
  const number = Number(value)
  return Number.isFinite(number) ? Number(number.toFixed(digits)) : null
}

function coordinateValue(value, minimum, maximum) {
  if (value === null || value === undefined || value === '') return null
  const number = Number(value)
  return Number.isFinite(number) && number >= minimum && number <= maximum
    ? number
    : null
}

export default function MicroClimateView({ selectedLocation, onSelectLocation }) {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [errorLocationKey, setErrorLocationKey] = useState(null)
  const [storedResults, setResults] = useState(null)
  const [chartMetric, setChartMetric] = useState('temperature')
  const [filter, setFilter] = useState('all')
  const requestId = useRef(0)
  const requestController = useRef(null)
  const selectedLocationKey = JSON.stringify([
    coordinateValue(selectedLocation?.latitude, -90, 90),
    coordinateValue(selectedLocation?.longitude, -180, 180),
    selectedLocation?.name || '',
    selectedLocation?.admin1 || '',
  ])
  const results = storedResults?.locationKey === selectedLocationKey ? storedResults : null
  const visibleError = errorLocationKey === selectedLocationKey ? error : ''

  const runAnalysis = useCallback(async () => {
    const currentRequestId = ++requestId.current
    requestController.current?.abort()
    const controller = new AbortController()
    requestController.current = controller
    setResults(null)
    setLoading(true)
    setError('')
    const latitude = coordinateValue(selectedLocation?.latitude, -90, 90)
    const longitude = coordinateValue(selectedLocation?.longitude, -180, 180)

    if (latitude === null || longitude === null) {
      setLoading(false)
      setError('The selected location does not contain valid coordinates.')
      setErrorLocationKey(selectedLocationKey)
      return
    }

    const nearbyPoints = createNearbyPoints({
      ...selectedLocation,
      latitude,
      longitude,
    })

    try {
      const observedCities = await Promise.all(nearbyPoints.map(async (point) => {
        try {
          const response = await weatherService.getCurrent(point, controller.signal)
          const current = response?.data?.current
          const temperature = finiteValue(current?.temperature_c, 3)
          const humidity = finiteValue(current?.relative_humidity_percent, 2)
          return {
            ...point,
            temperature_c: temperature,
            humidity_percent: humidity,
            apparent_temperature_c: finiteValue(current?.apparent_temperature_c, 1),
            wind_speed_kmh: finiteValue(current?.wind_speed_kmh, 1),
            provider: response?.provider || null,
            observationTime: current?.time || null,
            timezone: response?.data?.location?.timezone || null,
            providerLatitude: finiteValue(response?.data?.location?.latitude, 5),
            providerLongitude: finiteValue(response?.data?.location?.longitude, 5),
            status: temperature !== null && humidity !== null ? 'success' : 'partial',
            error: [
              temperature === null ? 'Temperature unavailable' : null,
              humidity === null ? 'Relative humidity unavailable' : null,
            ].filter(Boolean).join('; '),
          }
        } catch (requestError) {
          if (requestError.name === 'AbortError') throw requestError
          return {
            ...point,
            temperature_c: null,
            humidity_percent: null,
            apparent_temperature_c: null,
            wind_speed_kmh: null,
            provider: null,
            observationTime: null,
            timezone: null,
            providerLatitude: null,
            providerLongitude: null,
            status: 'unavailable',
            error: requestError.message || 'Weather provider request failed.',
          }
        }
      }))
      if (controller.signal.aborted || currentRequestId !== requestId.current) return

      const validPoints = observedCities.filter(
        (point) => point.temperature_c !== null && point.humidity_percent !== null,
      )
      if (validPoints.length === 0) {
        throw new Error(
          'The weather provider returned no usable temperature and humidity readings for nearby coordinates.',
        )
      }

      const backendResult = await microclimateService.analyze(
        validPoints.map((point) => ({
          latitude: point.latitude,
          longitude: point.longitude,
          temperature_c: point.temperature_c,
          humidity_percent: point.humidity_percent,
        })),
        controller.signal,
      )

      const backendPoints = Array.isArray(backendResult?.location_analysis)
        ? backendResult.location_analysis
        : []
      const analyzedPointsByCoordinates = new Map(
        backendPoints.map((point) => [
          `${Number(point.latitude)}:${Number(point.longitude)}`,
          point,
        ]),
      )
      const totalAnalyzed = finiteValue(backendResult?.total_locations, 0)
      if (totalAnalyzed === null
        || finiteValue(backendResult?.average_temperature_c, 2) === null
        || finiteValue(backendResult?.average_humidity_percent, 2) === null
        || backendPoints.length === 0
        || !backendResult?.hottest_location
        || !backendResult?.coolest_location) {
        throw new Error('The micro-climate API did not return usable point analysis and averages.')
      }

      const riskResults = await Promise.all(validPoints.map(async (point) => {
        try {
          const response = await heatService.getRisk(
            point.temperature_c,
            point.humidity_percent,
            point.name,
            controller.signal,
          )
          return {
            coordinates: `${point.latitude}:${point.longitude}`,
            riskLevel: response?.risk_level || null,
            error: response?.risk_level ? null : 'The heat-risk API returned no classification.',
          }
        } catch (requestError) {
          if (requestError.name === 'AbortError') throw requestError
          return {
            coordinates: `${point.latitude}:${point.longitude}`,
            riskLevel: null,
            error: requestError.message || 'Heat-risk request failed.',
          }
        }
      }))
      if (controller.signal.aborted || currentRequestId !== requestId.current) return
      const risksByCoordinates = new Map(
        riskResults.map((item) => [item.coordinates, item]),
      )
      const avgTemp = Number(backendResult.average_temperature_c)
      const avgHum = Number(backendResult.average_humidity_percent)
      const enrichedPoints = observedCities.map((point) => {
        if (point.temperature_c === null || point.humidity_percent === null) {
          return {
            ...point,
            riskLevel: null,
            tempDiff: null,
            humDiff: null,
            variationType: 'Unavailable',
            explanation:
              point.error || 'Required provider weather estimates were unavailable.',
          }
        }

        const analyzedPoint = analyzedPointsByCoordinates.get(
          `${point.latitude}:${point.longitude}`,
        )
        const analyzedTemperature = finiteValue(analyzedPoint?.temperature_c, 3)
        const analyzedHumidity = finiteValue(analyzedPoint?.humidity_percent, 2)
        const risk = risksByCoordinates.get(`${point.latitude}:${point.longitude}`)
        if (analyzedTemperature === null || analyzedHumidity === null) {
          return {
            ...point,
            status: 'analysis-unavailable',
            riskLevel: risk?.riskLevel || null,
            riskError: risk?.error || null,
            tempDiff: null,
            humDiff: null,
            variationType: 'Analysis unavailable',
            error: 'The backend did not return an analyzed measurement for this point.',
            explanation: 'The backend did not return an analyzed measurement for this point.',
          }
        }
        const tempDiff = Number((analyzedTemperature - avgTemp).toFixed(1))
        const humDiff = Number((analyzedHumidity - avgHum).toFixed(0))
        let variationType = 'Near Average'
        let explanation = `Air temperature is within ±1.0°C of the sampled-point mean (${avgTemp.toFixed(1)}°C).`

        if (tempDiff !== null && tempDiff > 1.0) {
          variationType = 'Warmer'
          explanation = `Air temperature is +${tempDiff}°C above the mean of sampled points (${avgTemp.toFixed(1)}°C); this comparison does not identify a cause.`
        } else if (tempDiff !== null && tempDiff < -1.0) {
          variationType = 'Cooler'
          explanation = `Air temperature is ${tempDiff}°C below the mean of sampled points (${avgTemp.toFixed(1)}°C); this comparison does not identify a cause.`
        } else if (tempDiff === null) {
          variationType = 'Analysis unavailable'
          explanation = 'The backend did not return an analyzed measurement for this point.'
        }

        return {
          ...point,
          temperature_c: analyzedTemperature,
          humidity_percent: analyzedHumidity,
          riskLevel: risk?.riskLevel || null,
          riskError: risk?.error || null,
          tempDiff,
          humDiff,
          variationType,
          explanation,
        }
      })

      const hottestObj = backendResult.hottest_location
      const coolestObj = backendResult.coolest_location
      const hottestPoint = enrichedPoints.find(
        (point) => point.latitude === hottestObj?.latitude
          && point.longitude === hottestObj?.longitude,
      ) || { name: 'Warmest sampled point', temperature_c: hottestObj?.temperature_c }
      const coolestPoint = enrichedPoints.find(
        (point) => point.latitude === coolestObj?.latitude
          && point.longitude === coolestObj?.longitude,
      ) || { name: 'Coolest sampled point', temperature_c: coolestObj?.temperature_c }

      if (controller.signal.aborted || currentRequestId !== requestId.current) return
      const selectedPoint = enrichedPoints.find(
        (point) => point.pointLabel === 'Selected location',
      )
      const providers = [...new Set(observedCities.map((point) => point.provider).filter(Boolean))]
      setResults({
        locationKey: selectedLocationKey,
        totalAnalyzed,
        totalAttempted: nearbyPoints.length,
        failedCount: enrichedPoints.filter(
          (point) => point.status !== 'success' || point.temperature_c === null || point.humidity_percent === null,
        ).length,
        riskUnavailableCount: enrichedPoints.filter(
          (point) => point.temperature_c !== null && point.humidity_percent !== null && !point.riskLevel,
        ).length,
        averageTemperature: avgTemp,
        averageHumidity: avgHum,
        hottestCity: hottestPoint,
        coolestCity: coolestPoint,
        tempSpread: Number((Number(hottestObj.temperature_c) - Number(coolestObj.temperature_c)).toFixed(1)),
        cities: enrichedPoints,
        timestamp: new Date(),
        provider: providers.join(', ') || 'Unavailable',
        observationTime: selectedPoint?.observationTime || null,
        timezone: selectedPoint?.timezone || null,
      })
    } catch (requestError) {
      if (requestError.name !== 'AbortError' && currentRequestId === requestId.current) {
        setError(requestError.message || 'Micro-climate analysis failed.')
        setErrorLocationKey(selectedLocationKey)
      }
    } finally {
      if (currentRequestId === requestId.current) {
        setLoading(false)
        requestController.current = null
      }
    }
  }, [selectedLocation, selectedLocationKey])

  useEffect(() => {
    runAnalysis()
    return () => requestController.current?.abort()
  }, [runAnalysis])

  // Filtered list of cities
  const displayedCities = (results?.cities || []).filter((city) => {
    if (filter === 'above') return city.tempDiff !== null && city.tempDiff > 0
    if (filter === 'below') return city.tempDiff !== null && city.tempDiff < 0
    return true
  })

  // Chart datasets
  const chartPoints = (results?.cities || [])
    .filter(
      (c) => c.temperature_c !== null
        && c.humidity_percent !== null
        && c.tempDiff !== null
        && c.humDiff !== null,
    )
    .map((c) => ({
      name: c.pointLabel === 'Selected location'
        ? `${c.name} (Selected)`
        : c.pointLabel.replace(' grid point', ''),
      temperature: c.temperature_c,
      humidity: c.humidity_percent,
      tempDiff: c.tempDiff,
      humDiff: c.humDiff,
      selected: c.pointLabel === 'Selected location',
    }))

  const selectedPoint = results?.cities.find(
    (point) => point.pointLabel === 'Selected location',
  )
  const selectedTemperatureDifference = selectedPoint?.temperature_c === null
    || selectedPoint?.temperature_c === undefined
    ? null
    : Number((selectedPoint.temperature_c - results.averageTemperature).toFixed(1))
  const selectedHumidityDifference = selectedPoint?.humidity_percent === null
    || selectedPoint?.humidity_percent === undefined
    ? null
    : Number((selectedPoint.humidity_percent - results.averageHumidity).toFixed(0))
  const selectedLatitude = coordinateValue(selectedLocation?.latitude, -90, 90)
  const selectedLongitude = coordinateValue(selectedLocation?.longitude, -180, 180)
  const selectedLocationName = typeof selectedLocation?.name === 'string'
    && selectedLocation.name.trim()
    ? selectedLocation.name.trim()
    : selectedLatitude !== null && selectedLongitude !== null
      ? `${selectedLatitude.toFixed(4)}°, ${selectedLongitude.toFixed(4)}°`
      : 'Location coordinates unavailable'
  const issuePoints = (results?.cities || []).filter(
    (point) => point.status !== 'success' || point.riskError,
  )

  return (
    <div className="mc-page">
      {/* ── Section 1: Page Header ── */}
      <header className="mc-header">
        <div className="mc-header-title-block">
          <div className="mc-eyebrow">
            <Activity size={14} className="mc-eyebrow-icon" />
            <span>LOCATION-SPECIFIC WEATHER-GRID ESTIMATES</span>
          </div>
          <h1 className="mc-title">
            Micro-Climate Analysis<span className="mc-title-dot">.</span>
          </h1>
          <p className="mc-subtitle">
            Compare weather-provider estimates around {selectedLocationName}
            {selectedLocation?.admin1 ? `, ${selectedLocation.admin1}` : ''}.
          </p>
        </div>

        <div className="mc-header-actions">
          <button
            type="button"
            className="mc-action-btn"
            onClick={runAnalysis}
            disabled={loading}
            aria-label={`Refresh micro-climate analysis around ${selectedLocationName}`}
          >
            {loading ? (
              <LoaderCircle size={16} className="mc-spinning" />
            ) : (
              <RefreshCw size={16} />
            )}
            <span>{loading ? 'Analyzing provider estimates…' : 'Refresh Analysis'}</span>
          </button>
        </div>
      </header>

      {/* ── Scientific Context Banner ── */}
      <div className="mc-disclaimer-pill">
        <Info size={14} className="mc-pill-icon" />
        <span>
          <strong>Method:</strong> These are weather-provider estimates for nearby coordinates, not named
          neighborhoods or street-level sensor measurements. The backend returns project-defined,
          rule-based heat-risk categories; they are not official government warnings, and no trained
          machine-learning model is used here.
        </span>
      </div>

      {/* ── Error Banner & Retry ── */}
      {visibleError && (
        <div className="mc-state-card error" role="alert">
          <div className="mc-state-header">
            <AlertCircle size={20} className="mc-error-icon" />
            <strong>Micro-Climate Analysis Failed</strong>
          </div>
          <p>{visibleError}</p>
          <button
            type="button"
            className="mc-retry-btn"
            onClick={runAnalysis}
            disabled={loading}
          >
            <RefreshCw size={14} />
            <span>Retry Analysis</span>
          </button>
        </div>
      )}

      {/* ── Partial-Results Banner ── */}
      {results && (results.failedCount > 0 || results.riskUnavailableCount > 0) && (
        <div className="mc-partial-banner" role="status">
          <AlertTriangle size={16} className="mc-warn-icon" />
          <span>
            Partial analysis: <strong>{results.totalAnalyzed}</strong> of{' '}
            <strong>{results.totalAttempted}</strong> nearby points analyzed.{' '}
            {results.failedCount} point reading(s) were unavailable or incomplete;{' '}
            {results.riskUnavailableCount} point(s) have no backend heat-risk classification.
          </span>
        </div>
      )}

      {results && issuePoints.length > 0 && (
        <div className="mc-missing-details" role="status">
          <strong>Missing or failed results</strong>
          <ul>
            {issuePoints.map((point) => (
              <li key={`${point.latitude}:${point.longitude}`}>
                {point.pointLabel}: {point.error || 'Weather estimates unavailable.'}
                {point.riskError ? ` Heat-risk classification: ${point.riskError}` : ''}
              </li>
            ))}
          </ul>
        </div>
      )}

      {results && !loading && (
        <section className="mc-section" aria-labelledby="mc-current-weather-heading">
          <div className="mc-card">
            <div className="mc-card-header">
              <div>
                <span className="mc-card-eyebrow">SELECTED LOCATION</span>
                <h2 id="mc-current-weather-heading" className="mc-card-title">
                  Current Weather · {selectedLocationName}
                </h2>
                <p className="mc-card-sub">
                  Requested coordinates: {selectedLatitude.toFixed(5)}°,{' '}
                  {selectedLongitude.toFixed(5)}°
                  {selectedLocation.admin1 ? ` · ${selectedLocation.admin1}` : ''}
                </p>
              </div>
              <div className="mc-current-source">
                <span>Source: {selectedPoint?.provider || 'Unavailable'}</span>
                <span>
                  Last fetched: {results.timestamp.toLocaleString('en-IN')}
                </span>
              </div>
            </div>

            <div className="mc-current-weather-grid">
              <div className="mc-current-weather-item">
                <span>Air temperature</span>
                <strong>
                  {selectedPoint?.temperature_c !== null && selectedPoint?.temperature_c !== undefined
                    ? `${selectedPoint.temperature_c.toFixed(1)} °C`
                    : 'Unavailable'}
                </strong>
              </div>
              <div className="mc-current-weather-item">
                <span>Relative humidity</span>
                <strong>
                  {selectedPoint?.humidity_percent !== null && selectedPoint?.humidity_percent !== undefined
                    ? `${selectedPoint.humidity_percent.toFixed(0)}%`
                    : 'Unavailable'}
                </strong>
              </div>
              <div className="mc-current-weather-item">
                <span>Feels like</span>
                <strong>
                  {selectedPoint?.apparent_temperature_c !== null
                    && selectedPoint?.apparent_temperature_c !== undefined
                    ? `${selectedPoint.apparent_temperature_c.toFixed(1)} °C`
                    : 'Unavailable'}
                </strong>
              </div>
              <div className="mc-current-weather-item">
                <span>Wind speed</span>
                <strong>
                  {selectedPoint?.wind_speed_kmh !== null && selectedPoint?.wind_speed_kmh !== undefined
                    ? `${selectedPoint.wind_speed_kmh.toFixed(1)} km/h`
                    : 'Unavailable'}
                </strong>
              </div>
            </div>

            <div className="mc-current-weather-meta">
              <span>
                Backend heat risk: <strong>{selectedPoint?.riskLevel || 'Unavailable'}</strong>
              </span>
              <span>
                Provider observation:{' '}
                {selectedPoint?.observationTime
                  ? `${selectedPoint.observationTime}${selectedPoint.timezone ? ` (${selectedPoint.timezone})` : ''}`
                  : 'Unavailable'}
              </span>
              {selectedPoint?.providerLatitude !== null
                && selectedPoint?.providerLatitude !== undefined
                && selectedPoint?.providerLongitude !== null
                && selectedPoint?.providerLongitude !== undefined && (
                  <span>
                    Provider weather-grid coordinates:{' '}
                    {selectedPoint.providerLatitude.toFixed(5)}°, {selectedPoint.providerLongitude.toFixed(5)}°
                  </span>
                )}
            </div>
          </div>
        </section>
      )}

      {/* ── Initial Empty State ── */}
      {!results && !loading && !visibleError && (
        <div className="mc-initial-card">
          <div className="mc-initial-icon-wrap">
            <Activity size={32} />
          </div>
          <h2 className="mc-initial-title">Ready to Analyze Nearby Conditions</h2>
          <p className="mc-initial-desc">
            Query the weather provider at nine coordinates around <strong>{selectedLocationName}</strong>,
            then compare the returned temperature and humidity readings using the existing backend
            analysis and heat-risk services.
          </p>
          <div className="mc-initial-preview-row">
            <div className="mc-preview-item">
              <Thermometer size={16} />
              <span>Ambient Temperature Mean & Spread</span>
            </div>
            <div className="mc-preview-item">
              <Droplets size={16} />
              <span>Moisture & Relative Humidity</span>
            </div>
            <div className="mc-preview-item">
              <MapPin size={16} />
              <span>9 nearby weather-grid points</span>
            </div>
          </div>
          <button
            type="button"
            className="mc-action-btn large"
            onClick={runAnalysis}
            aria-label="Start microclimate analysis"
          >
            <RefreshCw size={16} />
            <span>Run Live Analysis Now</span>
          </button>
        </div>
      )}

      {/* ── Loading State ── */}
      {loading && (
        <div className="mc-loading-card">
          <LoaderCircle size={32} className="mc-spinning mc-loading-spinner" />
          <h3>Calculating Nearby Weather Differences…</h3>
          <p>
            Fetching provider weather estimates for nearby grid coordinates and executing
            statistical aggregation via <code>/api/v1/microclimate/analyze</code>.
          </p>
        </div>
      )}

      {/* ── Results Container ── */}
      {results && !loading && (
        <>
          {/* ── Section 2: Summary Cards ── */}
          <section className="mc-section" aria-labelledby="mc-summary-heading">
            <div className="mc-section-header">
              <h2 id="mc-summary-heading" className="mc-section-title">
                Nearby Grid-Estimate Summary
              </h2>
              <span className="mc-section-meta">
                Source: <strong>{results.provider}</strong> · Updated:{' '}
                {results.timestamp.toLocaleString('en-IN')}
                {results.observationTime
                  ? ` · Provider observation: ${results.observationTime}${results.timezone ? ` (${results.timezone})` : ''}`
                  : ''}
              </span>
            </div>

            <div className="mc-summary-grid">
              {/* Card 1: Points Analyzed */}
              <div className="mc-summary-card">
                <div className="mc-summary-top">
                  <span className="mc-summary-label">Points Analyzed</span>
                  <div className="mc-summary-icon" style={{ color: '#0284c7', background: '#e0f2fe' }}>
                    <MapPin size={18} />
                  </div>
                </div>
                <div className="mc-summary-val-row">
                  <span className="mc-summary-val">{results.totalAnalyzed}</span>
                  <span className="mc-summary-unit">/ {results.totalAttempted}</span>
                </div>
                <span className="mc-summary-sub">Usable provider estimates</span>
              </div>

              {/* Card 2: Average Temperature */}
              <div className="mc-summary-card">
                <div className="mc-summary-top">
                  <span className="mc-summary-label">Average Temperature</span>
                  <div className="mc-summary-icon" style={{ color: '#6366f1', background: '#e0e7ff' }}>
                    <Thermometer size={18} />
                  </div>
                </div>
                <div className="mc-summary-val-row">
                  <span className="mc-summary-val">{results.averageTemperature.toFixed(1)}</span>
                  <span className="mc-summary-unit">°C</span>
                </div>
                <span className="mc-summary-sub">
                  Avg Humidity: {results.averageHumidity.toFixed(0)}%
                </span>
              </div>

              {/* Card 3: Highest Temperature */}
              <div className="mc-summary-card">
                <div className="mc-summary-top">
                  <span className="mc-summary-label">Highest Temperature</span>
                  <div className="mc-summary-icon" style={{ color: '#ea580c', background: '#ffedd5' }}>
                    <ThermometerSun size={18} />
                  </div>
                </div>
                <div className="mc-summary-val-row">
                  <span className="mc-summary-val">
                    {results.hottestCity.temperature_c !== null
                      ? results.hottestCity.temperature_c.toFixed(1)
                      : '—'}
                  </span>
                  <span className="mc-summary-unit">°C</span>
                </div>
                <span className="mc-summary-sub">
                  {results.hottestCity.name || 'Warmest location'}
                </span>
              </div>

              {/* Card 4: Lowest Temperature */}
              <div className="mc-summary-card">
                <div className="mc-summary-top">
                  <span className="mc-summary-label">Lowest Temperature</span>
                  <div className="mc-summary-icon" style={{ color: '#0ea5e9', background: '#e0f2fe' }}>
                    <ThermometerSnowflake size={18} />
                  </div>
                </div>
                <div className="mc-summary-val-row">
                  <span className="mc-summary-val">
                    {results.coolestCity.temperature_c !== null
                      ? results.coolestCity.temperature_c.toFixed(1)
                      : '—'}
                  </span>
                  <span className="mc-summary-unit">°C</span>
                </div>
                <span className="mc-summary-sub">
                  {results.coolestCity.name || 'Coolest location'}
                </span>
              </div>
            </div>
          </section>

          {/* ── Section 3: Comparison Chart ── */}
          {chartPoints.length > 0 && (
            <section className="mc-section" aria-labelledby="mc-chart-heading">
              <div className="mc-card">
                <div className="mc-card-header">
                  <div>
                    <span className="mc-card-eyebrow">GRAPHICAL ANALYSIS</span>
                    <h2 id="mc-chart-heading" className="mc-card-title">
                      {chartMetric === 'temperature'
                        ? 'Nearby Air Temperature Comparison'
                        : 'Nearby Relative Humidity Comparison'}
                    </h2>
                    <p className="mc-card-sub">
                      {chartMetric === 'temperature'
                        ? `Current provider estimates plotted against sampled-point mean (${results.averageTemperature.toFixed(1)}°C)`
                        : `Atmospheric moisture plotted against sampled-point mean (${results.averageHumidity.toFixed(0)}%)`}
                    </p>
                  </div>

                  <div className="mc-chart-controls">
                    <div className="mc-metric-tabs" role="tablist" aria-label="Chart Metric">
                      <button
                        type="button"
                        role="tab"
                        aria-selected={chartMetric === 'temperature'}
                        className={`mc-metric-tab ${chartMetric === 'temperature' ? 'active' : ''}`}
                        onClick={() => setChartMetric('temperature')}
                      >
                        Temperature (°C)
                      </button>
                      <button
                        type="button"
                        role="tab"
                        aria-selected={chartMetric === 'humidity'}
                        className={`mc-metric-tab ${chartMetric === 'humidity' ? 'active' : ''}`}
                        onClick={() => setChartMetric('humidity')}
                      >
                        Humidity (%)
                      </button>
                    </div>
                  </div>
                </div>

                <div className="mc-chart-body">
                  <ResponsiveContainer width="100%" height={290}>
                    <BarChart
                      data={chartPoints}
                      margin={{ top: 20, right: 24, left: 12, bottom: 8 }}
                    >
                      <CartesianGrid
                        strokeDasharray="3 3"
                        vertical={false}
                        stroke="var(--dash-grid, #e2e8f0)"
                      />
                      <XAxis
                        dataKey="name"
                        tickLine={false}
                        axisLine={false}
                        tick={{ fontSize: 11, fill: 'var(--dash-text-sub, #64748b)' }}
                      />
                      {chartMetric === 'temperature' ? (
                        <>
                          <YAxis
                            tickLine={false}
                            axisLine={false}
                            tick={{ fontSize: 11, fill: 'var(--dash-text-sub, #64748b)' }}
                            width={48}
                            domain={[
                              (dataMin) => Math.floor(dataMin - 3),
                              (dataMax) => Math.ceil(dataMax + 3),
                            ]}
                            tickFormatter={(v) => `${Math.round(v)}°C`}
                          />
                          <ReferenceLine
                            y={results.averageTemperature}
                            stroke="#6366f1"
                            strokeWidth={2}
                            strokeDasharray="4 4"
                            label={{
                              value: `Sampled-point average: ${results.averageTemperature.toFixed(1)}°C`,
                              fill: '#6366f1',
                              fontSize: 11,
                              fontWeight: 700,
                              position: 'top',
                            }}
                          />
                          <Tooltip
                            formatter={(val, name, item) => [
                              `${Number(val).toFixed(1)} °C (${item.payload.tempDiff >= 0 ? '+' : ''}${item.payload.tempDiff}°C vs mean)`,
                              'Air Temperature',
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
                            {chartPoints.map((entry, idx) => (
                              <Cell
                                key={`temp-cell-${idx}`}
                                fill={
                                  entry.selected
                                    ? '#6366f1'
                                    : entry.tempDiff > 1.0
                                    ? '#ea580c'
                                    : entry.tempDiff < -1.0
                                    ? '#0284c7'
                                    : '#0ea5e9'
                                }
                              />
                            ))}
                          </Bar>
                        </>
                      ) : (
                        <>
                          <YAxis
                            tickLine={false}
                            axisLine={false}
                            tick={{ fontSize: 11, fill: 'var(--dash-text-sub, #64748b)' }}
                            width={44}
                            domain={[0, 100]}
                            tickFormatter={(v) => `${Math.round(v)}%`}
                          />
                          <ReferenceLine
                            y={results.averageHumidity}
                            stroke="#0ea5e9"
                            strokeWidth={2}
                            strokeDasharray="4 4"
                            label={{
                              value: `Sampled-point average: ${results.averageHumidity.toFixed(0)}%`,
                              fill: '#0ea5e9',
                              fontSize: 11,
                              fontWeight: 700,
                              position: 'top',
                            }}
                          />
                          <Tooltip
                            formatter={(val, name, item) => [
                              `${Number(val).toFixed(0)}% (${item.payload.humDiff >= 0 ? '+' : ''}${item.payload.humDiff}% vs mean)`,
                              'Relative Humidity',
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
                          <Bar dataKey="humidity" radius={[6, 6, 0, 0]} name="Relative Humidity (%)">
                            {chartPoints.map((entry, idx) => (
                              <Cell
                                key={`hum-cell-${idx}`}
                                fill={
                                  entry.selected
                                    ? '#6366f1'
                                    : entry.humDiff > 0
                                    ? '#0284c7'
                                    : '#38bdf8'
                                }
                              />
                            ))}
                          </Bar>
                        </>
                      )}
                    </BarChart>
                  </ResponsiveContainer>
                </div>

                <div className="mc-card-footer">
                  <div className="mc-legend-row">
                    {chartMetric === 'temperature' ? (
                      <>
                        <span className="mc-legend-item">
                          <span className="mc-legend-dot warm" />
                          <span>Warmer than mean (&gt;+1.0°C)</span>
                        </span>
                        <span className="mc-legend-item">
                          <span className="mc-legend-dot cool" />
                          <span>Cooler than mean (&lt;-1.0°C)</span>
                        </span>
                        <span className="mc-legend-item">
                          <span className="mc-legend-dot neutral" />
                          <span>Within ±1.0°C of mean</span>
                        </span>
                      </>
                    ) : (
                      <>
                        <span className="mc-legend-item">
                          <span className="mc-legend-dot hum-above" />
                          <span>Above sampled-point mean</span>
                        </span>
                        <span className="mc-legend-item">
                          <span className="mc-legend-dot hum-below" />
                          <span>At or below sampled-point mean</span>
                        </span>
                      </>
                    )}
                    <span className="mc-legend-item">
                      <span className="mc-legend-dot selected" />
                      <span>Selected location</span>
                    </span>
                  </div>
                </div>
              </div>
            </section>
          )}

          {/* ── Section 5: Interpretation of Variation ── */}
          <section className="mc-section" aria-labelledby="mc-variation-heading">
            <div className="mc-card">
              <div className="mc-card-header">
                <div>
                  <span className="mc-card-eyebrow">INTERPRETATION</span>
                  <h2 id="mc-variation-heading" className="mc-card-title">
                    What This Means
                  </h2>
                  <p className="mc-card-sub">
                    Comparisons use only valid readings returned for the nine sampled weather-grid points.
                  </p>
                </div>
              </div>

              <div className="mc-insights-grid">
                <div className="mc-insight-box">
                  <div className="mc-insight-icon" style={{ color: '#ea580c', background: '#ffedd5' }}>
                    <ThermometerSun size={18} />
                  </div>
                  <div className="mc-insight-content">
                    <strong>Selected-point temperature</strong>
                    <p>
                      {selectedTemperatureDifference === null
                        ? 'Selected-point temperature is unavailable, so it cannot be compared with the sampled-point average.'
                        : Math.abs(selectedTemperatureDifference) <= 0.5
                        ? `At ${selectedPoint.temperature_c.toFixed(1)}°C, the selected point is similar to the ${results.averageTemperature.toFixed(1)}°C sampled-point average (difference ${selectedTemperatureDifference >= 0 ? '+' : ''}${selectedTemperatureDifference}°C).`
                        : `At ${selectedPoint.temperature_c.toFixed(1)}°C, the selected point is ${Math.abs(selectedTemperatureDifference).toFixed(1)}°C ${selectedTemperatureDifference > 0 ? 'warmer' : 'cooler'} than the ${results.averageTemperature.toFixed(1)}°C sampled-point average.`}
                      {' '}Highest sampled point: <strong>{results.hottestCity.name}</strong>
                      {results.hottestCity.temperature_c !== null
                        ? ` (${results.hottestCity.temperature_c.toFixed(1)}°C)`
                        : ''}; lowest: <strong>{results.coolestCity.name}</strong>
                      {results.coolestCity.temperature_c !== null
                        ? ` (${results.coolestCity.temperature_c.toFixed(1)}°C)`
                        : ''}.
                    </p>
                  </div>
                </div>

                <div className="mc-insight-box">
                  <div className="mc-insight-icon" style={{ color: '#0ea5e9', background: '#e0f2fe' }}>
                    <Droplets size={18} />
                  </div>
                  <div className="mc-insight-content">
                    <strong>Selected-point humidity</strong>
                    <p>
                      {selectedHumidityDifference === null
                        ? 'Selected-point humidity is unavailable, so it cannot be compared with the sampled-point average.'
                        : Math.abs(selectedHumidityDifference) <= 1
                        ? `At ${selectedPoint.humidity_percent.toFixed(0)}%, selected-point humidity is similar to the ${results.averageHumidity.toFixed(0)}% sampled-point average (difference ${selectedHumidityDifference >= 0 ? '+' : ''}${selectedHumidityDifference} percentage points).`
                        : `At ${selectedPoint.humidity_percent.toFixed(0)}%, selected-point humidity is ${Math.abs(selectedHumidityDifference)} percentage points ${selectedHumidityDifference > 0 ? 'above' : 'below'} the ${results.averageHumidity.toFixed(0)}% sampled-point average.`}
                    </p>
                  </div>
                </div>
              </div>

              <div className="mc-card-footer">
                <span>
                  These comparisons describe weather-grid estimates only; they do not measure neighborhood or street-level conditions.
                </span>
              </div>
            </div>
          </section>

          {/* ── Section 4: Nearby Point Result Cards ── */}
          <section className="mc-section" aria-labelledby="mc-points-heading">
            <div className="mc-card">
              <div className="mc-card-header">
                <div>
                  <span className="mc-card-eyebrow">LOCATION BREAKDOWN</span>
                  <h2 id="mc-points-heading" className="mc-card-title">
                    Nearby Weather-Grid Estimates
                  </h2>
                  <p className="mc-card-sub">
                    Provider estimates around {selectedLocationName}; each risk category uses the backend
                    rule-based classification.
                  </p>
                </div>

                <div className="mc-filter-tabs" role="tablist" aria-label="Filter nearby points by variance">
                  <button
                    type="button"
                    role="tab"
                    aria-selected={filter === 'all'}
                    className={`mc-filter-tab ${filter === 'all' ? 'active' : ''}`}
                    onClick={() => setFilter('all')}
                  >
                    All ({results.cities.length})
                  </button>
                  <button
                    type="button"
                    role="tab"
                    aria-selected={filter === 'above'}
                    className={`mc-filter-tab ${filter === 'above' ? 'active' : ''}`}
                    onClick={() => setFilter('above')}
                  >
                    Above Mean (
                    {results.cities.filter((c) => c.tempDiff !== null && c.tempDiff > 0).length})
                  </button>
                  <button
                    type="button"
                    role="tab"
                    aria-selected={filter === 'below'}
                    className={`mc-filter-tab ${filter === 'below' ? 'active' : ''}`}
                    onClick={() => setFilter('below')}
                  >
                    Below Mean (
                    {results.cities.filter((c) => c.tempDiff !== null && c.tempDiff < 0).length})
                  </button>
                </div>
              </div>

              <div className="mc-city-grid">
                {displayedCities.map((city) => {
                  const hasData = city.temperature_c !== null && city.humidity_percent !== null
                  const isWarmer = city.tempDiff !== null && city.tempDiff > 1.0
                  const isCooler = city.tempDiff !== null && city.tempDiff < -1.0

                  const badgeClass = !hasData
                    ? 'badge-unavailable'
                    : isWarmer
                    ? 'badge-warmer'
                    : isCooler
                    ? 'badge-cooler'
                    : 'badge-nominal'

                  return (
                    <article
                      key={`${city.latitude}:${city.longitude}`}
                      className={`mc-city-card ${
                        isWarmer ? 'warm-border' : isCooler ? 'cool-border' : ''
                      }`}
                    >
                      <div className="mc-city-card-header">
                        <div>
                          <strong className="mc-city-name">{city.name}</strong>
                          <span className="mc-city-state">
                            {city.pointLabel}
                            {city.admin1 ? ` · ${city.admin1}` : ''}
                          </span>
                        </div>
                        <span className={`mc-status-badge ${badgeClass}`}>
                          {hasData && isWarmer && <ThermometerSun size={13} />}
                          {hasData && isCooler && <ThermometerSnowflake size={13} />}
                          {hasData && !isWarmer && !isCooler && <Activity size={13} />}
                          {!hasData && <AlertCircle size={13} />}
                          <span>{city.variationType}</span>
                        </span>
                      </div>

                      <div className="mc-city-metrics">
                        <div className="mc-city-metric">
                          <span className="mc-metric-label">TEMP</span>
                          <strong className="mc-metric-val">
                            {city.temperature_c !== null
                              ? `${city.temperature_c.toFixed(1)}°C`
                              : 'Unavailable'}
                          </strong>
                          {city.tempDiff !== null && (
                            <span
                              className={`mc-metric-diff ${
                                city.tempDiff > 0 ? 'pos' : city.tempDiff < 0 ? 'neg' : ''
                              }`}
                            >
                              {city.tempDiff >= 0 ? `+${city.tempDiff}` : city.tempDiff}°C vs mean
                            </span>
                          )}
                        </div>

                        <div className="mc-city-metric">
                          <span className="mc-metric-label">FEELS LIKE</span>
                          <strong className="mc-metric-val">
                            {city.apparent_temperature_c !== null
                              ? `${city.apparent_temperature_c.toFixed(1)}°C`
                              : 'Unavailable'}
                          </strong>
                          <span className="mc-metric-diff neutral">Thermal comfort</span>
                        </div>

                        <div className="mc-city-metric">
                          <span className="mc-metric-label">HUMIDITY</span>
                          <strong className="mc-metric-val">
                            {city.humidity_percent !== null
                              ? `${city.humidity_percent.toFixed(0)}%`
                              : 'Unavailable'}
                          </strong>
                          {city.humDiff !== null && (
                            <span
                              className={`mc-metric-diff ${
                                city.humDiff > 0 ? 'pos' : city.humDiff < 0 ? 'neg' : ''
                              }`}
                            >
                              {city.humDiff >= 0 ? `+${city.humDiff}` : city.humDiff}% vs mean
                            </span>
                          )}
                        </div>
                      </div>

                      <div className="mc-risk-line">
                        <span>Rule-based heat risk</span>
                        <strong>{city.riskLevel || 'Unavailable'}</strong>
                      </div>

                      <div className="mc-city-coords">
                        <MapPin size={12} />
                        <span>
                          {Math.abs(city.latitude).toFixed(4)}°{city.latitude < 0 ? 'S' : 'N'},{' '}
                          {Math.abs(city.longitude).toFixed(4)}°{city.longitude < 0 ? 'W' : 'E'}
                          {city.wind_speed_kmh !== null ? ` · Wind: ${city.wind_speed_kmh} km/h` : ''}
                        </span>
                      </div>

                      <p className="mc-city-explanation">{city.explanation}</p>
                      {city.riskError && (
                        <p className="mc-city-error">Heat-risk classification unavailable: {city.riskError}</p>
                      )}

                      {onSelectLocation && (
                        <button
                          type="button"
                          className="mc-inspect-btn"
                          onClick={() => onSelectLocation(city)}
                          aria-label={`Use ${city.name} coordinates as the selected location`}
                        >
                          <span>Use These Coordinates</span>
                          <ArrowRight size={13} />
                        </button>
                      )}
                    </article>
                  )
                })}
              </div>

              <div className="mc-card-footer">
                <span>
                  Source: {results.provider} weather grid. Coordinate spacing is approximate; estimates do not establish street-level conditions or local heat causes.
                </span>
              </div>
            </div>
          </section>
        </>
      )}
    </div>
  )
}
