import { useState, useCallback, useRef } from 'react'
import { useDropzone } from 'react-dropzone'
import { useNavigate } from 'react-router-dom'
import api from '../api/axios'
import Layout from '../components/Layout'
import { T, S } from '../styles/tokens'

const MAX_SIZE = 10 * 1024 * 1024 // 10 MB

function Spinner() {
  return (
    <div
      aria-hidden="true"
      style={{
        width: 36,
        height: 36,
        borderRadius: '50%',
        border: `3px solid ${T.surface}`,
        borderTop: `3px solid ${T.primary}`,
        boxShadow: S.raised,
        animation: 'neu-spin 1s linear infinite',
      }}
    />
  )
}

function ProgressBar({ value }) {
  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8 }}>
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
          Uploading
        </span>
        <span style={{ fontSize: 10, fontWeight: 700, color: T.primary }}>{value}%</span>
      </div>
      <div
        style={{
          height: 10,
          borderRadius: 5,
          background: T.surface,
          boxShadow: S.pressed,
          overflow: 'hidden',
        }}
        role="progressbar"
        aria-valuenow={value}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label="Upload progress"
      >
        <div
          style={{
            height: '100%',
            width: `${value}%`,
            borderRadius: 5,
            background: T.primary,
            boxShadow: S.subtle,
            transition: 'width 0.2s ease',
          }}
        />
      </div>
    </div>
  )
}

function NeuBtn({ onClick, disabled, children, style: extra }) {
  const [pressed, setPressed] = useState(false)
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      style={{
        padding: '13px 32px',
        borderRadius: 10,
        border: 'none',
        background: T.surface,
        boxShadow: disabled ? 'none' : pressed ? S.pressed : S.raised,
        fontSize: 12,
        fontWeight: 600,
        letterSpacing: '0.03em',
        color: T.primary,
        cursor: disabled ? 'not-allowed' : 'pointer',
        opacity: disabled ? 0.4 : 1,
        transition: 'box-shadow 0.15s',
        minHeight: 44,
        ...extra,
      }}
      onMouseDown={() => !disabled && setPressed(true)}
      onMouseUp={() => !disabled && setPressed(false)}
      onMouseLeave={() => setPressed(false)}
    >
      {children}
    </button>
  )
}

export default function UploadPage() {
  const navigate = useNavigate()
  const [file, setFile] = useState(null)
  const [uploading, setUploading] = useState(false)
  const [progress, setProgress] = useState(0)
  const [processing, setProcessing] = useState(false)
  const [error, setError] = useState(null)
  const pollRef = useRef(null)

  const stopPolling = () => {
    if (pollRef.current) {
      clearInterval(pollRef.current)
      pollRef.current = null
    }
  }

  const onDrop = useCallback((accepted) => {
    setFile(accepted[0] ?? null)
    setError(null)
  }, [])

  const onDropRejected = useCallback((rejected) => {
    const err = rejected[0]?.errors?.[0]
    if (err?.code === 'file-too-large') {
      setError('File must be under 10 MB.')
    } else {
      setError('Only PDF, PNG, JPG, or TIFF files are accepted.')
    }
  }, [])

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    onDropRejected,
    accept: {
      'application/pdf': ['.pdf'],
      'image/png': ['.png'],
      'image/jpeg': ['.jpg', '.jpeg'],
      'image/tiff': ['.tiff', '.tif'],
    },
    maxSize: MAX_SIZE,
    multiple: false,
  })

  const handleUpload = async () => {
    if (!file) return
    setUploading(true)
    setProgress(0)
    setError(null)

    const form = new FormData()
    form.append('file', file)

    try {
      const { data } = await api.post('/invoices/upload/', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
        onUploadProgress: (e) =>
          setProgress(Math.round((e.loaded / e.total) * 100)),
      })
      setUploading(false)
      setProcessing(true)

      const invoiceId = data.id

      // Poll every 2 s until the Celery task finishes
      pollRef.current = setInterval(async () => {
        try {
          const { data: inv } = await api.get(`/invoices/${invoiceId}/`)
          if (inv.status !== 'pending' && inv.status !== 'processing') {
            stopPolling()
            navigate(`/invoices/${invoiceId}`)
          }
        } catch {
          stopPolling()
          navigate(`/invoices/${invoiceId}`)
        }
      }, 2000)
    } catch (err) {
      const detail = err.response?.data?.detail
        ?? err.response?.data?.file?.[0]
        ?? 'Upload failed. Please try again.'
      setError(detail)
      setUploading(false)
    }
  }

  return (
    <Layout>
      <h2 style={{ fontSize: 18, fontWeight: 700, color: T.text, margin: '0 0 28px 0' }}>
        Upload Invoice
      </h2>

      {!processing && (
        <>
          {/* ── Drop zone ── */}
          <div
            {...getRootProps()}
            style={{
              padding: '60px 40px',
              borderRadius: 16,
              background: T.surface,
              boxShadow: S.pressed,
              outline: `2px dashed ${isDragActive ? T.primary : 'rgba(0,102,102,0.3)'}`,
              outlineOffset: -16,
              cursor: 'pointer',
              textAlign: 'center',
              transition: 'outline-color 0.2s',
              marginBottom: 20,
            }}
          >
            <input {...getInputProps()} aria-label="Select invoice file to upload" />

            <div
              aria-hidden="true"
              style={{
                width: 56,
                height: 56,
                borderRadius: 28,
                background: T.surface,
                boxShadow: isDragActive ? S.pressed : S.raised,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                margin: '0 auto 20px',
                fontSize: 22,
                color: T.primary,
                transition: 'box-shadow 0.2s',
              }}
            >
              ↑
            </div>

            <p style={{ fontSize: 14, fontWeight: 700, color: T.text, margin: '0 0 8px 0' }}>
              {isDragActive
                ? 'Drop your file here'
                : 'Drag & drop an invoice, or click to select'}
            </p>
            <p
              style={{
                fontSize: 10,
                fontWeight: 700,
                letterSpacing: '0.08em',
                textTransform: 'uppercase',
                color: T.text,
                opacity: 0.45,
                margin: 0,
              }}
            >
              PDF · PNG · JPG · TIFF — max 10 MB
            </p>
          </div>

          {/* Selected file chip */}
          {file && (
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '12px 16px',
                borderRadius: 10,
                background: T.surface,
                boxShadow: S.subtle,
                marginBottom: 16,
              }}
            >
              <span style={{ fontSize: 13, color: T.text }}>{file.name}</span>
              <span
                style={{
                  fontSize: 10,
                  fontWeight: 700,
                  color: T.text,
                  opacity: 0.5,
                  marginLeft: 16,
                  flexShrink: 0,
                }}
              >
                {(file.size / 1024 / 1024).toFixed(2)} MB
              </span>
            </div>
          )}

          {uploading && (
            <div style={{ marginBottom: 20 }}>
              <ProgressBar value={progress} />
            </div>
          )}

          {error && (
            <p role="alert" style={{ fontSize: 12, color: T.danger, margin: '0 0 16px 0' }}>
              {error}
            </p>
          )}

          {!uploading && (
            <div style={{ display: 'flex', gap: 12, alignItems: 'center' }}>
              <NeuBtn onClick={handleUpload} disabled={!file}>
                PROCESS INVOICE
              </NeuBtn>
              {file && (
                <NeuBtn onClick={() => { setFile(null); setError(null) }}>
                  CLEAR
                </NeuBtn>
              )}
            </div>
          )}
        </>
      )}

      {/* ── Processing card ── */}
      {processing && (
        <div
          style={{
            padding: 40,
            borderRadius: 16,
            background: T.surface,
            boxShadow: S.raised,
            textAlign: 'center',
            maxWidth: 360,
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'center', marginBottom: 20 }}>
            <Spinner />
          </div>
          <p style={{ fontSize: 14, fontWeight: 700, color: T.text, margin: '0 0 6px 0' }}>
            Processing invoice…
          </p>
          <p
            style={{
              fontSize: 10,
              fontWeight: 700,
              letterSpacing: '0.08em',
              textTransform: 'uppercase',
              color: T.text,
              opacity: 0.45,
              margin: 0,
            }}
          >
            Checking every 2 seconds
          </p>
        </div>
      )}
    </Layout>
  )
}
