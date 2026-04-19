import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import api from '../api/axios'
import Layout from '../components/Layout'
import StatCard from '../components/StatCard'
import StatusBadge from '../components/StatusBadge'
import { T, S } from '../styles/tokens'

function fmt(date) {
  return new Date(date).toLocaleDateString(undefined, {
    year: 'numeric', month: 'short', day: 'numeric',
  })
}

function Skeleton({ height = 60 }) {
  return (
    <div
      style={{
        height,
        borderRadius: 10,
        background: T.surface,
        boxShadow: S.subtle,
        opacity: 0.45,
      }}
    />
  )
}

export default function DashboardPage() {
  const [stats, setStats] = useState(null)
  const [invoices, setInvoices] = useState([])
  const [loading, setLoading] = useState(true)
  const [statsError, setStatsError] = useState(false)

  useEffect(() => {
    Promise.all([
      api.get('/stats/'),
      api.get('/invoices/?page_size=8'),
    ])
      .then(([s, i]) => {
        setStats(s.data)
        setInvoices(i.data.results ?? i.data)
      })
      .catch(() => setStatsError(true))
      .finally(() => setLoading(false))
  }, [])

  const pct = (v) => `${Math.round((v ?? 0) * 100)}`

  const completed = stats?.counts_by_status?.completed ?? 0
  const failed = stats?.counts_by_status?.failed ?? 0
  const avgConf = stats?.avg_confidence_score ?? 0
  const avgSec = stats?.avg_processing_time_seconds

  return (
    <Layout>
      <h2 style={{ fontSize: 18, fontWeight: 700, color: T.text, margin: '0 0 28px 0' }}>
        Dashboard
      </h2>

      {statsError && (
        <p role="alert" style={{ fontSize: 12, color: T.danger, marginBottom: 20 }}>
          Could not load stats. Please refresh.
        </p>
      )}

      {/* ── Stat cards ── */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(4, 1fr)',
          gap: 16,
          marginBottom: 36,
        }}
      >
        {loading ? (
          Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} height={88} />)
        ) : (
          <>
            <StatCard label="Total Invoices" value={stats?.total_invoices ?? 0} />
            <StatCard label="Completed" value={completed} />
            <StatCard label="Failed" value={failed} />
            <StatCard label="Avg Confidence" value={pct(avgConf)} unit="%" />
          </>
        )}
      </div>

      {/* ── Recent invoices ── */}
      <div
        style={{
          padding: 24,
          borderRadius: 16,
          background: T.surface,
          boxShadow: S.raised,
        }}
      >
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            marginBottom: 16,
          }}
        >
          <h3
            style={{
              fontSize: 10,
              fontWeight: 700,
              letterSpacing: '0.08em',
              textTransform: 'uppercase',
              color: T.text,
              margin: 0,
            }}
          >
            Recent Invoices
          </h3>
          <Link
            to="/invoices"
            style={{ fontSize: 12, fontWeight: 600, color: T.primary, textDecoration: 'none' }}
          >
            View all →
          </Link>
        </div>

        {avgSec != null && !loading && (
          <p
            style={{
              fontSize: 10,
              fontWeight: 700,
              letterSpacing: '0.08em',
              textTransform: 'uppercase',
              color: T.text,
              opacity: 0.4,
              margin: '0 0 12px 0',
            }}
          >
            Avg processing time: {avgSec}s
          </p>
        )}

        {/* Column headers */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: '1fr 120px 120px 70px',
            gap: 12,
            padding: '0 16px 8px',
          }}
        >
          {['Filename', 'Uploaded', 'Status', ''].map((h) => (
            <span
              key={h}
              style={{
                fontSize: 10,
                fontWeight: 700,
                letterSpacing: '0.08em',
                textTransform: 'uppercase',
                color: T.text,
                opacity: 0.45,
              }}
            >
              {h}
            </span>
          ))}
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          {loading
            ? Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} />)
            : invoices.length === 0
            ? (
              <p
                style={{
                  fontSize: 13,
                  color: T.text,
                  opacity: 0.45,
                  textAlign: 'center',
                  padding: '32px 0',
                  margin: 0,
                }}
              >
                No invoices yet —{' '}
                <Link to="/upload" style={{ color: T.primary, textDecoration: 'none', fontWeight: 700 }}>
                  upload your first one
                </Link>
              </p>
            )
            : invoices.map((inv) => (
              <div
                key={inv.id}
                style={{
                  display: 'grid',
                  gridTemplateColumns: '1fr 120px 120px 70px',
                  alignItems: 'center',
                  gap: 12,
                  padding: '12px 16px',
                  borderRadius: 10,
                  background: T.surface,
                  boxShadow: S.subtle,
                }}
              >
                <span
                  style={{
                    fontSize: 13,
                    color: T.text,
                    overflow: 'hidden',
                    textOverflow: 'ellipsis',
                    whiteSpace: 'nowrap',
                  }}
                >
                  {inv.original_filename}
                </span>
                <span style={{ fontSize: 12, color: T.text, opacity: 0.5 }}>
                  {fmt(inv.uploaded_at)}
                </span>
                <StatusBadge status={inv.status} />
                <Link
                  to={`/invoices/${inv.id}`}
                  style={{
                    fontSize: 12,
                    fontWeight: 600,
                    color: T.primary,
                    textDecoration: 'none',
                    textAlign: 'right',
                  }}
                >
                  View →
                </Link>
              </div>
            ))}
        </div>
      </div>
    </Layout>
  )
}
