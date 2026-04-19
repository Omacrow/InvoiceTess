import { useEffect, useState, useCallback } from 'react'
import { Link } from 'react-router-dom'
import api from '../api/axios'
import Layout from '../components/Layout'
import StatusBadge from '../components/StatusBadge'
import ConfidenceBar from '../components/ConfidenceBar'
import { T, S } from '../styles/tokens'

const FILTERS = ['all', 'pending', 'processing', 'completed', 'failed']

function fmt(date) {
  return new Date(date).toLocaleDateString(undefined, {
    year: 'numeric', month: 'short', day: 'numeric',
  })
}

/* ── Filter pill button ── */
function FilterPill({ label, active, onClick }) {
  return (
    <button
      onClick={onClick}
      aria-pressed={active}
      style={{
        padding: '8px 16px',
        borderRadius: 20,
        border: 'none',
        background: T.surface,
        boxShadow: active ? S.pressed : S.raised,
        fontSize: 10,
        fontWeight: 700,
        letterSpacing: '0.08em',
        textTransform: 'uppercase',
        color: T.primary,
        cursor: 'pointer',
        transition: 'box-shadow 0.15s',
        minHeight: 36,
      }}
    >
      {label}
    </button>
  )
}

/* ── Skeleton row ── */
function SkeletonRow() {
  return (
    <div
      style={{
        height: 64,
        borderRadius: 10,
        background: T.surface,
        boxShadow: S.subtle,
        opacity: 0.4,
      }}
    />
  )
}

/* ── Invoice row card ── */
function InvoiceRow({ invoice }) {
  const conf = invoice.avg_confidence ?? 0
  return (
    <div
      style={{
        display: 'grid',
        gridTemplateColumns: '1fr 130px 130px 110px 70px',
        alignItems: 'center',
        gap: 16,
        padding: '14px 20px',
        borderRadius: 10,
        background: T.surface,
        boxShadow: S.subtle,
      }}
    >
      {/* Filename */}
      <span
        style={{
          fontSize: 13,
          color: T.text,
          overflow: 'hidden',
          textOverflow: 'ellipsis',
          whiteSpace: 'nowrap',
        }}
        title={invoice.original_filename}
      >
        {invoice.original_filename}
      </span>

      {/* Date */}
      <span style={{ fontSize: 12, color: T.text, opacity: 0.5 }}>
        {fmt(invoice.uploaded_at)}
      </span>

      {/* Status */}
      <StatusBadge status={invoice.status} />

      {/* Confidence */}
      <ConfidenceBar score={conf} />

      {/* Action */}
      <Link
        to={`/invoices/${invoice.id}`}
        style={{
          display: 'inline-block',
          padding: '8px 14px',
          borderRadius: 10,
          background: T.surface,
          boxShadow: S.raised,
          fontSize: 12,
          fontWeight: 600,
          color: T.primary,
          textDecoration: 'none',
          textAlign: 'center',
          minHeight: 36,
          lineHeight: '20px',
        }}
      >
        VIEW
      </Link>
    </div>
  )
}

export default function InvoiceListPage() {
  const [invoices,     setInvoices]     = useState([])
  const [loading,      setLoading]      = useState(true)
  const [search,       setSearch]       = useState('')
  const [activeFilter, setActiveFilter] = useState('all')
  const [searchFocused, setSearchFocused] = useState(false)

  const fetchInvoices = useCallback(() => {
    setLoading(true)
    const params = new URLSearchParams({ ordering: '-created_at' })
    if (search)                    params.set('search', search)
    if (activeFilter !== 'all')    params.set('status', activeFilter)

    api.get(`/invoices/?${params}`)
      .then(({ data }) => setInvoices(data.results ?? data))
      .finally(() => setLoading(false))
  }, [search, activeFilter])

  useEffect(() => {
    const t = setTimeout(fetchInvoices, search ? 300 : 0)
    return () => clearTimeout(t)
  }, [fetchInvoices, search])

  return (
    <Layout>
      {/* Title + Upload CTA */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          marginBottom: 24,
        }}
      >
        <h2 style={{ fontSize: 18, fontWeight: 700, color: T.text, margin: 0 }}>
          Invoices
        </h2>
        <Link
          to="/upload"
          style={{
            padding: '10px 20px',
            borderRadius: 10,
            background: T.surface,
            boxShadow: S.raised,
            fontSize: 12,
            fontWeight: 600,
            letterSpacing: '0.03em',
            color: T.primary,
            textDecoration: 'none',
            minHeight: 44,
            display: 'inline-flex',
            alignItems: 'center',
          }}
        >
          + UPLOAD
        </Link>
      </div>

      {/* ── Search input (inset) ── */}
      <div style={{ marginBottom: 16 }}>
        <label htmlFor="invoice-search" className="sr-only">
          Search invoices
        </label>
        <input
          id="invoice-search"
          type="search"
          placeholder="Search by filename…"
          value={search}
          onChange={e => setSearch(e.target.value)}
          style={{
            width: '100%',
            maxWidth: 420,
            padding: '12px 16px',
            borderRadius: 10,
            border: 'none',
            background: T.surface,
            boxShadow: searchFocused ? `${S.pressed}, ${S.focus}` : S.pressed,
            fontSize: 13,
            color: T.text,
            outline: 'none',
            transition: 'box-shadow 0.15s',
            minHeight: 44,
          }}
          onFocus={() => setSearchFocused(true)}
          onBlur={() =>  setSearchFocused(false)}
        />
      </div>

      {/* ── Filter pills ── */}
      <div
        style={{
          display: 'flex',
          gap: 8,
          flexWrap: 'wrap',
          marginBottom: 24,
        }}
      >
        {FILTERS.map(f => (
          <FilterPill
            key={f}
            label={f}
            active={activeFilter === f}
            onClick={() => setActiveFilter(f)}
          />
        ))}
      </div>

      {/* ── Column headers ── */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: '1fr 130px 130px 110px 70px',
          gap: 16,
          padding: '0 20px 8px',
        }}
      >
        {['Filename', 'Uploaded', 'Status', 'Confidence', ''].map(h => (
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

      {/* ── Invoice rows ── */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        {loading ? (
          Array.from({ length: 6 }).map((_, i) => <SkeletonRow key={i} />)
        ) : invoices.length === 0 ? (
          <p
            style={{
              fontSize: 13,
              color: T.text,
              opacity: 0.45,
              textAlign: 'center',
              padding: '48px 0',
              margin: 0,
            }}
          >
            {search || activeFilter !== 'all'
              ? 'No invoices match your filters.'
              : 'No invoices yet — upload your first one.'}
          </p>
        ) : (
          invoices.map(inv => <InvoiceRow key={inv.id} invoice={inv} />)
        )}
      </div>
    </Layout>
  )
}
