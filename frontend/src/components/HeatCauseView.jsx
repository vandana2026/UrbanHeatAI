import { useCallback, useEffect, useState } from 'react'
import {
  Activity,
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  BarChart3,
  Building2,
  Car,
  CheckCircle2,
  CloudSun,
  Droplets,
  Flame,
  Gauge,
  Info,
  Layers,
  Lightbulb,
  LoaderCircle,
  MapPin,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
  Sparkles,
  Sun,
  Thermometer,
  Trees,
  Wind,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { heatService, weatherService } from '../services/index'
import './HeatCauseView.css'

export const HEAT_CAUSE_CITIES = [
  { name: 'Delhi', admin1: 'Delhi', latitude: 28.6139, longitude: 77.209 },
  { name: 'Jaipur', admin1: 'Rajasthan', latitude: 26.9124, longitude: 75.7873 },
  { name: 'Bhopal', admin1: 'Madhya Pradesh', latitude: 23.2599, longitude: 77.4126 },
  { name: 'Mumbai', admin1: 'Maharashtra', latitude: 19.076, longitude: 72.8777 },
  { name: 'Lucknow', admin1: 'Uttar Pradesh', latitude: 26.8467, longitude: 80.9462 },
  { name: 'Chennai', admin1: 'Tamil Nadu', latitude: 13.0827, longitude: 80.2707 },
  { name: 'Kolkata', admin1: 'West Bengal', latitude: 22.5726, longitude: 88.3639 },
  { name: 'Hyderabad', admin1: 'Telangana', latitude: 17.385, longitude: 78.4867 },
]

function validNumber(val) {
  return val !== null && val !== undefined && val !== '' && Number.isFinite(Number(val))
}

function displayValue(val, suffix = '', digits = 1) {
  return validNumber(val) ? `${Number(val).toFixed(digits)}${suffix}` : '—'
}

export default function HeatCauseView({ selectedLocation, onSelectLocation, weather: initialWeather }) {
  const [currentCity, setCurrentCity] = useState(
    () => selectedLocation || HEAT_CAUSE_CITIES[0]
  )
  const [fields, setFields] = useState({
    temperature_c: initialWeather?.temperature ?? '',
    humidity_percent: initialWeather?.humidity ?? '',
    solar_radiation_wm2: '',
    vegetation_percent: '',
    built_up_percent: '',
    traffic_level: '',
  })
  const [liveWeather, setLiveWeather] = useState(null)
  const [fetchingWeather, setFetchingWeather] = useState(false)
  const [analyzing, setAnalyzing] = useState(false)
  const [results, setResults] = useState(null)
  const [error, setError] = useState('')
  const [activeScenario, setActiveScenario] = useState('custom')
  const [activeTab, setActiveTab] = useState('factors') // 'factors' | 'thresholds' | 'profile' | 'methodology'

  // Sync when parent changes selected location
  useEffect(() => {
    if (selectedLocation && selectedLocation.name !== currentCity.name) {
      setCurrentCity(selectedLocation)
    }
  }, [selectedLocation, currentCity.name])

  // Sync initial weather if available
  useEffect(() => {
    if (initialWeather) {
      setFields((f) => ({
        ...f,
        temperature_c: validNumber(initialWeather.temperature) ? String(initialWeather.temperature) : f.temperature_c,
        humidity_percent: validNumber(initialWeather.humidity) ? String(initialWeather.humidity) : f.humidity_percent,
      }))
    }
  }, [initialWeather])

  // Fetch live weather from real backend weather proxy
  const fetchLiveWeatherForCity = useCallback(async (targetCity) => {
    setFetchingWeather(true)
    setError('')
    try {
      const res = await weatherService.getCurrent(targetCity)
      const current = res?.data?.current || res?.current
      if (current) {
        const temp = validNumber(current.temperature_c) ? Number(current.temperature_c).toFixed(1) : ''
        const hum = validNumber(current.relative_humidity_percent)
          ? String(Math.round(current.relative_humidity_percent))
          : ''
        const apparent = validNumber(current.apparent_temperature_c)
          ? Number(current.apparent_temperature_c).toFixed(1)
          : null
        const wind = validNumber(current.wind_speed_kmh)
          ? Number(current.wind_speed_kmh).toFixed(1)
          : null

        setLiveWeather({
          temperature_c: temp,
          relative_humidity_percent: hum,
          apparent_temperature_c: apparent,
          wind_speed_kmh: wind,
          time: current.time,
          provider: res?.provider || 'Open-Meteo via Backend Proxy',
        })

        // Auto-fill direct atmospheric measurements
        setFields((f) => ({
          ...f,
          temperature_c: temp,
          humidity_percent: hum,
        }))
      }
    } catch (err) {
      setError(`Failed to fetch live weather for ${targetCity.name}: ${err.message}`)
    } finally {
      setFetchingWeather(false)
    }
  }, [])

  // Auto-fetch live weather on mount or city change
  useEffect(() => {
    fetchLiveWeatherForCity(currentCity)
  }, [currentCity, fetchLiveWeatherForCity])

  const setField = (key, value) => {
    setActiveScenario('custom')
    setFields((f) => ({ ...f, [key]: value }))
  }

  // Pre-configured scenario presets for empirical screening testing
  const applyScenario = (preset) => {
    setActiveScenario(preset)
    const baseTemp = validNumber(liveWeather?.temperature_c) ? liveWeather.temperature_c : '34.5'
    const baseHum = validNumber(liveWeather?.relative_humidity_percent)
      ? liveWeather.relative_humidity_percent
      : '55'

    switch (preset) {
      case 'live_only':
        setFields({
          temperature_c: baseTemp,
          humidity_percent: baseHum,
          solar_radiation_wm2: '',
          vegetation_percent: '',
          built_up_percent: '',
          traffic_level: '',
        })
        break
      case 'dense_urban':
        setFields({
          temperature_c: String(Math.max(32, Number(baseTemp) + 2)),
          humidity_percent: baseHum,
          solar_radiation_wm2: '780',
          vegetation_percent: '12',
          built_up_percent: '84',
          traffic_level: 'HIGH',
        })
        break
      case 'green_park':
        setFields({
          temperature_c: String(Math.max(26, Number(baseTemp) - 2)),
          humidity_percent: String(Math.min(80, Number(baseHum) + 8)),
          solar_radiation_wm2: '480',
          vegetation_percent: '62',
          built_up_percent: '24',
          traffic_level: 'LOW',
        })
        break
      case 'industrial':
        setFields({
          temperature_c: String(Math.max(34, Number(baseTemp) + 3)),
          humidity_percent: String(Math.max(25, Number(baseHum) - 10)),
          solar_radiation_wm2: '720',
          vegetation_percent: '8',
          built_up_percent: '88',
          traffic_level: 'HIGH',
        })
        break
      default:
        break
    }
  }

  // Execute heat cause analysis via real backend endpoint
  const runAnalysis = async (e) => {
    if (e && e.preventDefault) e.preventDefault()
    if (analyzing) return

    if (!validNumber(fields.temperature_c)) {
      setError('Ambient temperature is required (between -50°C and 60°C).')
      return
    }

    const tempNum = Number(fields.temperature_c)
    if (tempNum < -50 || tempNum > 60) {
      setError('Temperature must be between -50°C and 60°C.')
      return
    }

    if (validNumber(fields.humidity_percent)) {
      const hum = Number(fields.humidity_percent)
      if (hum < 0 || hum > 100) {
        setError('Humidity must be between 0% and 100%.')
        return
      }
    }

    if (validNumber(fields.solar_radiation_wm2)) {
      const rad = Number(fields.solar_radiation_wm2)
      if (rad < 0) {
        setError('Solar radiation cannot be negative.')
        return
      }
    }

    if (validNumber(fields.vegetation_percent)) {
      const veg = Number(fields.vegetation_percent)
      if (veg < 0 || veg > 100) {
        setError('Vegetation percentage must be between 0% and 100%.')
        return
      }
    }

    if (validNumber(fields.built_up_percent)) {
      const built = Number(fields.built_up_percent)
      if (built < 0 || built > 100) {
        setError('Built-up percentage must be between 0% and 100%.')
        return
      }
    }

    setAnalyzing(true)
    setError('')

    try {
      const payload = {
        temperature_c: tempNum,
        ...(validNumber(fields.humidity_percent) && { humidity_percent: Number(fields.humidity_percent) }),
        ...(validNumber(fields.solar_radiation_wm2) && { solar_radiation_wm2: Number(fields.solar_radiation_wm2) }),
        ...(validNumber(fields.vegetation_percent) && { vegetation_percent: Number(fields.vegetation_percent) }),
        ...(validNumber(fields.built_up_percent) && { built_up_percent: Number(fields.built_up_percent) }),
        ...(fields.traffic_level && { traffic_level: fields.traffic_level }),
      }

      const response = await heatService.analyzeCauses(payload)

      setResults({
        ...response,
        analyzedCity: currentCity.name,
        analyzedCoordinates: `${currentCity.latitude.toFixed(4)}°N, ${currentCity.longitude.toFixed(4)}°E`,
        analyzedAt: new Date().toISOString(),
        submittedPayload: payload,
      })
    } catch (err) {
      setError(err.message || 'Heat cause analysis request failed.')
    } finally {
      setAnalyzing(false)
    }
  }

  const handleReset = () => {
    setResults(null)
    setError('')
    setActiveScenario('custom')
    setFields({
      temperature_c: liveWeather?.temperature_c ?? '',
      humidity_percent: liveWeather?.relative_humidity_percent ?? '',
      solar_radiation_wm2: '',
      vegetation_percent: '',
      built_up_percent: '',
      traffic_level: '',
    })
  }

  const handleCitySelect = (city) => {
    setCurrentCity(city)
    if (onSelectLocation) onSelectLocation(city)
    fetchLiveWeatherForCity(city)
  }

  // Build Recharts data for Environmental Thresholds Comparison
  const thresholdChartData = []
  if (results?.submittedPayload) {
    const p = results.submittedPayload

    if (validNumber(p.solar_radiation_wm2)) {
      const val = Number(p.solar_radiation_wm2)
      thresholdChartData.push({
        variable: 'Solar Radiation',
        unit: 'W/m²',
        observed: val,
        threshold: 700,
        status: val >= 700 ? 'Amplifying (>700)' : 'Moderate (<700)',
        isExceeded: val >= 700,
      })
    }

    if (validNumber(p.humidity_percent)) {
      const val = Number(p.humidity_percent)
      thresholdChartData.push({
        variable: 'Relative Humidity',
        unit: '%',
        observed: val,
        threshold: 60,
        status: val >= 60 ? 'Amplifying (≥60%)' : 'Comfortable (<60%)',
        isExceeded: val >= 60,
      })
    }

    if (validNumber(p.built_up_percent)) {
      const val = Number(p.built_up_percent)
      thresholdChartData.push({
        variable: 'Built-up Coverage',
        unit: '%',
        observed: val,
        threshold: 70,
        status: val >= 70 ? 'Amplifying (≥70%)' : 'Moderate (<70%)',
        isExceeded: val >= 70,
      })
    }

    if (validNumber(p.vegetation_percent)) {
      const val = Number(p.vegetation_percent)
      thresholdChartData.push({
        variable: 'Vegetation Cover',
        unit: '%',
        observed: val,
        threshold: 20,
        status: val < 20 ? 'Amplifying (<20%)' : 'Cooling Buffer (≥20%)',
        isExceeded: val < 20,
      })
    }
  }

  // Atmospheric profile chart data
  const weatherProfileData = []
  if (liveWeather) {
    if (validNumber(liveWeather.temperature_c)) {
      weatherProfileData.push({
        parameter: 'Air Temp',
        value: Number(liveWeather.temperature_c),
        unit: '°C',
        color: '#f97316',
      })
    }
    if (validNumber(liveWeather.apparent_temperature_c)) {
      weatherProfileData.push({
        parameter: 'Apparent Temp',
        value: Number(liveWeather.apparent_temperature_c),
        unit: '°C',
        color: '#ef4444',
      })
    }
    if (validNumber(liveWeather.relative_humidity_percent)) {
      weatherProfileData.push({
        parameter: 'Humidity',
        value: Number(liveWeather.relative_humidity_percent),
        unit: '%',
        color: '#0284c7',
      })
    }
    if (validNumber(liveWeather.wind_speed_kmh)) {
      weatherProfileData.push({
        parameter: 'Wind Speed',
        value: Number(liveWeather.wind_speed_kmh),
        unit: 'km/h',
        color: '#10b981',
      })
    }
  }

  // Count provided inputs vs possible 6
  const totalPossibleInputs = 6
  const unavailableCount = results?.unavailable_data?.length ?? 0
  const providedCount = totalPossibleInputs - unavailableCount

  return (
    <div className="hc-page">
      {/* ── Section 1: Page Header & Scientific Disclaimer ── */}
      <header className="hc-header">
        <div className="hc-header-title-block">
          <div className="hc-eyebrow">
            <Flame size={14} className="hc-eyebrow-icon" />
            <span>FACTOR & ATTRIBUTION SCREENING</span>
          </div>
          <h1 className="hc-title">
            Heat Cause Analysis<span className="hc-title-dot">.</span>
          </h1>
          <p className="hc-subtitle">
            Rule-based screening of provider weather estimates and user-supplied urban surface inputs to identify potential contributors to localized heat stress.
          </p>
        </div>

        {/* Disclaimer Banner */}
        <div className="hc-disclaimer-pill" role="note">
          <Info size={18} className="hc-pill-icon" />
          <div className="hc-pill-content">
            <strong>Scientific & Safety Notice:</strong> Temperature variation between locations alone does not establish causal proof of road, building, or vegetation influence. Results are heuristic screening estimates, not an official meteorological disaster warning or machine learning model.
          </div>
        </div>
      </header>

      {/* ── Section 2: City Selector & Live Station Bar ── */}
      <section className="hc-location-bar">
        <div className="hc-location-info">
          <div className="hc-location-pin">
            <MapPin size={18} />
          </div>
          <div className="hc-location-meta">
            <div className="hc-location-name">
              <span>{currentCity.name}</span>
              <span className="hc-location-admin">{currentCity.admin1}</span>
            </div>
            <div className="hc-location-coords">
              {currentCity.latitude.toFixed(4)}°N, {currentCity.longitude.toFixed(4)}°E
              {liveWeather?.time && (
                <span className="hc-location-time">
                  • Provider time: {new Date(liveWeather.time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                </span>
              )}
            </div>
          </div>
        </div>

        {/* City Switcher Chips */}
        <div className="hc-city-chips" role="radiogroup" aria-label="Select Monitored City">
          {HEAT_CAUSE_CITIES.map((city) => (
            <button
              key={city.name}
              type="button"
              className={`hc-city-chip ${currentCity.name === city.name ? 'active' : ''}`}
              onClick={() => handleCitySelect(city)}
              aria-checked={currentCity.name === city.name}
              role="radio"
            >
              {city.name}
            </button>
          ))}
        </div>

        {/* Live Weather Fetch Button */}
        <button
          type="button"
          className="hc-refresh-btn"
          onClick={() => fetchLiveWeatherForCity(currentCity)}
          disabled={fetchingWeather}
          title="Fetch latest provider weather estimate from the backend proxy"
        >
          <RefreshCw size={14} className={fetchingWeather ? 'hc-spinning' : ''} />
          <span>{fetchingWeather ? 'Updating…' : 'Sync Live Weather'}</span>
        </button>
      </section>

      {/* ── Section 3: Parameter Input & Scenario Presets ── */}
      <section className="hc-card hc-form-card">
        <div className="hc-card-header">
          <div className="hc-card-heading-group">
            <h2 className="hc-card-title">Environmental Parameters</h2>
            <p className="hc-card-subtitle">
              Use provider weather estimates or user-supplied measurements, then screen urban surface inputs against empirical heat thresholds.
            </p>
          </div>

          {/* Scenario Presets */}
          <div className="hc-scenarios" role="group" aria-label="Quick Scenario Presets">
            <span className="hc-scenario-label">Quick Scenarios:</span>
            <button
              type="button"
              className={`hc-scenario-btn ${activeScenario === 'live_only' ? 'active' : ''}`}
              onClick={() => applyScenario('live_only')}
            >
              <CloudSun size={13} />
              <span>Live Station</span>
            </button>
            <button
              type="button"
              className={`hc-scenario-btn ${activeScenario === 'dense_urban' ? 'active' : ''}`}
              onClick={() => applyScenario('dense_urban')}
            >
              <Building2 size={13} />
              <span>Dense Core</span>
            </button>
            <button
              type="button"
              className={`hc-scenario-btn ${activeScenario === 'green_park' ? 'active' : ''}`}
              onClick={() => applyScenario('green_park')}
            >
              <Trees size={13} />
              <span>Green Buffer</span>
            </button>
            <button
              type="button"
              className={`hc-scenario-btn ${activeScenario === 'industrial' ? 'active' : ''}`}
              onClick={() => applyScenario('industrial')}
            >
              <Flame size={13} />
              <span>Industrial</span>
            </button>
          </div>
        </div>

        <form onSubmit={runAnalysis} className="hc-form-grid">
          {/* Temperature */}
          <div className="hc-field-group">
            <label htmlFor="hc-temp" className="hc-label">
              <span className="hc-label-text">Ambient Temperature *</span>
              <span className="hc-label-tag direct">Provider Estimate / Manual Input</span>
            </label>
            <div className="hc-input-wrapper">
              <Thermometer size={16} className="hc-input-icon text-orange" />
              <input
                id="hc-temp"
                type="number"
                min="-50"
                max="60"
                step="0.1"
                required
                className="hc-input"
                placeholder="e.g. 34.5"
                value={fields.temperature_c}
                onChange={(e) => setField('temperature_c', e.target.value)}
              />
              <span className="hc-input-unit">°C</span>
            </div>
            <span className="hc-field-hint">Range: -50.0°C to 60.0°C (Required)</span>
          </div>

          {/* Humidity */}
          <div className="hc-field-group">
            <label htmlFor="hc-humidity" className="hc-label">
              <span className="hc-label-text">Relative Humidity</span>
              <span className="hc-label-tag direct">Provider Estimate / Manual Input</span>
            </label>
            <div className="hc-input-wrapper">
              <Droplets size={16} className="hc-input-icon text-blue" />
              <input
                id="hc-humidity"
                type="number"
                min="0"
                max="100"
                step="1"
                className="hc-input"
                placeholder="e.g. 55"
                value={fields.humidity_percent}
                onChange={(e) => setField('humidity_percent', e.target.value)}
              />
              <span className="hc-input-unit">%</span>
            </div>
            <span className="hc-field-hint">Threshold: ≥ 60% restricts evaporative cooling</span>
          </div>

          {/* Solar Radiation */}
          <div className="hc-field-group">
            <label htmlFor="hc-solar" className="hc-label">
              <span className="hc-label-text">Solar Radiation</span>
              <span className="hc-label-tag optional">Optional Measurement</span>
            </label>
            <div className="hc-input-wrapper">
              <Sun size={16} className="hc-input-icon text-amber" />
              <input
                id="hc-solar"
                type="number"
                min="0"
                max="1500"
                step="10"
                className="hc-input"
                placeholder="e.g. 750"
                value={fields.solar_radiation_wm2}
                onChange={(e) => setField('solar_radiation_wm2', e.target.value)}
              />
              <span className="hc-input-unit">W/m²</span>
            </div>
            <span className="hc-field-hint">Threshold: ≥ 700 W/m² flags high shortwave heating</span>
          </div>

          {/* Built-up Coverage */}
          <div className="hc-field-group">
            <label htmlFor="hc-built" className="hc-label">
              <span className="hc-label-text">Built-Up Coverage</span>
              <span className="hc-label-tag urban">Land-Use Estimate</span>
            </label>
            <div className="hc-input-wrapper">
              <Building2 size={16} className="hc-input-icon text-slate" />
              <input
                id="hc-built"
                type="number"
                min="0"
                max="100"
                step="1"
                className="hc-input"
                placeholder="e.g. 75"
                value={fields.built_up_percent}
                onChange={(e) => setField('built_up_percent', e.target.value)}
              />
              <span className="hc-input-unit">%</span>
            </div>
            <span className="hc-field-hint">Threshold: ≥ 70% indicates heavy thermal mass storage</span>
          </div>

          {/* Vegetation Cover */}
          <div className="hc-field-group">
            <label htmlFor="hc-veg" className="hc-label">
              <span className="hc-label-text">Vegetation Cover</span>
              <span className="hc-label-tag urban">Canopy Estimate</span>
            </label>
            <div className="hc-input-wrapper">
              <Trees size={16} className="hc-input-icon text-green" />
              <input
                id="hc-veg"
                type="number"
                min="0"
                max="100"
                step="1"
                className="hc-input"
                placeholder="e.g. 15"
                value={fields.vegetation_percent}
                onChange={(e) => setField('vegetation_percent', e.target.value)}
              />
              <span className="hc-input-unit">%</span>
            </div>
            <span className="hc-field-hint">Threshold: &lt; 20% flags shade & evapotranspiration deficit</span>
          </div>

          {/* Traffic Activity Level */}
          <div className="hc-field-group">
            <label htmlFor="hc-traffic" className="hc-label">
              <span className="hc-label-text">Traffic Activity</span>
              <span className="hc-label-tag anthro">Anthropogenic Heat</span>
            </label>
            <div className="hc-input-wrapper">
              <Car size={16} className="hc-input-icon text-purple" />
              <select
                id="hc-traffic"
                className="hc-input hc-select"
                value={fields.traffic_level}
                onChange={(e) => setField('traffic_level', e.target.value)}
              >
                <option value="">Unspecified (Unavailable)</option>
                <option value="LOW">Low (Light local flow)</option>
                <option value="MODERATE">Moderate (Arterial flow)</option>
                <option value="HIGH">High (Congested vehicular corridor)</option>
              </select>
            </div>
            <span className="hc-field-hint">Threshold: HIGH flags vehicular sensible heat rejection</span>
          </div>

          {/* Form Actions */}
          <div className="hc-form-actions">
            <button
              type="submit"
              className="hc-btn-primary"
              disabled={analyzing}
            >
              {analyzing ? (
                <>
                  <LoaderCircle size={16} className="hc-spinning" />
                  <span>Evaluating Thresholds…</span>
                </>
              ) : (
                <>
                  <Flame size={16} />
                  <span>Run Heat Cause Analysis</span>
                </>
              )}
            </button>

            <button
              type="button"
              className="hc-btn-secondary"
              onClick={handleReset}
              disabled={analyzing}
            >
              <RotateCcw size={15} />
              <span>Reset Parameters</span>
            </button>

            {liveWeather && (
              <div className="hc-live-indicator">
                <span className="hc-live-dot" />
                <span>Station: {liveWeather.provider} ({liveWeather.temperature_c}°C, {liveWeather.relative_humidity_percent}%)</span>
              </div>
            )}
          </div>
        </form>
      </section>

      {/* ── Section 4: Error State & Retry ── */}
      {error && (
        <div className="hc-card hc-error-card" role="alert">
          <AlertCircle size={20} className="hc-error-icon" />
          <div className="hc-error-content">
            <h3 className="hc-error-title">Analysis Request Issue</h3>
            <p className="hc-error-desc">{error}</p>
          </div>
          <button
            type="button"
            className="hc-btn-retry"
            onClick={runAnalysis}
            disabled={analyzing}
          >
            <RefreshCw size={14} className={analyzing ? 'hc-spinning' : ''} />
            <span>Retry</span>
          </button>
        </div>
      )}

      {/* ── Section 5: Empty State (Before Analysis) ── */}
      {!results && !analyzing && !error && (
        <section className="hc-card hc-empty-state">
          <div className="hc-empty-icon-wrap">
            <Flame size={32} className="hc-empty-icon" />
          </div>
          <h2 className="hc-empty-title">No Heat Cause Analysis Executed Yet</h2>
          <p className="hc-empty-subtitle">
            Configure observed meteorological parameters and urban land-use factors above, then click <strong>Run Heat Cause Analysis</strong> to screen against physical microclimate thresholds.
          </p>
          <div className="hc-empty-actions">
            <button
              type="button"
              className="hc-btn-primary"
              onClick={runAnalysis}
            >
              <Flame size={16} />
              <span>Analyze Current City ({currentCity.name})</span>
            </button>
          </div>
        </section>
      )}

      {/* ── Section 6: Results Workspace (After Analysis) ── */}
      {results && (
        <>
          {/* Summary Cards */}
          <section className="hc-summary-grid">
            {/* Card 1: Observed Air Temp */}
            <div className="hc-card hc-stat-card">
              <div className="hc-stat-header">
                <span className="hc-stat-label">Analysis Temperature</span>
                <div className="hc-stat-icon-wrap temp">
                  <Thermometer size={18} />
                </div>
              </div>
              <div className="hc-stat-value">
                {displayValue(results.temperature_c, '°C')}
              </div>
              <div className="hc-stat-footer">
                {liveWeather?.apparent_temperature_c ? (
                  <span>Feels like: <strong>{liveWeather.apparent_temperature_c}°C</strong></span>
                ) : (
                  <span>User-supplied or scenario value</span>
                )}
              </div>
            </div>

            {/* Card 2: Flagged Potential Contributors */}
            <div className="hc-card hc-stat-card">
              <div className="hc-stat-header">
                <span className="hc-stat-label">Contributors Flagged</span>
                <div className="hc-stat-icon-wrap flame">
                  <Flame size={18} />
                </div>
              </div>
              <div className="hc-stat-value">
                {results.possible_heat_contributors?.length || 0}
              </div>
              <div className="hc-stat-footer">
                <span className={`hc-badge ${results.possible_heat_contributors?.length > 0 ? 'badge-warn' : 'badge-good'}`}>
                  {results.possible_heat_contributors?.length > 0
                    ? `${results.possible_heat_contributors.length} threshold(s) exceeded`
                    : 'Within normal thresholds'}
                </span>
              </div>
            </div>

            {/* Card 3: Data Completeness */}
            <div className="hc-card hc-stat-card">
              <div className="hc-stat-header">
                <span className="hc-stat-label">Data Completeness</span>
                <div className="hc-stat-icon-wrap layers">
                  <Layers size={18} />
                </div>
              </div>
              <div className="hc-stat-value">
                {providedCount} / {totalPossibleInputs}
              </div>
              <div className="hc-stat-footer">
                <span>
                  {unavailableCount > 0 ? `${unavailableCount} unmeasured parameter(s)` : 'All 6 variables evaluated'}
                </span>
              </div>
            </div>

            {/* Card 4: Screening Method */}
            <div className="hc-card hc-stat-card">
              <div className="hc-stat-header">
                <span className="hc-stat-label">Screening Framework</span>
                <div className="hc-stat-icon-wrap gauge">
                  <Gauge size={18} />
                </div>
              </div>
              <div className="hc-stat-value hc-stat-text-mode">
                Heuristic
              </div>
              <div className="hc-stat-footer">
                <span className="hc-badge badge-neutral">Rule-Based Expert System</span>
              </div>
            </div>
          </section>

          {/* Navigation Tabs */}
          <div className="hc-tabs" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'factors'}
              className={`hc-tab ${activeTab === 'factors' ? 'active' : ''}`}
              onClick={() => setActiveTab('factors')}
            >
              <Flame size={15} />
              <span>Flagged Contributors ({results.possible_heat_contributors?.length || 0})</span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'thresholds'}
              className={`hc-tab ${activeTab === 'thresholds' ? 'active' : ''}`}
              onClick={() => setActiveTab('thresholds')}
            >
              <BarChart3 size={15} />
              <span>Threshold Comparison Chart</span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'profile'}
              className={`hc-tab ${activeTab === 'profile' ? 'active' : ''}`}
              onClick={() => setActiveTab('profile')}
            >
              <Activity size={15} />
              <span>Atmospheric Profile</span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'methodology'}
              className={`hc-tab ${activeTab === 'methodology' ? 'active' : ''}`}
              onClick={() => setActiveTab('methodology')}
            >
              <ShieldAlert size={15} />
              <span>Attribution & Limitations</span>
            </button>
          </div>

          {/* ── Tab 1: Flagged Potential Contributors ── */}
          {activeTab === 'factors' && (
            <section className="hc-card hc-section-card">
              <div className="hc-card-header">
                <div>
                  <h3 className="hc-card-title">Identified Potential Heat Contributors</h3>
                  <p className="hc-card-subtitle">
                    Environmental parameters that crossed empirical thresholds associated with increased thermal stress.
                  </p>
                </div>
              </div>

              {results.possible_heat_contributors && results.possible_heat_contributors.length > 0 ? (
                <div className="hc-factors-grid">
                  {results.possible_heat_contributors.map((factor, idx) => {
                    const factorLower = (factor.factor || '').toLowerCase()
                    let factorIcon = <Flame size={18} />
                    let categoryTag = 'Thermal Stress'
                    let categoryClass = 'tag-orange'

                    if (factorLower.includes('solar')) {
                      factorIcon = <Sun size={18} />
                      categoryTag = 'Radiative Heating'
                      categoryClass = 'tag-amber'
                    } else if (factorLower.includes('vegetation')) {
                      factorIcon = <Trees size={18} />
                      categoryTag = 'Evaporative Deficit'
                      categoryClass = 'tag-emerald'
                    } else if (factorLower.includes('built-up')) {
                      factorIcon = <Building2 size={18} />
                      categoryTag = 'Thermal Storage'
                      categoryClass = 'tag-slate'
                    } else if (factorLower.includes('traffic')) {
                      factorIcon = <Car size={18} />
                      categoryTag = 'Anthropogenic Heat'
                      categoryClass = 'tag-purple'
                    } else if (factorLower.includes('humidity')) {
                      factorIcon = <Droplets size={18} />
                      categoryTag = 'Latent Heat / Evaporative Barrier'
                      categoryClass = 'tag-blue'
                    }

                    return (
                      <div key={idx} className="hc-factor-card">
                        <div className="hc-factor-top">
                          <div className="hc-factor-icon-wrap">{factorIcon}</div>
                          <div className="hc-factor-title-box">
                            <h4 className="hc-factor-name">{factor.factor}</h4>
                            <span className={`hc-factor-tag ${categoryClass}`}>{categoryTag}</span>
                          </div>
                        </div>

                        <div className="hc-factor-body">
                          <div className="hc-factor-block">
                            <span className="hc-block-title">Observation:</span>
                            <p className="hc-block-content">{factor.observation}</p>
                          </div>
                          <div className="hc-factor-block">
                            <span className="hc-block-title">Microclimate Mechanism:</span>
                            <p className="hc-block-content">{factor.interpretation}</p>
                          </div>
                        </div>
                      </div>
                    )
                  })}
                </div>
              ) : (
                <div className="hc-factors-empty">
                  <CheckCircle2 size={32} className="text-green" />
                  <h4>No Amplifying Heat Contributors Flagged</h4>
                  <p>
                    All supplied environmental parameters remain within preliminary baseline thresholds.
                  </p>
                </div>
              )}

              {/* Backend analysis note */}
              {results.analysis_note && (
                <div className="hc-analysis-note">
                  <Info size={16} />
                  <span>{results.analysis_note}</span>
                </div>
              )}
            </section>
          )}

          {/* ── Tab 2: Threshold Comparison Chart ── */}
          {activeTab === 'thresholds' && (
            <section className="hc-card hc-section-card">
              <div className="hc-card-header">
                <div>
                  <h3 className="hc-card-title">Entered Parameters vs. Screening Thresholds</h3>
                  <p className="hc-card-subtitle">
                    Comparison between provided values and the empirical benchmark thresholds used by the backend screening engine.
                  </p>
                </div>
              </div>

              {thresholdChartData.length > 0 ? (
                <div className="hc-chart-container" style={{ height: 320 }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={thresholdChartData}
                      margin={{ top: 20, right: 30, left: 20, bottom: 20 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" opacity={0.2} vertical={false} />
                      <XAxis dataKey="variable" tick={{ fontSize: 12, fill: 'currentColor' }} />
                      <YAxis tick={{ fontSize: 12, fill: 'currentColor' }} />
                      <Tooltip
                        content={({ active, payload }) => {
                          if (active && payload && payload.length) {
                            const d = payload[0].payload
                            return (
                              <div className="hc-tooltip">
                                <p className="hc-tooltip-title">{d.variable}</p>
                                <p className="hc-tooltip-row">
                                  <span>Input value:</span>
                                  <strong>{d.observed} {d.unit}</strong>
                                </p>
                                <p className="hc-tooltip-row">
                                  <span>Screening Threshold:</span>
                                  <strong>{d.threshold} {d.unit}</strong>
                                </p>
                                <p className={`hc-tooltip-status ${d.isExceeded ? 'warn' : 'ok'}`}>
                                  {d.status}
                                </p>
                              </div>
                            )
                          }
                          return null
                        }}
                      />
                      <Legend />
                      <Bar dataKey="observed" name="Input Value" radius={[4, 4, 0, 0]}>
                        {thresholdChartData.map((entry, index) => (
                          <Cell
                            key={`cell-${index}`}
                            fill={entry.isExceeded ? '#ef4444' : '#10b981'}
                          />
                        ))}
                      </Bar>
                      <Bar dataKey="threshold" name="Screening Threshold" fill="#94a3b8" radius={[4, 4, 0, 0]} opacity={0.6} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="hc-factors-empty">
                  <Info size={28} />
                  <h4>No Threshold-Gauged Parameters Provided</h4>
                  <p>Provide solar radiation, humidity, built-up coverage, or vegetation percentage to view threshold comparison.</p>
                </div>
              )}

              <div className="hc-threshold-legend">
                <span className="hc-leg-item"><span className="hc-leg-dot red" /> Red: Parameter crosses heat-amplifying threshold</span>
                <span className="hc-leg-item"><span className="hc-leg-dot green" /> Green: Parameter within baseline thermal range</span>
                <span className="hc-leg-item"><span className="hc-leg-dot slate" /> Slate: Benchmark threshold value</span>
              </div>
            </section>
          )}

          {/* ── Tab 3: Atmospheric Profile Chart ── */}
          {activeTab === 'profile' && (
            <section className="hc-card hc-section-card">
              <div className="hc-card-header">
                <div>
                  <h3 className="hc-card-title">Provider Weather Profile — {currentCity.name}</h3>
                  <p className="hc-card-subtitle">
                    Open-Meteo weather-grid estimates for the selected city coordinates; these are not street-level sensor measurements.
                  </p>
                </div>
              </div>

              {weatherProfileData.length > 0 ? (
                <div className="hc-chart-container" style={{ height: 280 }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={weatherProfileData}
                      layout="vertical"
                      margin={{ top: 15, right: 30, left: 80, bottom: 15 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" opacity={0.2} horizontal={false} />
                      <XAxis type="number" tick={{ fontSize: 11, fill: 'currentColor' }} />
                      <YAxis type="category" dataKey="parameter" tick={{ fontSize: 12, fill: 'currentColor' }} width={90} />
                      <Tooltip
                        formatter={(val, name, item) => [`${val} ${item.payload.unit}`, 'Provider Estimate']}
                      />
                      <Bar dataKey="value" name="Provider Estimate" radius={[0, 6, 6, 0]}>
                        {weatherProfileData.map((entry, index) => (
                          <Cell key={`wp-${index}`} fill={entry.color} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="hc-factors-empty">
                  <CloudSun size={28} />
                  <h4>No Live Weather Profile Available</h4>
                  <p>Sync provider weather to inspect available estimates.</p>
                </div>
              )}
            </section>
          )}

          {/* ── Tab 4: Attribution, Limitations & Data Integrity ── */}
          {activeTab === 'methodology' && (
            <section className="hc-card hc-section-card">
              <div className="hc-card-header">
                <div>
                  <h3 className="hc-card-title">Scientific Attribution Framework & Limitations</h3>
                  <p className="hc-card-subtitle">
                    Distinguishing provider estimates, physical measurements, and unmeasured variables in urban climatology.
                  </p>
                </div>
              </div>

              {/* Measurement Categorization Matrix */}
              <div className="hc-matrix-wrapper">
                <h4 className="hc-matrix-title">1. Measurement Categorization</h4>
                <div className="hc-matrix-grid">
                  <div className="hc-matrix-col direct">
                    <h5>Provider Weather Estimates</h5>
                    <ul>
                      <li><strong>Air Temperature &amp; Humidity:</strong> Provider grid estimates at the requested coordinates; not street-level sensor readings.</li>
                      <li><strong>Wind &amp; Precipitation:</strong> Provider estimates; direct local measurements are not connected.</li>
                    </ul>
                  </div>

                  <div className="hc-matrix-col derived">
                    <h5>Derived Calculations</h5>
                    <ul>
                      <li><strong>Apparent Temperature:</strong> Steadman physiological heat stress formula</li>
                      <li><strong>Heat Index:</strong> NOAA biometeorological formula</li>
                    </ul>
                  </div>

                  <div className="hc-matrix-col heuristic">
                    <h5>Screening Heuristics</h5>
                    <ul>
                      <li><strong>Built-up Surface:</strong> Rough impervious ratio estimate</li>
                      <li><strong>Vegetation Canopy:</strong> NDVI / green space fraction estimate</li>
                      <li><strong>Traffic Activity:</strong> Anthropogenic waste heat proxy</li>
                    </ul>
                  </div>

                  <div className="hc-matrix-col unavailable">
                    <h5>Unavailable Data</h5>
                    <ul>
                      <li><strong>Sky View Factor (SVF):</strong> Urban canyon radiation geometry</li>
                      <li><strong>Surface Albedo:</strong> Direct surface solar reflectance</li>
                      <li><strong>Sensible Heat Flux:</strong> Micro-scale eddy covariance fluxes</li>
                    </ul>
                  </div>
                </div>
              </div>

              {/* Correlation vs Causation Explainer */}
              <div className="hc-callout-box">
                <AlertTriangle size={20} className="hc-callout-icon" />
                <div>
                  <h4 className="hc-callout-heading">Correlation vs. Causation Principle</h4>
                  <p className="hc-callout-text">
                    Observing elevated temperatures in high-density or low-vegetation neighborhoods does <strong>not</strong> prove that concrete, roads, or lack of trees directly caused the temperature difference. Urban microclimate variance involves complex boundary layer physics, elevation deltas, regional synoptic wind channeling, and temporal heat capacity (thermal inertia) that require high-resolution 3D microclimate modeling (such as ENVI-met or WRF-UCM) to establish formal causal attribution.
                  </p>
                </div>
              </div>

              {/* Model Status Disclosure */}
              <div className="hc-callout-box info">
                <Lightbulb size={20} className="hc-callout-icon" />
                <div>
                  <h4 className="hc-callout-heading">Model Status Disclosure</h4>
                  <p className="hc-callout-text">
                    This page implements an empirical <strong>rule-based expert screening system</strong>. UrbanHeatAI does <strong>not</strong> claim that a machine-learning or deep-learning model (such as neural networks, random forests, or SHAP attribution) generated these heat cause recommendations.
                  </p>
                </div>
              </div>
            </section>
          )}

          {/* ── Section 7: Unmeasured Variables Notice ── */}
          {results.unavailable_data && results.unavailable_data.length > 0 && (
            <div className="hc-card hc-unmeasured-card">
              <div className="hc-unmeasured-header">
                <Layers size={16} className="hc-unmeasured-icon" />
                <span className="hc-unmeasured-title">Unmeasured Variables in Current Evaluation:</span>
              </div>
              <p className="hc-unmeasured-body">
                The following inputs were not provided for this screening:{' '}
                <strong>{results.unavailable_data.join(', ')}</strong>. Unmeasured parameters introduce epistemic uncertainty; without observation data for these factors, their potential contribution to localized heating cannot be verified or ruled out.
              </p>
            </div>
          )}
        </>
      )}
    </div>
  )
}
