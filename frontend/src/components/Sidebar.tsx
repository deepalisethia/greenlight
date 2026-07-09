import { NavLink } from 'react-router-dom'

const IconGrid = () => (
  <svg className="nav-icon" viewBox="0 0 16 16" fill="currentColor">
    <rect x="1" y="1" width="6" height="6" rx="1" />
    <rect x="9" y="1" width="6" height="6" rx="1" />
    <rect x="1" y="9" width="6" height="6" rx="1" />
    <rect x="9" y="9" width="6" height="6" rx="1" />
  </svg>
)

const IconFilm = () => (
  <svg className="nav-icon" viewBox="0 0 16 16" fill="currentColor">
    <path fillRule="evenodd" d="M1 3a1 1 0 011-1h12a1 1 0 011 1v10a1 1 0 01-1 1H2a1 1 0 01-1-1V3zm3 0v2H2V3h2zm8 0h2v2h-2V3zM2 7h2v2H2V7zm10 0h2v2h-2V7zM2 11h2v2H2v-2zm10 0h2v2h-2v-2zM5 3h6v10H5V3z" clipRule="evenodd" />
  </svg>
)

const IconChart = () => (
  <svg className="nav-icon" viewBox="0 0 16 16" fill="currentColor">
    <path d="M2 12h2V8H2v4zm3 0h2V5H5v7zm3 0h2V2H8v10zm3 0h2V7h-2v5z" />
  </svg>
)

export default function Sidebar() {
  return (
    <aside className="sidebar">
      <div className="sidebar-logo">
        <div className="logo-mark">
          <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
            <path d="M2.5 1.5L10.5 6L2.5 10.5V1.5Z" fill="white" />
          </svg>
        </div>
        <span className="logo-text">
          <em>GREEN</em>LIGHT
        </span>
      </div>

      <nav className="sidebar-nav">
        <div className="sb-label">Workspace</div>

        <NavLink
          to="/"
          end
          className={({ isActive }) => `nav-item${isActive ? ' active' : ''}`}
        >
          <IconGrid />
          Development Slate
        </NavLink>

        <NavLink
          to="/submissions"
          className={({ isActive }) => `nav-item${isActive ? ' active' : ''}`}
        >
          <IconFilm />
          All Projects
        </NavLink>

        <hr className="sb-divider" />
        <div className="sb-label">Reports</div>

        <span
          className="nav-item"
          style={{ opacity: 0.45, cursor: 'default', fontSize: 12 }}
        >
          <IconChart />
          Coverage Analytics
          <span style={{
            marginLeft: 'auto', fontSize: 8, fontWeight: 700,
            letterSpacing: '0.8px', textTransform: 'uppercase',
            color: '#555', border: '1px solid #333',
            borderRadius: 2, padding: '1px 5px',
          }}>
            SOON
          </span>
        </span>
      </nav>

      <div className="sidebar-footer">
        <strong>● AI-Powered</strong> Coverage Engine
        <br />Greenlight Studio v1.0
      </div>
    </aside>
  )
}
