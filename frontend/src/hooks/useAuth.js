import { useState, useCallback } from 'react'
import api from '../api/axios'

export function useAuth() {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const login = useCallback(async (email, password) => {
    setLoading(true)
    setError(null)
    try {
      const { data } = await api.post('/auth/login/', { email, password })
      localStorage.setItem('access_token', data.access)
      localStorage.setItem('refresh_token', data.refresh)
      const { data: me } = await api.get('/auth/me/')
      setUser(me)
      return true
    } catch (err) {
      const detail = err.response?.data?.detail
        || err.response?.data?.non_field_errors?.[0]
        || 'Invalid email or password.'
      setError(detail)
      return false
    } finally {
      setLoading(false)
    }
  }, [])

  const register = useCallback(async ({ email, username, password, password_confirm }) => {
    setLoading(true)
    setError(null)
    try {
      await api.post('/auth/register/', { email, username, password, password_confirm })
      // Auto-login after successful registration
      const { data } = await api.post('/auth/login/', { email, password })
      localStorage.setItem('access_token', data.access)
      localStorage.setItem('refresh_token', data.refresh)
      const { data: me } = await api.get('/auth/me/')
      setUser(me)
      return true
    } catch (err) {
      const data = err.response?.data || {}
      const first = Object.values(data).flat()[0]
      setError(typeof first === 'string' ? first : 'Registration failed.')
      return false
    } finally {
      setLoading(false)
    }
  }, [])

  const logout = useCallback(() => {
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
    setUser(null)
  }, [])

  const fetchMe = useCallback(async () => {
    try {
      const { data } = await api.get('/auth/me/')
      setUser(data)
    } catch {
      setUser(null)
    }
  }, [])

  return { user, loading, error, login, register, logout, fetchMe }
}
