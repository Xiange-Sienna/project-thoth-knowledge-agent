'use client'

import { useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { readSession, roleRoute } from './lib/session'

export default function Home() {
  const router = useRouter()

  useEffect(() => {
    const session = readSession()
    router.replace(session ? roleRoute(session.role) : '/login')
  }, [router])

  return (
    <main className="min-h-screen bg-gray-950 flex items-center justify-center text-white">
      <p className="text-sm text-gray-500">Redirecting...</p>
    </main>
  )
}
