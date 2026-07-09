import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { getSubmission, getSimilarSubmissions } from '../api/client'
import type { Submission, SimilarSubmission } from '../types'
import AnalysisPanel from '../components/AnalysisPanel'
import GreenlightBadge from '../components/GreenlightBadge'
import SimilarPanel from '../components/SimilarPanel'

function formatDate(iso?: string): string {
  if (!iso) return '—'
  return new Date(iso).toLocaleDateString('en-US', {
    month: 'long', day: 'numeric', year: 'numeric',
  })
}

const POLL_MS = 2500

export default function SubmissionDetail() {
  const { id } = useParams<{ id: string }>()
  const [submission, setSubmission] = useState<Submission | null>(null)
  const [similar, setSimilar] = useState<SimilarSubmission[]>([])
  const [loadingSimilar, setLoadingSimilar] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null)

  useEffect(() => {
    if (!id) return

    const fetchAndMaybePoll = async () => {
      try {
        const data = await getSubmission(id)
        setSubmission(data)

        if (data.status === 'completed' || data.status === 'failed') {
          if (pollRef.current) { clearInterval(pollRef.current); pollRef.current = null }

          if (data.status === 'completed') {
            getSimilarSubmissions(id)
              .then(setSimilar)
              .catch(() => setSimilar([]))
              .finally(() => setLoadingSimilar(false))
          } else {
            setLoadingSimilar(false)
          }
        }
      } catch {
        setError('Submission not found.')
        if (pollRef.current) { clearInterval(pollRef.current); pollRef.current = null }
      }
    }

    fetchAndMaybePoll()

    pollRef.current = setInterval(async () => {
      try {
        const data = await getSubmission(id)
        setSubmission(data)
        if (data.status === 'completed' || data.status === 'failed') {
          clearInterval(pollRef.current!); pollRef.current = null
          if (data.status === 'completed') {
            getSimilarSubmissions(id)
              .then(setSimilar)
              .catch(() => setSimilar([]))
              .finally(() => setLoadingSimilar(false))
          } else {
            setLoadingSimilar(false)
          }
        }
      } catch { /* silently ignore poll errors */ }
    }, POLL_MS)

    return () => { if (pollRef.current) clearInterval(pollRef.current) }
  }, [id])

  if (error) {
    return (
      <div className="state-center">
        <span className="state-icon">⚠</span>
        <span className="state-title">Not Found</span>
        <span className="state-text">{error}</span>
        <Link to="/" className="btn btn-secondary" style={{ marginTop: 8 }}>
          ← Back to Slate
        </Link>
      </div>
    )
  }

  if (!submission) {
    return (
      <div className="state-center">
        <div className="spinner" />
        <span className="state-text">Loading coverage report…</span>
      </div>
    )
  }

  const isPending = submission.status === 'processing' || submission.status === 'queued'
  const rec = isPending ? 'in_review' : submission.analysis?.greenlight_recommendation ?? 'in_review'

  return (
    <div>
      {/* Coverage document header */}
      <div className="coverage-header">
        {/* Breadcrumb */}
        <div style={{
          fontSize: 10, letterSpacing: '0.5px', textTransform: 'uppercase',
          color: 'rgba(255,255,255,0.25)', marginBottom: 20,
          display: 'flex', alignItems: 'center', gap: 8,
        }}>
          <Link to="/" style={{ color: 'rgba(255,255,255,0.3)', transition: 'color 0.1s' }}>
            Development Slate
          </Link>
          <span>›</span>
          <span style={{ fontFamily: 'monospace', fontSize: 10 }}>
            {submission.submission_id}
          </span>
        </div>

        {/* Stamp */}
        <div className="cov-stamp">
          Greenlight Studio · Coverage Report
        </div>

        {/* Title + verdict */}
        <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 20, flexWrap: 'wrap' }}>
          <div style={{ flex: 1, minWidth: 0 }}>
            <h1 className="cov-title">{submission.title}</h1>
            <div className="cov-subtitle">
              {submission.content_type && (
                <span>{submission.content_type}</span>
              )}
              {submission.content_type && submission.target_audience && (
                <span className="cov-subtitle-dot">·</span>
              )}
              {submission.target_audience && (
                <span>{submission.target_audience}</span>
              )}
            </div>
          </div>
          <div style={{ flexShrink: 0 }}>
            <GreenlightBadge recommendation={rec} size="xl" />
          </div>
        </div>

        {/* Meta row */}
        <div className="cov-meta-row">
          <div className="cov-meta-pair">
            <span className="cov-meta-key">Submitted</span>
            <span className="cov-meta-val">{formatDate(submission.created_at)}</span>
          </div>
          {submission.processing_tier && (
            <div className="cov-meta-pair">
              <span className="cov-meta-key">Analysis Tier</span>
              <span className="cov-meta-val" style={{ textTransform: 'capitalize' }}>
                {submission.processing_tier}
              </span>
            </div>
          )}
          {submission.provider_used && (
            <div className="cov-meta-pair">
              <span className="cov-meta-key">Analyst</span>
              <span className="cov-meta-val">{submission.provider_used}</span>
            </div>
          )}
          <div className="cov-meta-pair">
            <span className="cov-meta-key">Status</span>
            <span className={`status-dot ${submission.status ?? 'queued'}`} style={{ color: 'rgba(255,255,255,0.55)' }}>
              {submission.status ?? 'queued'}
            </span>
          </div>
        </div>
      </div>

      {/* Two-column layout */}
      <div className="coverage-layout">
        {/* Left: analysis */}
        <div>
          {isPending && (
            <div className="processing-card">
              <div style={{ display: 'flex', justifyContent: 'center', marginBottom: 14 }}>
                <div className="spinner" style={{ width: 32, height: 32, borderWidth: 3 }} />
              </div>
              <div className="processing-label">Coverage In Progress</div>
              <p className="processing-sub">
                The AI is reviewing this submission. Analysis typically completes within 10–30 seconds.
              </p>
            </div>
          )}

          {submission.status === 'failed' && (
            <div className="processing-card">
              <div style={{ fontSize: 28, marginBottom: 12, opacity: 0.4 }}>✕</div>
              <div className="processing-label" style={{ color: 'var(--pass)' }}>
                Analysis Failed
              </div>
              <p className="processing-sub">
                The coverage could not be completed. Check server logs for details.
              </p>
            </div>
          )}

          {submission.status === 'completed' && submission.analysis && (
            <AnalysisPanel analysis={submission.analysis} />
          )}
        </div>

        {/* Right: related projects */}
        <div>
          <SimilarPanel items={similar} loading={isPending || loadingSimilar} />
        </div>
      </div>
    </div>
  )
}
