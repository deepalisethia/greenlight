import type { GreenlightRecommendation } from '../types'

type BadgeKey = GreenlightRecommendation | 'in_review'

const BADGES: Record<BadgeKey, { label: string; icon: string }> = {
  advance:          { label: 'Recommend', icon: '●' },
  needs_review:     { label: 'Consider',  icon: '◎' },
  needs_revision:   { label: 'Revise',    icon: '↺' },
  hold:             { label: 'Pass',      icon: '✕' },
  in_review:        { label: 'In Review', icon: '⟳' },
}

const CSS_KEY: Record<BadgeKey, string> = {
  advance:          'recommend',
  needs_review:     'consider',
  needs_revision:   'revise',
  hold:             'pass',
  in_review:        'in_review',
}

interface Props {
  recommendation: GreenlightRecommendation | 'in_review' | undefined | null
  size?: 'sm' | 'lg' | 'xl'
}

export default function GreenlightBadge({ recommendation, size }: Props) {
  const key: BadgeKey = recommendation ?? 'in_review'
  const { label, icon } = BADGES[key]
  const cls = ['verdict-badge', CSS_KEY[key], size === 'lg' ? 'lg' : size === 'xl' ? 'xl' : '']
    .filter(Boolean).join(' ')

  return (
    <span className={cls}>
      <span>{icon}</span>
      {label}
    </span>
  )
}
