import { useEffect, useState } from 'react'
import { Outlet, Navigate } from 'react-router-dom'

export default function ProtectedRoute() {
  const [checked, setChecked] = useState(false)
  const [authenticated, setAuthenticated] = useState(false)

  useEffect(() => {
    setAuthenticated(!!localStorage.getItem('access_token'))
    setChecked(true)
  }, [])

  if (!checked) return null
  return authenticated ? <Outlet /> : <Navigate to="/login" replace />
}
