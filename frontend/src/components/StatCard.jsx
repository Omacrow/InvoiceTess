import { T, S } from '../styles/tokens'

export default function StatCard({ label, value, unit }) {
  return (
    <div
      style={{
        padding: 20,
        borderRadius: 16,
        background: T.surface,
        boxShadow: S.raised,
      }}
    >
      <p
        style={{
          fontSize: 10,
          fontWeight: 700,
          letterSpacing: '0.08em',
          textTransform: 'uppercase',
          color: T.text,
          opacity: 0.6,
          margin: '0 0 10px 0',
        }}
      >
        {label}
      </p>
      <p style={{ fontSize: 22, fontWeight: 700, color: T.primary, margin: 0, lineHeight: 1 }}>
        {value}
        {unit && (
          <span style={{ fontSize: 13, fontWeight: 400, marginLeft: 4, opacity: 0.7 }}>
            {unit}
          </span>
        )}
      </p>
    </div>
  )
}
