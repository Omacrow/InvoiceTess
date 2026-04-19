import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import api from '../api/axios'

export default function Dashboard() {
  const [stats, setStats] = useState({ total: 0, processed: 0, pending: 0 })
  const navigate = useNavigate()

  useEffect(() => {
    api.get('/invoices/').then(({ data }) => {
      const items = data.results ?? data
      setStats({
        total: items.length,
        processed: items.filter((i) => i.status === 'processed').length,
        pending: items.filter((i) => i.status === 'pending').length,
      })
    }).catch(() => {})
  }, [])

  const handleLogout = () => {
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
    navigate('/login')
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <nav className="bg-white shadow-sm px-6 py-4 flex justify-between items-center">
        <h1 className="text-xl font-semibold text-gray-900">AI Invoice Processor</h1>
        <button onClick={handleLogout} className="text-sm text-gray-600 hover:text-gray-900">
          Sign out
        </button>
      </nav>
      <main className="max-w-7xl mx-auto px-4 py-8">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <StatCard label="Total Invoices" value={stats.total} color="text-gray-900" />
          <StatCard label="Processed" value={stats.processed} color="text-green-600" />
          <StatCard label="Pending" value={stats.pending} color="text-yellow-600" />
        </div>
        <div className="mt-8">
          <button
            onClick={() => navigate('/invoices')}
            className="bg-indigo-600 text-white px-6 py-2 rounded-md hover:bg-indigo-700 text-sm font-medium"
          >
            View Invoices
          </button>
        </div>
      </main>
    </div>
  )
}

function StatCard({ label, value, color }) {
  return (
    <div className="bg-white rounded-xl shadow-sm p-6">
      <p className="text-sm text-gray-500">{label}</p>
      <p className={`text-3xl font-bold mt-1 ${color}`}>{value}</p>
    </div>
  )
}
