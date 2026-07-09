import type { AnalysisResult } from '../types'
import GreenlightBadge from './GreenlightBadge'

interface Props {
  analysis: AnalysisResult
}

export default function AnalysisPanel({ analysis }: Props) {
  return (
    <div className="coverage-doc">
      {/* Verdict + Format */}
      <div className="cov-section">
        <div className="cov-section-head">
          <span className="cov-section-label">Coverage Verdict</span>
        </div>
        <div className="cov-section-body" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 16 }}>
          <GreenlightBadge recommendation={analysis.greenlight_recommendation} size="xl" />
          <div>
            <div className="cov-section-label" style={{ marginBottom: 4 }}>Format</div>
            <span
              style={{
                background: '#F3F2EE',
                border: '1px solid var(--border)',
                borderRadius: 20,
                padding: '4px 14px',
                fontSize: 13,
                fontWeight: 500,
              }}
            >
              {analysis.content_classification}
            </span>
          </div>
        </div>
      </div>

      {/* Elements */}
      <div className="cov-section">
        <div className="cov-section-head">
          <span className="cov-section-label">Elements</span>
          <span style={{ fontSize: 10, color: 'var(--muted)' }}>{analysis.themes.length} identified</span>
        </div>
        <div className="cov-section-body">
          <div className="element-tags">
            {analysis.themes.map(t => (
              <span key={t} className="element-tag">{t}</span>
            ))}
            {analysis.themes.length === 0 && (
              <span style={{ color: 'var(--muted)', fontSize: 12 }}>No elements identified.</span>
            )}
          </div>
        </div>
      </div>

      {/* Target demographic */}
      <div className="cov-section">
        <div className="cov-section-head">
          <span className="cov-section-label">Target Demographic</span>
        </div>
        <div className="cov-section-body">
          <p className="audience-text">{analysis.target_audience_interpretation}</p>
        </div>
      </div>

      {/* Three-column coverage */}
      <div className="cov-section">
        <div className="cov-section-head">
          <span className="cov-section-label">Story Evaluation</span>
        </div>
        <div className="cov-section-body">
          <div className="coverage-3col">
            <div>
              <div className="cov-col-label works">What Works</div>
              <ul className="cov-list">
                {analysis.strengths.map((s, i) => <li key={i}>{s}</li>)}
                {analysis.strengths.length === 0 && <li>None noted.</li>}
              </ul>
            </div>
            <div>
              <div className="cov-col-label develop">To Develop</div>
              <ul className="cov-list">
                {analysis.opportunities.map((o, i) => <li key={i}>{o}</li>)}
                {analysis.opportunities.length === 0 && <li>None noted.</li>}
              </ul>
            </div>
            <div>
              <div className="cov-col-label concerns">Concerns</div>
              <ul className="cov-list">
                {analysis.risks_or_ambiguities.map((r, i) => <li key={i}>{r}</li>)}
                {analysis.risks_or_ambiguities.length === 0 && <li>None noted.</li>}
              </ul>
            </div>
          </div>
        </div>
      </div>

      {/* Reader recommendations */}
      {analysis.recommended_next_actions.length > 0 && (
        <div className="cov-section">
          <div className="cov-section-head">
            <span className="cov-section-label">Reader Recommendations</span>
          </div>
          <div className="cov-section-body">
            <div className="action-list">
              {analysis.recommended_next_actions.map((a, i) => (
                <div key={i} className="action-item">
                  <span className="action-num">{i + 1}</span>
                  <span className="action-text">{a}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
