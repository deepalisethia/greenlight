import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { createSubmission } from '../api/client'

const FORMATS = [
  'Feature Film', 'Short Film', 'Limited Series', 'TV Series',
  'Animated Feature', 'Animated Series', 'Documentary Feature',
  'Documentary Series', 'Commercial', 'Music Video',
]

interface Props {
  onCreated?: () => void
}

export default function SubmissionForm({ onCreated }: Props) {
  const navigate = useNavigate()
  const [open, setOpen] = useState(true)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [form, setForm] = useState({
    title: '',
    content: '',
    content_type: '',
    target_audience: '',
  })

  const set = (field: keyof typeof form) =>
    (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
      setForm(prev => ({ ...prev, [field]: e.target.value }))

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)

    if (form.content.trim().length < 20) {
      setError('Pitch / synopsis must be at least 20 characters.')
      return
    }

    setLoading(true)
    try {
      const result = await createSubmission({
        title: form.title.trim(),
        content: form.content.trim(),
        content_type: form.content_type || undefined,
        target_audience: form.target_audience || undefined,
      })
      onCreated?.()
      navigate(`/submissions/${result.submission_id}`)
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: unknown } } })
        ?.response?.data?.detail
      setError(
        typeof detail === 'string'
          ? detail
          : 'Submission failed. Please try again.',
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="form-panel">
      <div
        className={`form-panel-toggle${open ? ' open' : ''}`}
        onClick={() => setOpen(o => !o)}
      >
        <span className="form-panel-toggle-title">Submit for Coverage</span>
        <span className="form-toggle-icon">{open ? '−' : '+'}</span>
      </div>

      {open && (
        <form className="form-body" onSubmit={handleSubmit}>
          <div className="form-2col">
            <div className="form-group">
              <label className="form-label">Project Title *</label>
              <input
                className="form-input"
                value={form.title}
                onChange={set('title')}
                placeholder="e.g. Neon Frontier"
                maxLength={255}
                required
              />
            </div>
            <div className="form-group">
              <label className="form-label">Format</label>
              <select
                className="form-select"
                value={form.content_type}
                onChange={set('content_type')}
              >
                <option value="">Select format…</option>
                {FORMATS.map(f => <option key={f} value={f}>{f}</option>)}
              </select>
            </div>
          </div>

          <div className="form-group">
            <label className="form-label">Target Demographic</label>
            <input
              className="form-input"
              value={form.target_audience}
              onChange={set('target_audience')}
              placeholder="e.g. Adults 25–45, Families, Young Adults"
              maxLength={255}
            />
          </div>

          <div className="form-group">
            <label className="form-label">Pitch / Logline / Synopsis *</label>
            <textarea
              className="form-textarea"
              value={form.content}
              onChange={set('content')}
              placeholder="Enter the logline, one-pager, or full pitch. Minimum 20 characters."
              maxLength={10000}
              required
            />
            <span className="form-hint">{form.content.length} / 10,000 characters · Coverage will be generated automatically.</span>
          </div>

          {error && <div className="form-msg error">{error}</div>}

          <div className="form-actions">
            <span className="form-hint" style={{ fontSize: 11 }}>
              AI analysis · Character matching · Similarity search
            </span>
            <button className="btn btn-primary" type="submit" disabled={loading}>
              {loading ? (
                <>
                  <span className="spinner" style={{ width: 13, height: 13, borderWidth: 2 }} />
                  Submitting…
                </>
              ) : 'Submit for Coverage'}
            </button>
          </div>
        </form>
      )}
    </div>
  )
}
