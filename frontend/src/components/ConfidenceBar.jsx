import { T, S } from '../styles/tokens'

function scoreColor(score) {
  if (score >= 0.8) return T.success
  if (score >= 0.5) return T.warning
  return T.danger
}

export default function ConfidenceBar({ score = 0 }) {
  const pct   = Math.max(0, Math.min(100, Math.round(score * 100)))
  const color = scoreColor(score)

  return (
    <div
      style={{ display: 'flex', alignItems: 'center', gap: 8 }}
      role="meter"
      aria-valuenow={pct}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-label={`Confidence ${pct}%`}
    >
      {/* Inset track */}
      <div
        style={{
          flex: 1,
          height: 6,
          borderRadius: 3,
          background: T.surface,
          boxShadow: S.pressed,
          overflow: 'hidden',
        }}
      >
        {/* Raised fill */}
        <div
          style={{
            height: '100%',
            width: `${pct}%`,
            borderRadius: 3,
            background: color,
            boxShadow: S.subtle,
            transition: 'width 0.35s ease',
          }}
        />
      </div>

      <span
        style={{
          fontSize: 10,
          fontWeight: 700,
          color,
          minWidth: 34,
          textAlign: 'right',
        }}
      >
        {pct}%
      </span>
    </div>
  )
}
