import { T, S } from '../styles/tokens'

const COLOR = {
  completed:  T.success,
  processing: T.warning,
  failed:     T.danger,
  pending:    T.primary,
}

export default function StatusBadge({ status }) {
  const color = COLOR[status] ?? T.text

  return (
    <span
      role="status"
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: 6,
        padding: '4px 12px',
        borderRadius: 20,
        background: T.surface,
        boxShadow: S.subtle,
        fontSize: 10,
        fontWeight: 700,
        letterSpacing: '0.08em',
        textTransform: 'uppercase',
        color,
        whiteSpace: 'nowrap',
      }}
    >
      {/* Dot */}
      <span
        aria-hidden="true"
        style={{
          width: 6,
          height: 6,
          borderRadius: '50%',
          background: color,
          flexShrink: 0,
        }}
      />
      <span aria-hidden="true">{status}</span>
      <span className="sr-only">{`Status: ${status}`}</span>
    </span>
  )
}
