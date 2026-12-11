import React from 'react';
import {
  Sun,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  X,
  Search,
  MapPin,
  Bell,
  RefreshCw,
} from 'lucide-react';

/** Header (topbar) shared component */
export default function Header({
  darkMode,
  toggleDarkMode,
  toggleSidebar,
  sidebarCollapsed,
  sidebarOpen,
  activePage,
  selectedLocation,
  searchQuery,
  updateSearchQuery,
  searchingLocations,
  searchError,
  searchScopeMessage,
  searchResults,
  selectLocation,
  searchingOpenStreetMap,
  openStreetMapSearchError,
  openStreetMapSearchComplete,
  openStreetMapSearchFound,
  searchOpenStreetMap,
  fetchingWeather,
  refreshing,
  handleNavigation,
  fetchWeather,
}) {
  return (
    <header className={`topbar ${['Dashboard', 'Live Weather', 'Heat Risk', 'Heat Map'].includes(activePage) ? 'compact-topbar' : ''} ${activePage === 'Heat Risk' ? 'heat-risk-page-topbar' : ''} ${activePage === 'Heat Map' ? 'heat-map-page-topbar' : ''} ${activePage === 'City Comparison' ? 'comparison-page-topbar' : ''}`}>
      <div className="topbar-left">
        <button
          className="icon-button menu-button"
          onClick={toggleSidebar}
          aria-label={sidebarCollapsed ? 'Expand sidebar' : sidebarOpen ? 'Close navigation' : 'Toggle navigation'}
          aria-controls="app-sidebar"
          title={sidebarCollapsed ? 'Expand sidebar' : 'Toggle navigation'}
        >
          {sidebarCollapsed
            ? <PanelLeftOpen size={20} />
            : sidebarOpen
            ? <X size={20} />
            : <PanelLeftClose size={20} />}
        </button>
      </div>

      <div className="breadcrumb">
        <span>Workspace</span>
        <span className="breadcrumb-divider">/</span>
        <strong>{activePage}</strong>
      </div>

      <div className="topbar-actions">
        <div className="selected-location-chip" title={selectedLocation.display_name || [selectedLocation.name, selectedLocation.admin3, selectedLocation.admin2, selectedLocation.admin1, selectedLocation.country].filter(Boolean).join(', ')}>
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
              aria-label="Search Indian cities and localities"
              placeholder="Search an Indian city, town or locality..."
              value={searchQuery}
              onChange={updateSearchQuery}
              autoComplete="off"
            />
          </label>
          {searchQuery.trim().length >= 2 && (
            <div id="location-search-results" className="location-search-results">
              {searchingLocations && (
                <div className="location-search-message">Searching locations...</div>
              )}
              {!searchingLocations && searchError && (
                <div className="location-search-message location-search-error">{searchError}</div>
              )}
              {!searchingLocations && searchScopeMessage && (
                <div className="location-search-message" role="status">
                  {searchScopeMessage}
                </div>
              )}
              {!searchingLocations && !searchError && !searchScopeMessage && searchResults.length === 0 && (
                <div className="location-search-message" role="status">
                  No matching location was found in the available catalogs. Try a nearby town or shorter name. No coordinates were guessed.
                </div>
              )}
              {openStreetMapSearchError && (
                <div className="location-search-message location-search-error" role="status">
                  {openStreetMapSearchError}
                </div>
              )}
              {openStreetMapSearchComplete
                && !openStreetMapSearchFound
                && !openStreetMapSearchError && (
                  <div className="location-search-message" role="status">
                    OpenStreetMap returned no matching settlement. No coordinates were guessed.
                  </div>
                )}
              {searchResults.map((location, idx) => (
                <button
                  key={`${location.identifier || ''}-${location.latitude}-${location.longitude}-${idx}`}
                  type="button"
                  className="location-search-option"
                  onClick={() => selectLocation(location)}
                >
                  <MapPin size={16} />
                  <span>
                    <strong>{location.name}</strong>
                    <small>
                      {[location.place_type, location.admin3, location.admin2, location.admin1, location.country]
                        .filter(Boolean).join(' · ')}
                    </small>
                    <small>
                      {`${Number(location.latitude).toFixed(4)}, ${Number(location.longitude).toFixed(4)}`}
                      {Number.isFinite(Number(location.population)) && Number(location.population) > 0
                        ? ` · Population ${Number(location.population).toLocaleString('en-IN')}`
                        : ''}
                      {location.source ? ` · Source: ${location.source}` : ''}
                    </small>
                  </span>
                </button>
              ))}
              {searchingOpenStreetMap ? (
                <div className="location-search-message" role="status">
                  Searching OpenStreetMap once…
                </div>
              ) : !searchingLocations && (
                <button
                  type="button"
                  className="location-search-option"
                  onClick={searchOpenStreetMap}
                  aria-label="Search OpenStreetMap for this place"
                >
                  <MapPin size={16} />
                  <span>
                    <strong>Search OpenStreetMap for more places</strong>
                    <small>Manual, rate-limited search · results may be incomplete</small>
                  </span>
                </button>
              )}
              {searchResults.some((location) => location.source?.includes('OpenStreetMap')) && (
                <div className="location-search-message">
                  © <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap contributors</a> · ODbL
                </div>
              )}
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
          disabled={fetchingWeather || refreshing}
        >
          <RefreshCw size={19} className={refreshing ? 'refresh-spinning' : ''} />
        </button>
      </div>
    </header>
  );
}
