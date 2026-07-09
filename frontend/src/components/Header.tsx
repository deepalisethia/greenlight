import { useState } from 'react'
import { useLocation } from 'react-router-dom'

const PAGE_TITLES: Record<string, string> = {
  '/': 'Development Slate',
  '/submissions': 'All Projects',
}

export default function Header() {
  const [query, setQuery] = useState('')
  const location = useLocation()
  const title = PAGE_TITLES[location.pathname] ?? 'Coverage Report'

  return (
    <header className="top-header">
      <span className="header-breadcrumb">
        <span style={{ letterSpacing: '0.5px', fontSize: 10, fontWeight: 600 }}>
          GREENLIGHT STUDIO
        </span>
        <svg width="5" height="8" viewBox="0 0 5 8" fill="none" style={{ opacity: 0.3 }}>
          <path d="M1 1l3 3-3 3" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" />
        </svg>
      </span>
      <span className="header-breadcrumb-title">{title}</span>

      <div className="header-divider-v" />

      <form
        className="header-search"
        onSubmit={e => { e.preventDefault() }}
      >
        <svg className="search-icon" viewBox="0 0 16 16" fill="currentColor">
          <path fillRule="evenodd" d="M6.5 2a4.5 4.5 0 100 9 4.5 4.5 0 000-9zM1 6.5a5.5 5.5 0 1110.006 3.07l3.462 3.461a.75.75 0 01-1.061 1.061l-3.462-3.46A5.5 5.5 0 011 6.5z" clipRule="evenodd" />
        </svg>
        <input
          value={query}
          onChange={e => setQuery(e.target.value)}
          placeholder="Search projects…"
          type="search"
        />
      </form>

      <div className="header-spacer" />

      <span className="header-badge">Internal · Story Dept</span>
    </header>
  )
}
