'use client'

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import Link from 'next/link'
import { readSession, roleRoute, writeSession } from '../lib/session'

const API_BASE = '/api/v1'

const DEMO_ACCOUNTS = [
  { email: 'sme@thoth.com', password: 'sme123', role: 'SME' },
  { email: 'admin@thoth.com', password: 'admin123', role: 'Admin' },
  { email: 'user@thoth.com', password: 'user123', role: 'User' },
]

export default function LoginPage() {
  const router = useRouter()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    const session = readSession()
    if (session) {
      router.replace(roleRoute(session.role))
    }
  }, [router])

  async function handleLogin() {
    setLoading(true)
    setError('')
    try {
      const res = await fetch(`${API_BASE}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      })
      const data = await res.json()
      if (!res.ok) {
        throw new Error(data?.detail?.error || 'Login failed')
      }
      writeSession(data)
      router.replace(roleRoute(data.role))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Login failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="min-h-screen bg-gray-950 text-white flex items-center justify-center p-6">
      <div className="w-full max-w-md rounded-xl border border-gray-800 bg-gray-900 p-6">
        <div className="mb-6 flex items-center gap-3">
          <div className="w-10 h-10 rounded bg-[#E8333A] flex items-center justify-center font-bold">T</div>
          <div>
            <h1 className="text-xl font-semibold">Project Thoth</h1>
            <p className="text-sm text-gray-400">Sign in to enter your role view</p>
          </div>
        </div>

        {error && (
          <div className="mb-4 rounded-lg border border-red-800 bg-red-900/30 px-4 py-3 text-sm text-red-300">
            {error}
          </div>
        )}

        <div className="space-y-4">
          <label className="block">
            <span className="mb-1 block text-sm text-gray-400">Email</span>
            <input
              value={email}
              onChange={e => setEmail(e.target.value)}
              className="w-full rounded-lg border border-gray-700 bg-gray-950 px-4 py-3 text-white outline-none focus:border-[#E8333A]"
              placeholder="sme@thoth.com"
            />
          </label>

          <label className="block">
            <span className="mb-1 block text-sm text-gray-400">Password</span>
            <input
              value={password}
              type="password"
              onChange={e => setPassword(e.target.value)}
              className="w-full rounded-lg border border-gray-700 bg-gray-950 px-4 py-3 text-white outline-none focus:border-[#E8333A]"
              placeholder="********"
            />
          </label>

          <button
            onClick={handleLogin}
            disabled={loading || !email || !password}
            className="w-full rounded-lg bg-[#E8333A] px-4 py-3 font-semibold text-white disabled:opacity-50"
          >
            {loading ? 'Signing in...' : 'Sign In'}
          </button>
        </div>

        <div className="mt-6 border-t border-gray-800 pt-4">
          <p className="mb-2 text-xs uppercase tracking-wide text-gray-500">Demo accounts</p>
          <div className="space-y-2 text-sm text-gray-400">
            {DEMO_ACCOUNTS.map(account => (
              <button
                key={account.email}
                onClick={() => {
                  setEmail(account.email)
                  setPassword(account.password)
                }}
                className="block w-full rounded-lg border border-gray-800 bg-gray-950 px-3 py-2 text-left hover:border-gray-600"
              >
                {account.role}: {account.email}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-6 flex justify-between text-sm text-gray-500">
          <Link href="/" className="hover:text-white">Home</Link>
          <span>Use the demo credentials above</span>
        </div>
      </div>
    </main>
  )
}
