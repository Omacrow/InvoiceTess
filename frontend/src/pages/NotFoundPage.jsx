import { Link } from 'react-router-dom'
import { T, S } from '../styles/tokens'

export default function NotFoundPage() {
  return (
    <div
      style={{
        minHeight: '100vh',
        background: T.surface,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: 24,
        fontFamily: "'Space Mono', monospace",
      }}
    >
      <div
        style={{
          padding: '56px 48px',
          borderRadius: 20,
          background: T.surface,
          boxShadow: S.raised,
          textAlign: 'center',
          maxWidth: 400,
          width: '100%',
        }}
      >
        <div
          style={{
            width: 80,
            height: 80,
            borderRadius: 40,
            background: T.surface,
            boxShadow: S.pressed,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            margin: '0 auto 28px',
            fontSize: 32,
            color: T.primary,
          }}
        >
          404
        </div>

        <h1
          style={{
            fontSize: 18,
            fontWeight: 700,
            color: T.text,
            margin: '0 0 12px 0',
          }}
        >
          Page not found
        </h1>
        <p
          style={{
            fontSize: 13,
            color: T.text,
            opacity: 0.55,
            margin: '0 0 32px 0',
            lineHeight: 1.6,
          }}
        >
          The page you&apos;re looking for doesn&apos;t exist or has been moved.
        </p>

        <Link
          to="/dashboard"
          style={{
            display: 'inline-block',
            padding: '13px 32px',
            borderRadius: 10,
            background: T.surface,
            boxShadow: S.raised,
            fontSize: 12,
            fontWeight: 700,
            letterSpacing: '0.03em',
            color: T.primary,
            textDecoration: 'none',
            minHeight: 44,
            lineHeight: '18px',
          }}
        >
          GO TO DASHBOARD
        </Link>
      </div>
    </div>
  )
}
