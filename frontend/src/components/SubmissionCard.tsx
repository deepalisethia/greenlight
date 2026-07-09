import { Link } from 'react-router-dom'
import type { SubmissionListItem } from '../types'

function formatDate(iso?: string): string {
  if (!iso) return '—'
  return new Date(iso).toLocaleDateString('en-US', {
    month: 'short', day: 'numeric', year: 'numeric',
  })
}

interface Props {
  submission: SubmissionListItem
}

export default function SubmissionCard({ submission: s }: Props) {
  const statusClass = `card-verdict-bar status-${s.status ?? 'queued'}`

  return (
    <Link to={`/submissions/${s.submission_id}`} className="project-card">
      {/* Film slate */}
      <div className="card-slate">
        <div className="frame-tl" />
        <div className="frame-br" />

        {s.content_type && (
          <div className="slate-format">{s.content_type}</div>
        )}
        <div className="slate-title">{s.title}</div>

        <div className={statusClass} />
      </div>

      {/* Meta strip */}
      <div className="card-body">
        <div className="card-meta-left">
          {s.target_audience && (
            <div className="card-audience">{s.target_audience}</div>
          )}
          <div className="card-footer-row">
            {s.processing_tier && (
              <span className="card-tier">{s.processing_tier}</span>
            )}
            <span className={`status-dot ${s.status ?? 'queued'}`}>
              {s.status ?? 'queued'}
            </span>
          </div>
        </div>

        <div style={{ fontSize: 11, color: 'var(--muted)', whiteSpace: 'nowrap', flexShrink: 0 }}>
          {formatDate(s.created_at)}
        </div>
      </div>

    </Link>
  )
}
