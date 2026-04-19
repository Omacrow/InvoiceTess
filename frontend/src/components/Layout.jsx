import { NavLink, useNavigate } from 'react-router-dom'
import { T, S, typ } from '../styles/tokens'

const NAV = [
  { to: '/dashboard', label: 'DASHBOARD' },
  { to: '/invoices',  label: 'INVOICES'  },
  { to: '/upload',    label: 'UPLOAD'    },
]

export default function Layout({ children }) {
  const navigate = useNavigate()

  const handleLogout = () => {
    localStorage.clear()
    navigate('/login')
  }

  return (
    <div style={{ display: 'flex', height: '100%', minHeight: '100vh', background: T.surface }}>
      {/* ── Sidebar ── */}
      <aside
        style={{
          width: 210,
          flexShrink: 0,
          background: T.surface,
          padding: '28px 16px 24px',
          display: 'flex',
          flexDirection: 'column',
          gap: 6,
        }}
      >
        {/* Logo */}
        <div
          style={{
            fontSize: 20,
            fontWeight: 700,
            color: T.primary,
            letterSpacing: '0.04em',
            padding: '8px 14px',
            marginBottom: 20,
          }}
        >
          invoice.ai
        </div>

        {/* Nav items */}
        {NAV.map(({ to, label }) => (
          <NavLink
            key={to}
            to={to}
            style={({ isActive }) => ({
              display: 'block',
              padding: '11px 14px',
              borderRadius: 10,
              textDecoration: 'none',
              background: T.surface,
              boxShadow: isActive ? S.pressed : 'none',
              transition: 'box-shadow 0.15s',
              ...typ.nav,
              color: T.primary,
            })}
          >
            {label}
          </NavLink>
        ))}

        <div style={{ flex: 1 }} />

        {/* Logout */}
        <button
          onClick={handleLogout}
          aria-label="Log out"
          style={{
            padding: '11px 14px',
            borderRadius: 10,
            border: 'none',
            background: T.surface,
            boxShadow: S.raised,
            cursor: 'pointer',
            textAlign: 'left',
            ...typ.btn,
            color: T.danger,
            minHeight: 44,
          }}
          onMouseEnter={e => (e.currentTarget.style.boxShadow = '8px 8px 16px #c8c6c4, -8px -8px 16px #ffffff')}
          onMouseLeave={e => (e.currentTarget.style.boxShadow = S.raised)}
          onMouseDown={e  => (e.currentTarget.style.boxShadow = S.pressed)}
          onMouseUp={e    => (e.currentTarget.style.boxShadow = S.raised)}
        >
          LOGOUT
        </button>
      </aside>

      {/* ── Main ── */}
      <main
        style={{
          flex: 1,
          overflowY: 'auto',
          padding: '36px 40px',
        }}
      >
        {children}
      </main>
    </div>
  )
}
