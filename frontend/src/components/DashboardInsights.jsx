import { useEffect, useState } from 'react'
import {
  Activity,
  AlertCircle,
  CheckCircle2,
  LoaderCircle,
  RefreshCw,
  ShieldAlert,
} from 'lucide-react'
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
import './DashboardInsights.css'

function ForecastPanel({ location }) {
  const { latitude, longitude } = location
  const [forecast, setForecast] = useState(null)
  const [error, setError] = useState('')
  const [refreshVersion, setRefreshVersion] = useState(0)
  const loading = forecast === null && !error

  useEffect(() => {
    const controller = new AbortController()
    const params = new URLSearchParams({
      latitude: String(latitude),
      longitude: String(longitude),
      hours: '24',
    })
    apiRequest(
      `/api/v1/forecast?${params.toString()}`,
      { signal: controller.signal },
    )
      .then((result) => {
        if (!controller.signal.aborted) setForecast(result)
      })
      .catch((requestError) => {
        if (requestError.name !== 'AbortError' && !controller.signal.aborted) {
          setError(requestError.message)
        }
      })
    return () => controller.abort()
  }, [latitude, longitude, refreshVersion])

  const points = Array.isArray(forecast?.points) ? forecast.points : []
  const chartData = points
    .filter((point) => Number.isFinite(Number(point.temperature_c)))
    .map((point) => {
      const date = new Date(point.time)
      return {
        time: Number.isNaN(date.getTime())
          ? '—'
          : new Intl.DateTimeFormat('en-IN', { hour: 'numeric' }).format(date),
        temperature: Number(point.temperature_c),
        feelsLike: Number.isFinite(Number(point.apparent_temperature_c))
          ? Number(point.apparent_temperature_c)
          : null,
      }
    })

  return (
    <section className="dashboard-widget dashboard-forecast" aria-labelledby="dashboard-forecast-title">
      <div className="dashboard-widget-heading">
        <div>
          <span className="dashboard-widget-eyebrow">PROVIDER FORECAST</span>
          <h2 id="dashboard-forecast-title">Next 24 hours</h2>
          <p>Hourly temperatures for {location.name}; values are from the forecast API.</p>
        </div>
        <button
          className="dashboard-widget-refresh"
          type="button"
          onClick={() => {
            setForecast(null)
            setError('')
            setRefreshVersion((version) => version + 1)
          }}
          disabled={loading}
          aria-label="Refresh hourly forecast"
        >
          {loading
            ? <LoaderCircle size={16} className="refresh-spinning" />
            : <RefreshCw size={16} />}
        </button>
      </div>

      {error && (
        <div className="dashboard-widget-error" role="alert">
          <AlertCircle size={17} />
          <span>Forecast unavailable: {error}</span>
        </div>
      )}

      {loading && chartData.length === 0 ? (
        <div className="dashboard-widget-loading">
          <LoaderCircle size={20} className="refresh-spinning" />
          <span>Loading provider forecast…</span>
        </div>
      ) : chartData.length > 0 ? (
        <div className="dashboard-forecast-chart">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData} margin={{ top: 8, right: 14, left: -18, bottom: 2 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--dashboard-chart-grid)" />
              <XAxis dataKey="time" tickLine={false} axisLine={false} minTickGap={28} />
              <YAxis tickLine={false} axisLine={false} unit="°" width={44} />
              <Tooltip />
              <Line
                type="monotone"
                dataKey="temperature"
                name="Temperature °C"
                stroke="#1785b3"
                strokeWidth={2.5}
                dot={false}
                connectNulls
              />
              <Line
                type="monotone"
                dataKey="feelsLike"
                name="Feels like °C"
                stroke="#ef914c"
                strokeWidth={2}
                dot={false}
                connectNulls
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      ) : !error ? (
        <div className="dashboard-widget-empty">The provider returned no hourly forecast points.</div>
      ) : null}
      <p className="dashboard-widget-footnote">
        Provider-supplied forecast; not an UrbanHeatAI machine-learning prediction.
      </p>
    </section>
  )
}

function HeatGuidancePanel({ location, weather }) {
  const [result, setResult] = useState({
    alert: null,
    recommendations: null,
    error: '',
    loading: true,
  })

  useEffect(() => {
    if (!Number.isFinite(weather.temperature) || !Number.isFinite(weather.humidity)) {
      return undefined
    }

    const controller = new AbortController()

    async function loadGuidance() {
      try {
        const riskParams = new URLSearchParams({
          temperature_c: String(weather.temperature),
          humidity_percent: String(weather.humidity),
          location_name: location.name,
        })
        const risk = await apiRequest(
          `/api/v1/heat-risk?${riskParams.toString()}`,
          { signal: controller.signal },
        )
        const shared = {
          temperature_c: weather.temperature,
          risk_level: risk.risk_level,
        }
        const [alertResult, recommendationResult] = await Promise.allSettled([
          apiRequest('/api/v1/alerts/generate', {
            method: 'POST',
            body: JSON.stringify({ ...shared, location_name: location.name }),
            signal: controller.signal,
          }),
          apiRequest('/api/v1/recommendations', {
            method: 'POST',
            body: JSON.stringify({
              ...shared,
              humidity_percent: weather.humidity,
            }),
            signal: controller.signal,
          }),
        ])

        if (controller.signal.aborted) return

        const failures = [alertResult, recommendationResult]
          .filter((item) => item.status === 'rejected')
          .map((item) => item.reason.message)

        setResult({
          alert: alertResult.status === 'fulfilled' ? alertResult.value : null,
          recommendations: recommendationResult.status === 'fulfilled'
            ? recommendationResult.value
            : null,
          error: failures.join(' '),
          loading: false,
        })
      } catch (requestError) {
        if (!controller.signal.aborted) {
          setResult({
            alert: null,
            recommendations: null,
            error: requestError.message,
            loading: false,
          })
        }
      }
    }

    loadGuidance()
    return () => controller.abort()
  }, [location.name, weather.temperature, weather.humidity])

  return (
    <section className="dashboard-widget" aria-labelledby="dashboard-guidance-title">
      <div className="dashboard-widget-heading">
        <div>
          <span className="dashboard-widget-eyebrow">RULE-BASED GUIDANCE</span>
          <h2 id="dashboard-guidance-title">Heat alerts & recommendations</h2>
          <p>Backend heat-risk and safety guidance for {location.name}.</p>
        </div>
        <ShieldAlert size={20} className="dashboard-widget-heading-icon" />
      </div>

      {!Number.isFinite(weather.temperature) || !Number.isFinite(weather.humidity) ? (
        <div className="dashboard-widget-empty">
          Current temperature and humidity are required for heat guidance.
        </div>
      ) : null}
      {result.loading &&
      Number.isFinite(weather.temperature) &&
      Number.isFinite(weather.humidity) && (
        <div className="dashboard-widget-loading">
          <LoaderCircle size={20} className="refresh-spinning" />
          <span>Assessing current conditions…</span>
        </div>
      )}

      {result.error &&
      Number.isFinite(weather.temperature) &&
      Number.isFinite(weather.humidity) && (
        <div className="dashboard-widget-error" role="alert">
          <AlertCircle size={17} />
          <span>Heat guidance unavailable: {result.error}</span>
        </div>
      )}

      {result.alert && (
        <div className={`dashboard-alert dashboard-alert-${String(result.alert.severity).toLowerCase()}`}>
          <div className="dashboard-alert-status">
            <CheckCircle2 size={16} />
            <strong>{result.alert.title}</strong>
            <span>{result.alert.severity}</span>
          </div>
          <p>{result.alert.message}</p>
          <p>{result.alert.recommendation}</p>
          <small>
            {result.alert.alert_required ? 'Precautionary alert generated' : 'No elevated alert indicated'}
            {' · '}Project rule-based guidance, not an official public-health warning.
          </small>
        </div>
      )}

      {result.recommendations && (
        <ul className="dashboard-recommendations">
          {[
            ...(result.recommendations.recommendations || []),
            ...(result.recommendations.additional_notes || []),
          ].map((recommendation) => <li key={recommendation}>{recommendation}</li>)}
        </ul>
      )}
    </section>
  )
}

function HeatCausePanel({ weather }) {
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!Number.isFinite(weather.temperature)) return undefined

    const controller = new AbortController()

    apiRequest('/api/v1/heat-causes/analyze', {
      method: 'POST',
      body: JSON.stringify({
        temperature_c: weather.temperature,
        ...(Number.isFinite(weather.humidity)
          ? { humidity_percent: weather.humidity }
          : {}),
      }),
      signal: controller.signal,
    })
      .then((analysis) => {
        if (!controller.signal.aborted) setResult(analysis)
      })
      .catch((requestError) => {
        if (requestError.name !== 'AbortError' && !controller.signal.aborted) {
          setError(requestError.message)
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false)
      })

    return () => controller.abort()
  }, [weather.temperature, weather.humidity])

  const causes = result?.possible_heat_contributors || []
  const unavailable = result?.unavailable_data || []

  return (
    <section className="dashboard-widget" aria-labelledby="dashboard-causes-title">
      <div className="dashboard-widget-heading">
        <div>
          <span className="dashboard-widget-eyebrow">AVAILABLE WEATHER DATA</span>
          <h2 id="dashboard-causes-title">Heat-cause analysis</h2>
          <p>Possible contributors screened from current provider estimates only.</p>
        </div>
        <Activity size={20} className="dashboard-widget-heading-icon" />
      </div>

      {loading && (
        <div className="dashboard-widget-loading">
          <LoaderCircle size={20} className="refresh-spinning" />
          <span>Checking available measurements…</span>
        </div>
      )}
      {error && (
        <div className="dashboard-widget-error" role="alert">
          <AlertCircle size={17} />
          <span>Cause analysis unavailable: {error}</span>
        </div>
      )}
      {!loading && !error && (
        <>
          {causes.length > 0 ? (
            <ul className="dashboard-cause-list">
              {causes.map((cause) => (
                <li key={cause.factor}>
                  <strong>{cause.factor}</strong>
                  <span>{cause.observation}</span>
                  <small>{cause.interpretation}</small>
                </li>
              ))}
            </ul>
          ) : (
            <p className="dashboard-widget-empty">
              No possible contributor was identified from the measurements provided.
            </p>
          )}
          {unavailable.length > 0 && (
            <p className="dashboard-widget-footnote">
              Not measured: {unavailable.join(', ')}. These are possible contributors, not confirmed causes.
            </p>
          )}
        </>
      )}
    </section>
  )
}

export default function DashboardInsights({ location, weather }) {
  return (
    <div className="dashboard-insights">
      <ForecastPanel
        key={`${location.latitude}-${location.longitude}`}
        location={location}
      />
      <HeatGuidancePanel
        key={`guidance-${location.latitude}-${location.longitude}-${weather.temperature}-${weather.humidity}`}
        location={location}
        weather={weather}
      />
      <HeatCausePanel
        key={`causes-${location.latitude}-${location.longitude}-${weather.temperature}-${weather.humidity}`}
        weather={weather}
      />
    </div>
  )
}
