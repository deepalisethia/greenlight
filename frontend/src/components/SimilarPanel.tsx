import { Link } from 'react-router-dom'
import type { SimilarSubmission } from '../types'

function stableGradient(id: string): string {
  const GRADIENTS = [
    'radial-gradient(ellipse at 30% 40%, #0D1520 0%, #050505 100%)',
    'radial-gradient(ellipse at 70% 30%, #150A20 0%, #050505 100%)',
    'radial-gradient(ellipse at 50% 60%, #0A1508 0%, #050505 100%)',
    'radial-gradient(ellipse at 60% 40%, #201005 0%, #050505 100%)',
    'radial-gradient(ellipse at 30% 70%, #081520 0%, #050505 100%)',
  ]
  let h = 0
  for (let i = 0; i < id.length; i++) h = (h * 31 + id.charCodeAt(i)) >>> 0
  return GRADIENTS[h % GRADIENTS.length]
}

interface Props {
  items: SimilarSubmission[]
  loading: boolean
}

export default function SimilarPanel({ items, loading }: Props) {
  return (
    <div className="related-panel">
      <div className="related-head">Related Projects</div>

      {loading && (
        <div className="state-center" style={{ padding: '28px 16px' }}>
          <div className="spinner" />
        </div>
      )}

      {!loading && items.length === 0 && (
        <div className="state-center" style={{ padding: '28px 16px' }}>
          <span className="state-icon">🎬</span>
          <span className="state-text" style={{ fontSize: 12 }}>
            No related projects in the library yet.
          </span>
        </div>
      )}

      {!loading && items.map(item => (
        <Link
          key={item.submission_id}
          to={`/submissions/${item.submission_id}`}
          className="related-item"
        >
          <div
            className="related-slate"
            style={{ background: stableGradient(item.submission_id) }}
          >
            {item.title.slice(0, 2).toUpperCase()}
          </div>
          <div className="related-info">
            <div className="related-title">{item.title}</div>
            {item.content_type && (
              <div style={{ fontSize: 9, color: 'var(--muted)', textTransform: 'uppercase', letterSpacing: '0.7px', marginBottom: 4 }}>
                {item.content_type}
              </div>
            )}
            <div className="related-score-row">
              <span className="related-pct">
                {Math.round(item.similarity_score * 100)}% match
              </span>
              <div className="related-bar">
                <div
                  className="related-bar-fill"
                  style={{ width: `${Math.max(0, Math.min(100, item.similarity_score * 100))}%` }}
                />
              </div>
            </div>
          </div>
        </Link>
      ))}
    </div>
  )
}
