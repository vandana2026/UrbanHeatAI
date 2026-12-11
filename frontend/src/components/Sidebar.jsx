import React from 'react';
import { CloudSun, X, Sun, Moon } from 'lucide-react';

/** Sidebar (navigation) shared component */
export default function Sidebar({
  navigationSections,
  activePage,
  handleNavigation,
  sidebarOpen,
  setSidebarOpen,
  toggleDarkMode,
  darkMode,
  weather,
}) {
  return (
    <aside id="app-sidebar" className={`sidebar ${sidebarOpen ? 'sidebar-open' : ''}`}>
      <div className="brand">
        <div className="brand-icon">
          <CloudSun size={25} />
        </div>

        <div className="brand-text">
          <h2>
            UrbanHeat<span>AI</span>
          </h2>
          <p>CLIMATE INTELLIGENCE</p>
        </div>

        <button
          className="mobile-close"
          onClick={() => setSidebarOpen(false)}
          aria-label="Close navigation"
        >
          <X size={20} />
        </button>
      </div>

      <nav className="navigation" aria-label="Main navigation">
        {navigationSections.map((section) => (
          <div className="navigation-section" key={section.label}>
            <div className="sidebar-label">{section.label}</div>
            {section.items.map(({ label, page, icon: Icon }) => (
              <button
                key={label}
                className={`nav-item ${activePage === page ? 'active' : ''}`}
                onClick={() => handleNavigation(page)}
                aria-current={activePage === page ? 'page' : undefined}
                aria-label={label}
                title={label}
              >
                <Icon size={18} strokeWidth={1.8} />
                <span>{label}</span>
              </button>
            ))}
          </div>
        ))}
      </nav>

      <div className="sidebar-bottom">
        <div className="system-card">
          <div className="system-status">
            <span className={`status-dot ${weather ? 'connected' : ''}`} />
            <span>
              {weather ? 'Weather API connected' : 'Checking weather API'}
            </span>
          </div>
          <p>
            {weather
              ? 'Live weather data loaded from the backend.'
              : 'Waiting for the weather API response.'}
          </p>
        </div>

        <button
          className="theme-toggle"
          onClick={toggleDarkMode}
          aria-label={darkMode ? 'Switch to light mode' : 'Switch to dark mode'}
          aria-pressed={darkMode}
          title={darkMode ? 'Switch to light mode' : 'Switch to dark mode'}
        >
          {darkMode ? <Sun size={18} /> : <Moon size={18} />}
          <span>{darkMode ? 'Light mode' : 'Dark mode'}</span>
          <span className={`theme-switch ${darkMode ? 'theme-switch-on' : ''}`} aria-hidden="true" />
        </button>

        <div className="profile">
          <div className="profile-avatar">UH</div>
          <div className="profile-info">
            <strong>UrbanHeatAI User</strong>
            <span>Climate Analyst</span>
          </div>
          <span className="profile-chevron" aria-hidden="true">•••</span>
        </div>
      </div>
    </aside>
  );
}
