import { useState, useEffect, useCallback, useRef } from 'react'
import { useParams, Link } from 'react-router-dom'
import { Document, Page, pdfjs } from 'react-pdf'
import 'react-pdf/dist/Page/AnnotationLayer.css'
import 'react-pdf/dist/Page/TextLayer.css'
import api from '../api/axios'
import Layout from '../components/Layout'
import StatusBadge from '../components/StatusBadge'
import ConfidenceBar from '../components/ConfidenceBar'
import { T, S } from '../styles/tokens'

pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  'pdfjs-dist/build/pdf.worker.min.mjs',
  import.meta.url,
).toString()

const FIELD_LABEL = {
  vendor_name:    'Vendor Name',
  invoice_number: 'Invoice Number',
  invoice_date:   'Invoice Date',
  due_date:       'Due Date',
  subtotal:       'Subtotal',
  tax_amount:     'Tax Amount',
  total_amount:   'Total Amount',
  currency:       'Currency',
  line_items:     'Line Items',
}

/* ── Line items table ── */
const LINE_ITEM_COLS = [
  { key: 'description', label: 'Description', align: 'left' },
  { key: 'quantity',    label: 'Qty',          align: 'right' },
  { key: 'unit_price',  label: 'Unit Price',   align: 'right' },
  { key: 'amount',      label: 'Amount',       align: 'right' },
]

function LineItemsTable({ field }) {
  let items = field.json_value
  if (!items && field.normalized_value) {
    try { items = JSON.parse(field.normalized_value) } catch { items = null }
  }

  const visibleCols = LINE_ITEM_COLS.filter(c => items?.some(row => row[c.key]))
  const borderColor = 'rgba(30,41,56,0.10)'

  return (
    <div>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 8 }}>
        <span
          style={{
            fontSize: 10,
            fontWeight: 700,
            letterSpacing: '0.08em',
            textTransform: 'uppercase',
            color: T.text,
            opacity: 0.6,
          }}
        >
          Line Items
        </span>
        {field.is_verified && (
          <span style={{ fontSize: 10, color: T.success, fontWeight: 700, opacity: 0.7 }}>✓</span>
        )}
      </div>
      {!items || items.length === 0 ? (
        <p style={{ fontSize: 12, color: T.text, opacity: 0.4, margin: '0 0 8px' }}>
          No line items detected.
        </p>
      ) : (
        <div
          style={{
            borderRadius: 8,
            background: T.surface,
            boxShadow: S.pressed,
            overflow: 'hidden',
            marginBottom: 8,
          }}
        >
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 11 }}>
            <thead>
              <tr style={{ borderBottom: `1px solid ${borderColor}` }}>
                {visibleCols.map(col => (
                  <th
                    key={col.key}
                    style={{
                      padding: '8px 10px',
                      textAlign: col.align,
                      fontWeight: 700,
                      fontSize: 9,
                      letterSpacing: '0.08em',
                      textTransform: 'uppercase',
                      color: T.text,
                      opacity: 0.55,
                      whiteSpace: 'nowrap',
                    }}
                  >
                    {col.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {items.map((row, idx) => (
                <tr
                  key={idx}
                  style={{ borderBottom: idx < items.length - 1 ? `1px solid ${borderColor}` : 'none' }}
                >
                  {visibleCols.map(col => (
                    <td
                      key={col.key}
                      style={{
                        padding: '7px 10px',
                        textAlign: col.align,
                        color: T.text,
                        fontSize: 12,
                        verticalAlign: 'top',
                        opacity: row[col.key] ? 1 : 0.3,
                      }}
                    >
                      {row[col.key] || '—'}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <ConfidenceBar score={field.confidence_score ?? 0} />
    </div>
  )
}

/* ── Field editor (inset input + confidence bar) ── */
function FieldEditor({ field, invoiceId, onUpdated }) {
  const [value, setValue] = useState(field.normalized_value ?? '')
  const [orig, setOrig] = useState(field.normalized_value ?? '')
  const [focused, setFocused] = useState(false)
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState(false)
  const [saved, setSaved] = useState(false)

  const handleBlur = async () => {
    setFocused(false)
    if (value === orig) return
    setSaving(true)
    setSaveError(false)
    setSaved(false)
    try {
      const { data } = await api.patch(
        `/invoices/${invoiceId}/fields/${field.id}/`,
        { normalized_value: value, is_verified: true },
      )
      const updated = data.normalized_value ?? value
      setOrig(updated)
      setValue(updated)
      setSaved(true)
      onUpdated(field.id, updated)
      setTimeout(() => setSaved(false), 2000)
    } catch {
      setValue(orig)
      setSaveError(true)
      setTimeout(() => setSaveError(false), 3000)
    } finally {
      setSaving(false)
    }
  }

  const label = FIELD_LABEL[field.field_name] ?? field.field_name

  return (
    <div>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 6 }}>
        <label
          htmlFor={`field-${field.id}`}
          style={{
            fontSize: 10,
            fontWeight: 700,
            letterSpacing: '0.08em',
            textTransform: 'uppercase',
            color: T.text,
            opacity: 0.6,
          }}
        >
          {label}
        </label>
        {saved && (
          <span style={{ fontSize: 10, color: T.success, fontWeight: 700 }}>✓ Saved</span>
        )}
        {saveError && (
          <span style={{ fontSize: 10, color: T.danger, fontWeight: 700 }}>✗ Error</span>
        )}
        {field.is_verified && !saved && !saveError && (
          <span style={{ fontSize: 10, color: T.success, opacity: 0.7, fontWeight: 700 }}>✓</span>
        )}
      </div>
      <input
        id={`field-${field.id}`}
        value={value}
        onChange={e => setValue(e.target.value)}
        onFocus={() => setFocused(true)}
        onBlur={handleBlur}
        disabled={saving}
        style={{
          width: '100%',
          padding: '10px 12px',
          borderRadius: 10,
          border: 'none',
          background: T.surface,
          boxShadow: focused ? `${S.pressed}, ${S.focus}` : S.pressed,
          fontSize: 13,
          color: T.text,
          outline: 'none',
          marginBottom: 8,
          transition: 'box-shadow 0.15s',
          minHeight: 44,
          opacity: saving ? 0.6 : 1,
          boxSizing: 'border-box',
        }}
      />
      <ConfidenceBar score={field.confidence_score ?? 0} />
    </div>
  )
}

/* ── PDF or image preview ── */
function Preview({ invoice }) {
  const [numPages, setNumPages] = useState(null)
  const fileUrl = invoice.file

  if (!fileUrl) {
    return (
      <div style={{ minHeight: 300, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <span style={{ fontSize: 13, color: T.text, opacity: 0.45 }}>No preview available</span>
      </div>
    )
  }

  const isPdf = invoice.original_filename?.toLowerCase().endsWith('.pdf')

  if (isPdf) {
    return (
      <Document
        file={fileUrl}
        onLoadSuccess={({ numPages: n }) => setNumPages(n)}
        loading={
          <div style={{ padding: 40, textAlign: 'center' }}>
            <span style={{ fontSize: 13, color: T.text, opacity: 0.45 }}>Loading PDF…</span>
          </div>
        }
        error={
          <div style={{ padding: 40, textAlign: 'center' }}>
            <span style={{ fontSize: 13, color: T.danger }}>Failed to load PDF.</span>
          </div>
        }
      >
        {Array.from({ length: numPages ?? 1 }, (_, i) => (
          <Page
            key={i + 1}
            pageNumber={i + 1}
            width={420}
            renderAnnotationLayer
            renderTextLayer
          />
        ))}
      </Document>
    )
  }

  return (
    <img
      src={fileUrl}
      alt={`Invoice preview: ${invoice.original_filename}`}
      style={{ maxWidth: '100%', borderRadius: 8, display: 'block' }}
    />
  )
}

/* ── Export button ── */
function ExportBtn({ onClick, children }) {
  const [pressed, setPressed] = useState(false)
  return (
    <button
      onClick={onClick}
      style={{
        flex: 1,
        padding: '12px',
        borderRadius: 10,
        border: 'none',
        background: T.surface,
        boxShadow: pressed ? S.pressed : S.raised,
        fontSize: 12,
        fontWeight: 600,
        letterSpacing: '0.03em',
        color: T.primary,
        cursor: 'pointer',
        transition: 'box-shadow 0.15s',
        minHeight: 44,
      }}
      onMouseDown={() => setPressed(true)}
      onMouseUp={() => setPressed(false)}
      onMouseLeave={() => setPressed(false)}
    >
      {children}
    </button>
  )
}

/* ── Reprocess button ── */
function ReprocessBtn({ onClick, loading }) {
  const [pressed, setPressed] = useState(false)
  return (
    <button
      onClick={onClick}
      disabled={loading}
      style={{
        padding: '8px 16px',
        borderRadius: 10,
        border: 'none',
        background: T.surface,
        boxShadow: loading ? 'none' : pressed ? S.pressed : S.raised,
        fontSize: 10,
        fontWeight: 700,
        letterSpacing: '0.08em',
        textTransform: 'uppercase',
        color: loading ? T.text : T.primary,
        opacity: loading ? 0.45 : 1,
        cursor: loading ? 'not-allowed' : 'pointer',
        transition: 'box-shadow 0.15s',
        minHeight: 36,
        whiteSpace: 'nowrap',
      }}
      onMouseDown={() => !loading && setPressed(true)}
      onMouseUp={() => !loading && setPressed(false)}
      onMouseLeave={() => setPressed(false)}
    >
      {loading ? 'PROCESSING…' : 'RUN OCR'}
    </button>
  )
}

/* ── Page ── */
export default function InvoiceDetailPage() {
  const { id } = useParams()
  const [invoice, setInvoice] = useState(null)
  const [fields, setFields] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [reprocessing, setReprocessing] = useState(false)
  const pollRef = useRef(null)

  const stopPoll = useCallback(() => {
    if (pollRef.current) {
      clearInterval(pollRef.current)
      pollRef.current = null
    }
  }, [])

  useEffect(() => stopPoll, [stopPoll])

  const startPoll = useCallback(() => {
    stopPoll()
    pollRef.current = setInterval(async () => {
      try {
        const { data } = await api.get(`/invoices/${id}/`)
        if (data.status !== 'pending' && data.status !== 'processing') {
          setInvoice(data)
          setFields(data.extracted_fields ?? [])
          setReprocessing(false)
          stopPoll()
        } else {
          setInvoice(prev => ({ ...prev, status: data.status }))
        }
      } catch {
        setReprocessing(false)
        stopPoll()
      }
    }, 2000)
  }, [id, stopPoll])

  const handleReprocess = useCallback(async () => {
    setReprocessing(true)
    setFields([])
    try {
      const { data } = await api.post(`/invoices/${id}/reprocess/`)
      setInvoice(data)
      startPoll()
    } catch {
      setReprocessing(false)
    }
  }, [id, startPoll])

  useEffect(() => {
    api.get(`/invoices/${id}/`)
      .then(({ data }) => {
        setInvoice(data)
        setFields(data.extracted_fields ?? [])
      })
      .catch(() => setError('Could not load invoice.'))
      .finally(() => setLoading(false))
  }, [id])

  const handleUpdated = useCallback((fieldId, newValue) => {
    setFields(prev =>
      prev.map(f => (f.id === fieldId ? { ...f, normalized_value: newValue, is_verified: true } : f)),
    )
  }, [])

  // Downloads export via blob URL so the auth header is sent
  const handleExport = async (format) => {
    try {
      const { data, headers } = await api.get(
        `/invoices/${id}/export/?export_format=${format}`,
        { responseType: 'blob' },
      )
      const mime = headers['content-type'] ?? 'application/octet-stream'
      const blob = new Blob([data], { type: mime })
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = `invoice-${id}.${format}`
      anchor.click()
      URL.revokeObjectURL(url)
    } catch {
      // silently ignore — browser will show nothing downloaded
    }
  }

  if (loading) {
    return (
      <Layout>
        <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: 300 }}>
          <div
            aria-label="Loading"
            style={{
              width: 40,
              height: 40,
              borderRadius: '50%',
              border: `3px solid ${T.surface}`,
              borderTop: `3px solid ${T.primary}`,
              boxShadow: S.raised,
              animation: 'neu-spin 1s linear infinite',
            }}
          />
        </div>
      </Layout>
    )
  }

  if (error || !invoice) {
    return (
      <Layout>
        <p style={{ fontSize: 13, color: T.danger }}>{error ?? 'Invoice not found.'}</p>
        <Link to="/invoices" style={{ fontSize: 12, color: T.primary }}>← Back to invoices</Link>
      </Layout>
    )
  }

  return (
    <Layout>
      {/* Header row */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 16, marginBottom: 28, flexWrap: 'wrap' }}>
        <Link
          to="/invoices"
          style={{ fontSize: 12, color: T.primary, textDecoration: 'none', fontWeight: 700 }}
        >
          ← Invoices
        </Link>
        <h2
          style={{
            fontSize: 16,
            fontWeight: 700,
            color: T.text,
            margin: 0,
            flex: 1,
            overflow: 'hidden',
            textOverflow: 'ellipsis',
            whiteSpace: 'nowrap',
          }}
        >
          {invoice.original_filename}
        </h2>
        <StatusBadge status={invoice.status} />
        {invoice.extraction_method && (
          <span
            style={{
              fontSize: 9,
              fontWeight: 700,
              letterSpacing: '0.08em',
              textTransform: 'uppercase',
              color: T.text,
              opacity: 0.45,
              padding: '4px 10px',
              borderRadius: 20,
              background: T.surface,
              boxShadow: S.subtle,
            }}
          >
            {invoice.extraction_method === 'pdf_text' ? 'Digital PDF' : 'PaddleOCR'}
          </span>
        )}
        <ReprocessBtn onClick={handleReprocess} loading={reprocessing} />
      </div>

      {/* Two-column grid */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24, alignItems: 'start' }}>
        {/* ── Left: document preview ── */}
        <div
          style={{
            borderRadius: 16,
            background: T.surface,
            boxShadow: S.raised,
            padding: 20,
            overflow: 'hidden',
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
              margin: '0 0 16px 0',
            }}
          >
            Document Preview
          </p>
          <div
            style={{
              borderRadius: 10,
              background: T.surface,
              boxShadow: S.pressed,
              overflow: 'auto',
              maxHeight: '70vh',
              display: 'flex',
              alignItems: 'flex-start',
              justifyContent: 'center',
              padding: 12,
            }}
          >
            <Preview invoice={invoice} />
          </div>
        </div>

        {/* ── Right: fields + export ── */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
          <div style={{ borderRadius: 16, background: T.surface, boxShadow: S.raised, padding: 20 }}>
            <p
              style={{
                fontSize: 10,
                fontWeight: 700,
                letterSpacing: '0.08em',
                textTransform: 'uppercase',
                color: T.text,
                opacity: 0.6,
                margin: '0 0 20px 0',
              }}
            >
              Extracted Fields
              {' '}
              <span style={{ opacity: 0.5 }}>— click to edit</span>
            </p>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
              {fields.length === 0 ? (
                <p style={{ fontSize: 13, color: T.text, opacity: 0.45, margin: 0 }}>
                  {reprocessing || invoice.status === 'processing' || invoice.status === 'pending'
                    ? 'Processing…'
                    : 'No fields extracted.'}
                </p>
              ) : (
                fields.map(field =>
                  field.field_name === 'line_items' ? (
                    <LineItemsTable key={field.id} field={field} />
                  ) : (
                    <FieldEditor
                      key={field.id}
                      field={field}
                      invoiceId={id}
                      onUpdated={handleUpdated}
                    />
                  ),
                )
              )}
            </div>
          </div>

          {/* Export buttons */}
          <div style={{ display: 'flex', gap: 12 }}>
            <ExportBtn onClick={() => handleExport('json')}>EXPORT JSON</ExportBtn>
            <ExportBtn onClick={() => handleExport('csv')}>EXPORT CSV</ExportBtn>
          </div>
        </div>
      </div>
    </Layout>
  )
}
