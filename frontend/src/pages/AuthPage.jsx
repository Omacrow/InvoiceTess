import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import { T, S } from '../styles/tokens'

function NeuInput({ id, label, type = 'text', value, onChange, placeholder, autoComplete }) {
  const [focused, setFocused] = useState(false)
  return (
    <div style={{ marginBottom: 18 }}>
      <label
        htmlFor={id}
        style={{
          display: 'block',
          fontSize: 10,
          fontWeight: 700,
          letterSpacing: '0.08em',
          textTransform: 'uppercase',
          color: T.text,
          opacity: 0.6,
          marginBottom: 7,
        }}
      >
        {label}
      </label>
      <input
        id={id}
        type={type}
        value={value}
        onChange={onChange}
        placeholder={placeholder}
        autoComplete={autoComplete}
        required
        style={{
          width: '100%',
          padding: '12px 14px',
          borderRadius: 10,
          border: 'none',
          background: T.surface,
          boxShadow: focused ? `${S.pressed}, ${S.focus}` : S.pressed,
          fontSize: 13,
          color: T.text,
          outline: 'none',
          transition: 'box-shadow 0.15s',
          minHeight: 44,
          boxSizing: 'border-box',
        }}
        onFocus={() => setFocused(true)}
        onBlur={() => setFocused(false)}
      />
    </div>
  )
}

export default function AuthPage() {
  const [mode, setMode] = useState('login')   // 'login' | 'register'
  const [email, setEmail] = useState('')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [pressed, setPressed] = useState(false)
  const { login, register, loading, error } = useAuth()
  const navigate = useNavigate()

  const switchMode = (m) => {
    setMode(m)
    setEmail('')
    setUsername('')
    setPassword('')
    setConfirm('')
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    let ok = false
    if (mode === 'login') {
      ok = await login(email, password)
    } else {
      ok = await register({ email, username, password, password_confirm: confirm })
    }
    if (ok) navigate('/dashboard')
  }

  const isRegister = mode === 'register'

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
          width: '100%',
          maxWidth: 400,
          padding: 40,
          borderRadius: 16,
          background: T.surface,
          boxShadow: S.raised,
        }}
      >
        {/* Logo */}
        <h1
          style={{
            fontSize: 30,
            fontWeight: 700,
            color: T.primary,
            letterSpacing: '0.04em',
            margin: '0 0 4px 0',
          }}
        >
          invoice.ai
        </h1>
        <p style={{ fontSize: 13, color: T.text, opacity: 0.55, margin: '0 0 28px 0' }}>
          {isRegister ? 'Create a new account' : 'Sign in to continue'}
        </p>

        {/* Mode toggle */}
        <div
          style={{
            display: 'flex',
            borderRadius: 10,
            background: T.surface,
            boxShadow: S.pressed,
            padding: 4,
            marginBottom: 28,
          }}
        >
          {['login', 'register'].map((m) => (
            <button
              key={m}
              type="button"
              onClick={() => switchMode(m)}
              style={{
                flex: 1,
                padding: '8px',
                borderRadius: 7,
                border: 'none',
                background: T.surface,
                boxShadow: mode === m ? S.raised : 'none',
                fontSize: 10,
                fontWeight: 700,
                letterSpacing: '0.08em',
                textTransform: 'uppercase',
                color: mode === m ? T.primary : T.text,
                opacity: mode === m ? 1 : 0.45,
                cursor: 'pointer',
                transition: 'box-shadow 0.15s, color 0.15s',
              }}
            >
              {m === 'login' ? 'Sign In' : 'Sign Up'}
            </button>
          ))}
        </div>

        <form onSubmit={handleSubmit} noValidate>
          <NeuInput
            id="email"
            label="Email"
            type="email"
            value={email}
            onChange={e => setEmail(e.target.value)}
            placeholder="you@example.com"
            autoComplete="email"
          />

          {isRegister && (
            <NeuInput
              id="username"
              label="Username"
              value={username}
              onChange={e => setUsername(e.target.value)}
              placeholder="yourname"
              autoComplete="username"
            />
          )}

          <NeuInput
            id="password"
            label="Password"
            type="password"
            value={password}
            onChange={e => setPassword(e.target.value)}
            placeholder="••••••••"
            autoComplete={isRegister ? 'new-password' : 'current-password'}
          />

          {isRegister && (
            <NeuInput
              id="confirm"
              label="Confirm Password"
              type="password"
              value={confirm}
              onChange={e => setConfirm(e.target.value)}
              placeholder="••••••••"
              autoComplete="new-password"
            />
          )}

          {error && (
            <p
              role="alert"
              style={{
                fontSize: 12,
                color: T.danger,
                margin: '-4px 0 14px',
                textAlign: 'center',
              }}
            >
              {error}
            </p>
          )}

          <button
            type="submit"
            disabled={loading}
            style={{
              width: '100%',
              padding: '14px',
              borderRadius: 10,
              border: 'none',
              background: T.surface,
              boxShadow: loading ? 'none' : pressed ? S.pressed : S.raised,
              fontSize: 12,
              fontWeight: 600,
              letterSpacing: '0.03em',
              color: T.primary,
              cursor: loading ? 'not-allowed' : 'pointer',
              opacity: loading ? 0.4 : 1,
              transition: 'box-shadow 0.15s',
              minHeight: 44,
              marginTop: 4,
            }}
            onMouseDown={() => !loading && setPressed(true)}
            onMouseUp={() => !loading && setPressed(false)}
            onMouseLeave={() => setPressed(false)}
          >
            {loading
              ? (isRegister ? 'CREATING ACCOUNT…' : 'SIGNING IN…')
              : (isRegister ? 'CREATE ACCOUNT' : 'SIGN IN')}
          </button>
        </form>
      </div>
    </div>
  )
}
