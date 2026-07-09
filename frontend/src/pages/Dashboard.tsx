import { useCallback, useEffect, useMemo, useState } from 'react'
import { listSubmissions } from '../api/client'
import type { SubmissionListItem } from '../types'
import SubmissionCard from '../components/SubmissionCard'
import SubmissionForm from '../components/SubmissionForm'

type Filter = 'all' | 'processing' | 'completed' | 'failed'

const TABS: { key: Filter; label: string }[] = [
  { key: 'all',        label: 'All Projects' },
  { key: 'processing', label: 'In Review'    },
  { key: 'completed',  label: 'Covered'      },
  { key: 'failed',     label: 'Failed'       },
]

function computeStats(subs: SubmissionListItem[]) {
  return {
    total:      subs.length,
    inReview:   subs.filter(s => s.status === 'processing' || s.status === 'queued').length,
    covered:    subs.filter(s => s.status === 'completed').length,
    failed:     subs.filter(s => s.status === 'failed').length,
  }
}

export default function Dashboard() {
  const [submissions, setSubmissions] = useState<SubmissionListItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [filter, setFilter] = useState<Filter>('all')

  const load = useCallback(async () => {
    try {
      const data = await listSubmissions(60)
      setSubmissions(data)
      setError(null)
    } catch {
      setError('Could not connect to the API. Is the backend running on port 8000?')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  const visible = useMemo(() => {
    if (filter === 'all') return submissions
    if (filter === 'processing') return submissions.filter(s => s.status === 'processing' || s.status === 'queued')
    return submissions.filter(s => s.status === filter)
  }, [submissions, filter])

  const stats = computeStats(submissions)

  return (
    <div>
      {/* Page header */}
      <div style={{ marginBottom: 22 }}>
        <h1 style={{ fontSize: 20, fontWeight: 700, letterSpacing: '-0.2px' }}>
          Development Slate
        </h1>
        <p style={{ fontSize: 12, color: 'var(--muted)', marginTop: 3, letterSpacing: '0.1px' }}>
          AI-assisted script coverage · Character intelligence · Story evaluation
        </p>
      </div>

      {/* Stats */}
      <div className="stats-row">
        <div className="stat-card total">
          <div className="stat-number">{stats.total}</div>
          <div className="stat-label">Total Projects</div>
        </div>
        <div className="stat-card review">
          <div className="stat-number">{stats.inReview}</div>
          <div className="stat-label">In Review</div>
        </div>
        <div className="stat-card rec">
          <div className="stat-number">{stats.covered}</div>
          <div className="stat-label">Covered</div>
        </div>
        <div className="stat-card passed">
          <div className="stat-number">{stats.failed}</div>
          <div className="stat-label">Failed</div>
        </div>
      </div>

      {/* Submit form */}
      <SubmissionForm onCreated={load} />

      {/* Filter tabs */}
      <div style={{ marginBottom: 4 }}>
        <div className="section-row" style={{ marginBottom: 0 }}>
          <div className="filter-tabs">
            {TABS.map(t => (
              <button
                key={t.key}
                className={`filter-tab${filter === t.key ? ' active' : ''}`}
                onClick={() => setFilter(t.key)}
              >
                {t.label}
                {t.key !== 'all' && (
                  <span style={{
                    marginLeft: 5,
                    fontSize: 10,
                    color: filter === t.key ? 'var(--red)' : 'var(--muted)',
                  }}>
                    {t.key === 'processing'
                      ? stats.inReview
                      : t.key === 'completed'
                      ? stats.covered
                      : stats.failed}
                  </span>
                )}
              </button>
            ))}
          </div>
          <button className="btn btn-ghost" onClick={load} style={{ marginBottom: 1 }}>
            ↻ Refresh
          </button>
        </div>
      </div>

      {/* Grid */}
      {loading && (
        <div className="state-center">
          <div className="spinner" />
          <span className="state-text">Loading development slate…</span>
        </div>
      )}

      {!loading && error && (
        <div className="state-center">
          <span className="state-icon">⚠</span>
          <span className="state-title">Connection Error</span>
          <span className="state-text">{error}</span>
          <button className="btn btn-secondary" onClick={load} style={{ marginTop: 8 }}>
            Try again
          </button>
        </div>
      )}

      {!loading && !error && visible.length === 0 && (
        <div className="state-center">
          <span className="state-icon">🎬</span>
          <span className="state-title">
            {filter === 'all' ? 'No projects in the slate' : `No projects with status: ${filter}`}
          </span>
          <span className="state-text">
            {filter === 'all'
              ? 'Submit your first project above to begin AI-powered coverage.'
              : 'Try a different filter or submit a new project.'}
          </span>
        </div>
      )}

      {!loading && !error && visible.length > 0 && (
        <div className="project-grid">
          {visible.map(s => (
            <SubmissionCard key={s.submission_id} submission={s} />
          ))}
        </div>
      )}
    </div>
  )
}
