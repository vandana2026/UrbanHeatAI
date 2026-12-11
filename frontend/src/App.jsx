import { useCallback, useEffect, useRef, useState } from 'react'
import {
  Activity,
  Bell,
  CloudSun,
  Compass,
  FileText,
  Flame,
  History,
  Lightbulb,
  LayoutDashboard,
  Map,
  Settings,
  SlidersHorizontal,
  ShieldAlert,
  TrendingUp,
  Wind,
  MapPin,
  UserRound,
} from 'lucide-react'

import { apiRequest, apiUrl } from './api'
import { buildLocationSearchQuery } from './locationSearch'
import AnalysisWorkspace from './components/AnalysisWorkspace'
import DashboardView from './components/DashboardView'
import InteractiveHeatMap from './components/InteractiveHeatMap'
import LiveWeatherView from './components/LiveWeatherView'
import './App.css';
import Header from './components/Header';
import Sidebar from './components/Sidebar';
const navigationSections = [
  {
    label: 'OVERVIEW',
    items: [
      { label: 'Dashboard', page: 'Dashboard', icon: LayoutDashboard },
      { label: 'Live Weather', page: 'Live Weather', icon: CloudSun },
      { label: 'Forecast', page: 'Forecast', icon: TrendingUp },
    ],
  },
  {
    label: 'MONITORING',
    items: [
      { label: 'Air Quality', page: 'Air Quality', icon: Wind },
      { label: 'Heat Risk', page: 'Heat Risk', icon: ShieldAlert },
      { label: 'Heat Map', page: 'Heat Map', icon: Map },
      { label: 'Cool Zones', page: 'Cool Zones', icon: Compass },
      { label: 'Micro-Climate', page: 'Micro-Climate', icon: Activity },
      { label: 'Heat Cause Analysis', page: 'Heat Cause Analysis', icon: Flame },
    ],
  },
  {
    label: 'INSIGHTS',
    items: [
      { label: 'Historical Trends', page: 'Historical Trends', icon: History },
      { label: 'Location Comparison', page: 'City Comparison', icon: MapPin },
      { label: 'Reports & Export', page: 'Reports & Export', icon: FileText },
      { label: 'Heat Alerts', page: 'Heat Alerts', icon: Bell },
      { label: 'Recommendations', page: 'Recommendations', icon: Lightbulb },
    ],
  },
  {
    label: 'WORKSPACE',
    items: [
      { label: 'Preferences', page: 'Preferences', icon: SlidersHorizontal },
      { label: 'Settings', page: 'Settings', icon: Settings },
      { label: 'Profile & Settings', page: 'Profile & Settings', icon: UserRound },
    ],
  },
]

function toFiniteNumber(value) {
  if (value === null || value === undefined || value === '') return null
  const number = Number(value)
  return Number.isFinite(number) ? number : null
}

const LOCATION_STORAGE_KEY = 'urbanheat-selected-location'

function isValidLocation(location) {
  const latitude = toFiniteNumber(location?.latitude)
  const longitude = toFiniteNumber(location?.longitude)
  return Boolean(
    typeof location?.name === 'string'
    && location.name.trim()
    && latitude !== null
    && latitude >= -90
    && latitude <= 90
    && longitude !== null
    && longitude >= -180
    && longitude <= 180,
  )
}

function getInitialLocation() {
  const defaultLocation = {
    name: 'Gwalior',
    admin1: 'Madhya Pradesh',
    admin2: 'Gwalior district',
    country: 'India',
    country_code: 'IN',
    latitude: 26.2183,
    longitude: 78.1828,
  }
  try {
    const stored = JSON.parse(window.localStorage.getItem(LOCATION_STORAGE_KEY) || 'null')
    return isValidLocation(stored)
      ? { ...defaultLocation, ...stored, latitude: Number(stored.latitude), longitude: Number(stored.longitude) }
      : defaultLocation
  } catch {
    return defaultLocation
  }
}

function App() {
  const [activePage, setActivePage] = useState('Dashboard')
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)
  const [darkMode, setDarkMode] = useState(false)

  const [weather, setWeather] = useState(null)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState('')
  const [lastUpdated, setLastUpdated] = useState(null)

  const [selectedLocation, setSelectedLocation] = useState(getInitialLocation)

  const [searchQuery, setSearchQuery] = useState('')
  const [searchResults, setSearchResults] = useState([])
  const [searchingLocations, setSearchingLocations] = useState(false)
  const [searchError, setSearchError] = useState('')
  const [searchScopeMessage, setSearchScopeMessage] = useState('')
  const [searchingOpenStreetMap, setSearchingOpenStreetMap] = useState(false)
  const [openStreetMapSearchError, setOpenStreetMapSearchError] = useState('')
  const [openStreetMapSearchComplete, setOpenStreetMapSearchComplete] = useState(false)
  const [openStreetMapSearchFound, setOpenStreetMapSearchFound] = useState(false)
  const weatherRequestId = useRef(0)
  const weatherRequestController = useRef(null)
  const openStreetMapRequestId = useRef(0)
  const openStreetMapRequestController = useRef(null)

  useEffect(() => {
    try {
      window.localStorage.setItem(LOCATION_STORAGE_KEY, JSON.stringify(selectedLocation))
    } catch (storageError) {
      console.warn('Unable to persist the selected location in this browser.', storageError)
    }
  }, [selectedLocation])

  const fetchWeather = useCallback(
    async (location = selectedLocation, manual = false) => {
      if (
        !location ||
        !Number.isFinite(Number(location.latitude)) ||
        !Number.isFinite(Number(location.longitude))
      ) {
        setError('Please select a valid location.')
        setLoading(false)
        setRefreshing(false)
        return
      }

      const requestId = ++weatherRequestId.current
      weatherRequestController.current?.abort()
      const controller = new AbortController()
      weatherRequestController.current = controller

      if (manual) {
        setRefreshing(true)
      } else {
        setLoading(true)
      }

      setError('')

      try {
        const params = new URLSearchParams({
          latitude: String(location.latitude),
          longitude: String(location.longitude),
        })
        const result = await apiRequest(
          `/api/v1/weather/current?${params.toString()}`,
          {
            headers: { Accept: 'application/json' },
            signal: controller.signal,
          },
        )
        if (requestId !== weatherRequestId.current) return

        const current = result?.data?.current
        const apiLocation = result?.data?.location
        const temperature = toFiniteNumber(current?.temperature_c)

        if (temperature === null) {
          throw new Error('The API did not return valid weather data.')
        }

        setWeather({
          temperature,
          feelsLike: toFiniteNumber(current.apparent_temperature_c),
          humidity: toFiniteNumber(current.relative_humidity_percent),
          windSpeed: toFiniteNumber(current.wind_speed_kmh),
          windDirection: toFiniteNumber(current.wind_direction_degrees),
          windGusts: toFiniteNumber(current.wind_gusts_kmh),
          dewPoint: toFiniteNumber(current.dew_point_c),
          uvIndex: toFiniteNumber(current.uv_index),
          precipitation: toFiniteNumber(current.precipitation_mm),
          observationTime: current.time,
          latitude: Number(apiLocation?.latitude ?? location.latitude),
          longitude: Number(apiLocation?.longitude ?? location.longitude),
          timezone: apiLocation?.timezone ?? 'Local timezone',
          elevationM: toFiniteNumber(apiLocation?.elevation_m),
          provider: result?.provider ?? 'Weather API',
        })

        setLastUpdated(new Date())
      } catch (err) {
        if (err.name !== 'AbortError' && requestId === weatherRequestId.current) {
          setError(
            `${err.message}. Check that the FastAPI backend is running and reachable at ${apiUrl('/health')}.`,
          )
        }
      } finally {
        if (requestId === weatherRequestId.current) {
          setLoading(false)
          setRefreshing(false)
          weatherRequestController.current = null
        }
      }
    },
    [selectedLocation],
  )

  useEffect(() => {
    const initialRequest = window.setTimeout(() => {
      fetchWeather(selectedLocation)
    }, 0)

    const timer = window.setInterval(() => {
      fetchWeather(selectedLocation, true)
    }, 5 * 60 * 1000)

    return () => {
      window.clearTimeout(initialRequest)
      window.clearInterval(timer)
    }
  }, [selectedLocation, fetchWeather])

  useEffect(() => {
    const query = searchQuery.trim()

    if (query.length < 2) return

    const searchContext = buildLocationSearchQuery(query, selectedLocation)
    const controller = new AbortController()

    const timer = window.setTimeout(async () => {
      setSearchingLocations(true)
      setSearchError('')
      setSearchScopeMessage('')

      try {
        const requestSearch = async (name) => {
          const params = new URLSearchParams({ name })
          return apiRequest(
            `/api/v1/geocoding/search?${params.toString()}`,
            {
              headers: { Accept: 'application/json' },
              signal: controller.signal,
            },
          )
        }
        const validResults = (result) => (result.results ?? []).filter((location) =>
          isValidLocation(location)
          && (!location.country_code || location.country_code.toUpperCase() === 'IN'),
        )

        let results = []
        let providerUnavailable = false
        let scopeMessage = ''
        let areaSearchError = null

        if (searchContext.usesSelectedArea) {
          try {
            const areaResult = await requestSearch(searchContext.query)
            if (controller.signal.aborted) return
            results = validResults(areaResult)
            providerUnavailable = Boolean(areaResult.provider_errors?.length)
          } catch (err) {
            if (err.name === 'AbortError' || controller.signal.aborted) return
            areaSearchError = err
          }

          if (results.length) {
            scopeMessage = `Showing matches within ${searchContext.scopeLabel}. Add a district or state to search another area.`
          } else {
            try {
              const globalResult = await requestSearch(query)
              if (controller.signal.aborted) return
              results = validResults(globalResult)
              providerUnavailable = providerUnavailable || Boolean(globalResult.provider_errors?.length)
              scopeMessage = areaSearchError
                ? `The selected-area search failed. Showing India-wide matches; verify each result's district and state.`
                : results.length
                  ? `No verified match in ${searchContext.scopeLabel}. Showing India-wide matches; verify the district and state before selecting.`
                  : `No match found in ${searchContext.scopeLabel} or the India-wide catalogs. No coordinates were guessed.`
            } catch (err) {
              if (err.name === 'AbortError' || controller.signal.aborted) return
              setSearchResults([])
              setSearchError(
                areaSearchError
                  ? `Selected-area and India-wide searches failed: ${err.message || areaSearchError.message}`
                  : err.message || 'Unable to search locations.',
              )
              return
            }
          }
        } else {
          const result = await requestSearch(searchContext.query)
          if (controller.signal.aborted) return
          results = validResults(result)
          providerUnavailable = Boolean(result.provider_errors?.length)
        }

        if (controller.signal.aborted) return
        setSearchResults(results)
        setSearchScopeMessage(scopeMessage)
        setSearchError(
          providerUnavailable
            ? 'Live geocoding is unavailable; showing matching local gazetteer results.'
            : '',
        )
      } catch (err) {
        if (err.name !== 'AbortError') {
          setSearchResults([])
          setSearchError(err.message || 'Unable to search locations.')
        }
      } finally {
        if (!controller.signal.aborted) {
          setSearchingLocations(false)
        }
      }
    }, 350)

    return () => {
      window.clearTimeout(timer)
      controller.abort()
    }
  }, [searchQuery, selectedLocation])

  function selectLocation(location) {
    const latitude = Number(location.latitude)
    const longitude = Number(location.longitude)
    if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) {
      setSearchError('The selected result does not contain valid coordinates.')
      return
    }

    weatherRequestId.current += 1
    weatherRequestController.current?.abort()
    weatherRequestController.current = null
    openStreetMapRequestId.current += 1
    openStreetMapRequestController.current?.abort()
    openStreetMapRequestController.current = null
    setWeather(null)
    setLastUpdated(null)
    setError('')
    setLoading(true)
    setRefreshing(false)
    setSelectedLocation({
      name: location.name,
      display_name: location.display_name || [
        location.name,
        location.admin3,
        location.admin2,
        location.admin1,
        location.country || 'India',
      ].filter(Boolean).join(', '),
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
      population: toFiniteNumber(location.population),
      elevation: toFiniteNumber(location.elevation),
      timezone: location.timezone || '',
      latitude,
      longitude,
    })

    setSearchQuery('')
    setSearchResults([])
    setSearchError('')
    setSearchScopeMessage('')
    setOpenStreetMapSearchError('')
    setOpenStreetMapSearchComplete(false)
    setOpenStreetMapSearchFound(false)
  }

  function updateSearchQuery(event) {
    const query = event.target.value
    openStreetMapRequestId.current += 1
    openStreetMapRequestController.current?.abort()
    openStreetMapRequestController.current = null
    setSearchQuery(query)
    setSearchResults([])
    setSearchError('')
    setSearchScopeMessage('')
    setOpenStreetMapSearchError('')
    setOpenStreetMapSearchComplete(false)
    setOpenStreetMapSearchFound(false)
    setSearchingLocations(query.trim().length >= 2)
    setSearchingOpenStreetMap(false)
    if (query.trim().length < 2) {
      setSearchingLocations(false)
    }
  }

  async function searchOpenStreetMap() {
    const query = searchQuery.trim()
    if (query.length < 2) return

    const searchContext = buildLocationSearchQuery(query, selectedLocation)
    const requestId = ++openStreetMapRequestId.current
    openStreetMapRequestController.current?.abort()
    const controller = new AbortController()
    openStreetMapRequestController.current = controller
    setSearchingOpenStreetMap(true)
    setOpenStreetMapSearchError('')
    setOpenStreetMapSearchComplete(false)
    setOpenStreetMapSearchFound(false)

    try {
      const params = new URLSearchParams({ name: searchContext.query })
      const result = await apiRequest(
        `/api/v1/geocoding/search/openstreetmap?${params.toString()}`,
        { signal: controller.signal },
      )
      if (requestId !== openStreetMapRequestId.current) return

      const osmResults = (result.results ?? []).filter((location) =>
        isValidLocation(location)
        && (!location.country_code || location.country_code.toUpperCase() === 'IN'),
      )
      setSearchResults((current) => {
        const seen = new Set(
          current.map((location) =>
            `${Number(location.latitude).toFixed(5)}:${Number(location.longitude).toFixed(5)}`,
          ),
        )
        return [
          ...current,
          ...osmResults.filter((location) => {
            const key = `${Number(location.latitude).toFixed(5)}:${Number(location.longitude).toFixed(5)}`
            if (seen.has(key)) return false
            seen.add(key)
            return true
          }),
        ]
      })
      setOpenStreetMapSearchFound(osmResults.length > 0)
      if (osmResults.length && searchContext.usesSelectedArea) {
        setSearchScopeMessage(
          `OpenStreetMap was searched within ${searchContext.scopeLabel}; other listed results may be India-wide matches.`,
        )
      }
      setOpenStreetMapSearchComplete(true)
    } catch (err) {
      if (err.name !== 'AbortError' && requestId === openStreetMapRequestId.current) {
        setOpenStreetMapSearchError(err.message || 'OpenStreetMap search failed.')
      }
    } finally {
      if (requestId === openStreetMapRequestId.current) {
        setSearchingOpenStreetMap(false)
        openStreetMapRequestController.current = null
      }
    }
  }

  function handleNavigation(label) {
    setActivePage(label)
    setSidebarOpen(false)
  }

  function toggleSidebar() {
    if (window.matchMedia('(max-width: 860px)').matches) {
      setSidebarOpen((value) => !value)
      return
    }

    setSidebarCollapsed((value) => !value)
  }

  function toggleDarkMode() {
    setDarkMode((value) => !value)
  }

  const isWeatherPage = activePage === 'Live Weather'

  return (
    <div className={`app-shell ${activePage === 'Heat Risk' ? 'heat-risk-shell' : ''} ${activePage === 'Heat Map' ? 'heat-map-shell' : ''} ${activePage === 'City Comparison' ? 'comparison-shell' : ''} ${darkMode ? 'dark-mode' : ''} ${sidebarCollapsed ? 'sidebar-collapsed' : ''}`}>
<Sidebar
  navigationSections={navigationSections}
  activePage={activePage}
  handleNavigation={handleNavigation}
  sidebarOpen={sidebarOpen}
  setSidebarOpen={setSidebarOpen}
  toggleDarkMode={toggleDarkMode}
  darkMode={darkMode}
  weather={weather}
/>

      {sidebarOpen && (
        <button
          className="sidebar-overlay"
          onClick={() => setSidebarOpen(false)}
          aria-label="Close sidebar"
        />
      )}

      <main className="main-area">
        {/*
          <div className="topbar-left">
            <button
              className="icon-button menu-button"
              onClick={toggleSidebar}
              aria-label="Toggle sidebar"
              aria-controls="app-sidebar"
              title="Toggle sidebar"
            >
              {sidebarCollapsed
                ? <PanelLeftOpen size={20} />
                : sidebarOpen
                  ? <X size={20} />
                  : <PanelLeftClose size={20} />}
            </button>

            <div className="breadcrumb">
              <span>Workspace</span>
              <span className="breadcrumb-divider">/</span>
              <strong>{activePage}</strong>
            </div>
          </div>

          <div className="topbar-actions">
            <div className="selected-location-chip" title={`${selectedLocation.name}${selectedLocation.admin1 ? `, ${selectedLocation.admin1}` : ''}`}>
              <MapPin size={16} />
              <span>
                <small>LOCATION</small>
                <strong>{selectedLocation.name}</strong>
              </span>
            </div>

            <div className="location-search">
              <label className="search-box">
                <Search size={18} />
                <input
                  type="search"
                  aria-label="Search Indian cities"
                  placeholder="Search Indian cities..."
                  value={searchQuery}
                  onChange={updateSearchQuery}
                  autoComplete="off"
                />
              </label>

              {searchQuery.trim().length >= 2 && (
                <div
                  id="location-search-results"
                  className="location-search-results"
                >
                  {searchingLocations && (
                    <div className="location-search-message">
                      Searching locations...
                    </div>
                  )}

                  {!searchingLocations && searchError && (
                    <div className="location-search-message location-search-error">
                      {searchError}
                    </div>
                  )}

                  {!searchingLocations &&
                    !searchError &&
                    searchResults.length === 0 && (
                      <div className="location-search-message">
                        No matching Indian locations found.
                      </div>
                    )}

                  {searchResults.map((location, index) => (
                    <button
                      key={`${location.latitude}-${location.longitude}-${index}`}
                      type="button"
                      className="location-search-option"
                      onClick={() => selectLocation(location)}
                    >
                      <MapPin size={16} />
                      <span>
                        <strong>{location.name}</strong>
                        <small>
                          {[location.admin2, location.admin1]
                            .filter(Boolean)
                            .join(', ')}
                        </small>
                      </span>
                    </button>
                  ))}
                </div>
              )}
            </div>

            <button
              className="icon-button topbar-theme-toggle"
              onClick={toggleDarkMode}
              aria-label="Toggle dark mode"
              title="Toggle dark mode"
              aria-pressed={darkMode}
            >
              {darkMode ? <Sun size={19} /> : <Moon size={19} />}
            </button>

            <button
              className="icon-button alerts-button"
              aria-label="Open heat alerts"
              title="Open heat alerts"
              onClick={() => handleNavigation('Heat Alerts')}
            >
              <Bell size={19} />
            </button>

            <button
              className="icon-button header-refresh-button"
              aria-label="Refresh weather"
              title="Refresh weather"
              onClick={() => fetchWeather(selectedLocation, true)}
              disabled={loading || refreshing}
            >
              <RefreshCw
                size={19}
                className={refreshing ? 'refresh-spinning' : ''}
              />
            </button>
          </div>
        */}
        <Header
          toggleSidebar={toggleSidebar}
          sidebarCollapsed={sidebarCollapsed}
          sidebarOpen={sidebarOpen}
          darkMode={darkMode}
          toggleDarkMode={toggleDarkMode}
          selectedLocation={selectedLocation}
          activePage={activePage}
          searchQuery={searchQuery}
          updateSearchQuery={updateSearchQuery}
          searchingLocations={searchingLocations}
          searchError={searchError}
          searchScopeMessage={searchScopeMessage}
          searchResults={searchResults}
          selectLocation={selectLocation}
          searchingOpenStreetMap={searchingOpenStreetMap}
          openStreetMapSearchError={openStreetMapSearchError}
          openStreetMapSearchComplete={openStreetMapSearchComplete}
          openStreetMapSearchFound={openStreetMapSearchFound}
          searchOpenStreetMap={searchOpenStreetMap}
          fetchingWeather={loading}
          refreshing={refreshing}
          handleNavigation={handleNavigation}
          fetchWeather={fetchWeather}
        />

        <div className={`dashboard-content ${activePage === 'Dashboard' ? 'dashboard-page-content' : ''} ${isWeatherPage ? 'live-weather-page-content' : ''} ${activePage === 'Heat Risk' ? 'heat-risk-page-content' : ''} ${activePage === 'Heat Map' ? 'heat-map-page-content' : ''} ${activePage === 'City Comparison' ? 'comparison-page-content' : ''}`}>
          {activePage === 'Dashboard' && (
            <DashboardView
              location={selectedLocation}
              weather={weather}
              loading={loading}
              refreshing={refreshing}
              onRefresh={() => fetchWeather(selectedLocation, true)}
              lastUpdated={lastUpdated}
              onSelectLocation={selectLocation}
              onNavigate={handleNavigation}
            />
          )}

          {isWeatherPage && (
            <LiveWeatherView
              location={selectedLocation}
              weather={weather}
              loading={loading}
              refreshing={refreshing}
              error={error}
              lastUpdated={lastUpdated}
              onRefresh={() => fetchWeather(selectedLocation, true)}
              onNavigate={handleNavigation}
            />
          )}

          {activePage === 'Heat Map' && (
            <InteractiveHeatMap
              selectedLocation={selectedLocation}
              onSelectLocation={selectLocation}
            />
          )}

          {activePage !== 'Dashboard' &&
            activePage !== 'Live Weather' &&
            activePage !== 'Heat Map' && (
              <AnalysisWorkspace
                activePage={activePage}
                selectedLocation={selectedLocation}
                weather={weather}
                darkMode={darkMode}
                toggleDarkMode={toggleDarkMode}
                onSelectLocation={selectLocation}
                onRefreshWeather={() => fetchWeather(selectedLocation, true)}
                key={activePage === 'Micro-Climate'
                  ? activePage
                  : `${activePage}-${selectedLocation.latitude}-${selectedLocation.longitude}`}
              />
            )}

          <footer className="dashboard-footer">
            <span>UrbanHeatAI</span>
            <span>Live weather · Rule-based heat analysis · No ML model</span>
          </footer>
        </div>
      </main>
    </div>
  )
}

export default App