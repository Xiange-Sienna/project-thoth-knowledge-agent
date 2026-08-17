'use client'

import { useState, useEffect } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import ReactMarkdown from 'react-markdown'
import { readSession, roleRoute } from '../lib/session'

const API_BASE = '/api/v1'
const API_KEY = process.env.NEXT_PUBLIC_API_KEY || ''

const headers = {
  'Content-Type': 'application/json',
  'Authorization': `Bearer ${API_KEY}`
}

interface KnowledgeEntry {
  entry_id: string
  topic: string
  content: string
  status: 'draft' | 'sme_approved' | 'approved' | 'rejected'
  sme_id: string
  review_date: string
}

const STATUS_LABEL: Record<string, { label: string; color: string }> = {
  draft:        { label: 'Draft',        color: 'text-gray-400 bg-gray-800 border-gray-700' },
  sme_approved: { label: 'SME Approved', color: 'text-yellow-400 bg-yellow-900/30 border-yellow-800' },
  approved:     { label: 'Approved',     color: 'text-green-400 bg-green-900/30 border-green-800' },
  rejected:     { label: 'Rejected',     color: 'text-red-400 bg-red-900/30 border-red-800' },
}

// Mock data for when backend is not available
const MOCK_ENTRIES: KnowledgeEntry[] = [
  {
    entry_id: 'ke_001',
    topic: 'Data Privacy Law',
    content: '## Data Privacy Law\n\n**Scope:** Covers GDPR, CCPA, and Children\'s Privacy regulations.\n\n**Key Points:**\n- GDPR applies to all EU residents\n- CCPA covers California residents\n- Consent must be explicit and documented',
    status: 'sme_approved',
    sme_id: 'sme_001',
    review_date: '2026-08-01'
  },
  {
    entry_id: 'ke_002',
    topic: 'Contract Review Process',
    content: '## Contract Review Process\n\n**Scope:** Standard contract review and approval workflow.\n\n**Key Points:**\n- All contracts over $50k require legal review\n- NDA turnaround is 2-3 business days\n- Use the standard template library first',
    status: 'sme_approved',
    sme_id: 'sme_002',
    review_date: '2026-08-15'
  },
  {
    entry_id: 'ke_003',
    topic: 'AI Compliance Guidelines',
    content: '## AI Compliance Guidelines\n\n**Scope:** Internal guidelines for AI tool usage and compliance.\n\n**Key Points:**\n- All AI tools must be approved by legal\n- No PII in AI prompts\n- Document AI usage in project records',
    status: 'approved',
    sme_id: 'sme_003',
    review_date: '2026-09-01'
  }
]

export default function AdminReview() {
  const router = useRouter()
  const [entries, setEntries] = useState<KnowledgeEntry[]>([])
  const [selected, setSelected] = useState<KnowledgeEntry | null>(null)
  const [loading, setLoading] = useState(true)
  const [actionLoading, setActionLoading] = useState(false)
  const [filter, setFilter] = useState<'all' | 'sme_approved' | 'approved' | 'rejected'>('sme_approved')
  const [toast, setToast] = useState('')
  const [ready, setReady] = useState(false)

  useEffect(() => {
    const session = readSession()
    if (!session) {
      router.replace('/login')
      return
    }
    if (session.role !== 'admin') {
      router.replace(roleRoute(session.role))
      return
    }
    setReady(true)
    fetchEntries()
  }, [router])

  if (!ready) {
    return (
      <main className="min-h-screen bg-gray-950 text-white flex items-center justify-center">
        <p className="text-sm text-gray-500">Checking session...</p>
      </main>
    )
  }

  async function fetchEntries() {
    setLoading(true)
    try {
      const res = await fetch(`${API_BASE}/knowledge`, { headers })
      const data = await res.json()
      setEntries(data.entries || data)
    } catch {
      setEntries(MOCK_ENTRIES)
    } finally {
      setLoading(false)
    }
  }

  async function handleAdminApprove(entry_id: string) {
    setActionLoading(true)
    try {
      await fetch(`${API_BASE}/knowledge/${entry_id}/admin-approve`, {
        method: 'POST', headers
      })
      showToast('Entry approved and added to knowledge base ✓')
      setEntries(prev => prev.map(e =>
        e.entry_id === entry_id ? { ...e, status: 'approved' } : e
      ))
      setSelected(prev => prev?.entry_id === entry_id ? { ...prev, status: 'approved' } : prev)
    } catch {
      showToast('Action applied (demo mode) ✓')
      setEntries(prev => prev.map(e =>
        e.entry_id === entry_id ? { ...e, status: 'approved' } : e
      ))
      setSelected(prev => prev?.entry_id === entry_id ? { ...prev, status: 'approved' } : prev)
    } finally {
      setActionLoading(false)
    }
  }

  async function handleReject(entry_id: string) {
    setActionLoading(true)
    try {
      await fetch(`${API_BASE}/knowledge/${entry_id}/reject`, {
        method: 'POST', headers
      })
      showToast('Entry rejected')
      setEntries(prev => prev.map(e =>
        e.entry_id === entry_id ? { ...e, status: 'rejected' } : e
      ))
      setSelected(prev => prev?.entry_id === entry_id ? { ...prev, status: 'rejected' } : prev)
    } catch {
      showToast('Entry rejected (demo mode)')
      setEntries(prev => prev.map(e =>
        e.entry_id === entry_id ? { ...e, status: 'rejected' } : e
      ))
      setSelected(prev => prev?.entry_id === entry_id ? { ...prev, status: 'rejected' } : prev)
    } finally {
      setActionLoading(false)
    }
  }

  function showToast(msg: string) {
    setToast(msg)
    setTimeout(() => setToast(''), 3000)
  }

  const filtered = entries.filter(e => filter === 'all' ? true : e.status === filter)

  return (
    <main className="min-h-screen bg-gray-950 text-white flex flex-col">
      {/* Header */}
      <div className="border-b border-gray-800 px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Link href="/" className="text-gray-500 hover:text-white transition-colors text-sm">← Back</Link>
          <span className="text-gray-700">|</span>
          <div className="w-6 h-6 rounded bg-[#E8333A] flex items-center justify-center">
            <span className="text-white text-xs font-bold">T</span>
          </div>
          <span className="font-semibold">Admin Review</span>
        </div>
        <button onClick={fetchEntries}
          className="text-sm text-gray-400 hover:text-white transition-colors">
          ↻ Refresh
        </button>
      </div>

      {/* Toast */}
      {toast && (
        <div className="fixed top-4 right-4 bg-gray-800 border border-gray-700 text-white px-4 py-3 rounded-lg text-sm shadow-lg z-50 animate-fade-in">
          {toast}
        </div>
      )}

      <div className="flex flex-1 overflow-hidden">
        {/* Sidebar */}
        <div className="w-80 border-r border-gray-800 flex flex-col">
          {/* Filter tabs */}
          <div className="p-4 border-b border-gray-800">
            <div className="flex gap-2 flex-wrap">
              {(['all', 'sme_approved', 'approved', 'rejected'] as const).map(f => (
                <button key={f} onClick={() => setFilter(f)}
                  className={`text-xs px-3 py-1.5 rounded-full border transition-colors
                    ${filter === f
                      ? 'bg-[#E8333A] border-[#E8333A] text-white'
                      : 'border-gray-700 text-gray-400 hover:text-white'}`}>
                  {f === 'all' ? 'All' : f === 'sme_approved' ? 'Pending' : f === 'approved' ? 'Approved' : 'Rejected'}
                  <span className="ml-1 text-xs opacity-70">
                    ({entries.filter(e => f === 'all' ? true : e.status === f).length})
                  </span>
                </button>
              ))}
            </div>
          </div>

          {/* Entry list */}
          <div className="flex-1 overflow-y-auto">
            {loading ? (
              <div className="p-6 text-center text-gray-500 text-sm">Loading entries...</div>
            ) : filtered.length === 0 ? (
              <div className="p-6 text-center text-gray-500 text-sm">No entries found</div>
            ) : (
              filtered.map(entry => (
                <div key={entry.entry_id}
                  onClick={() => setSelected(entry)}
                  className={`p-4 border-b border-gray-800 cursor-pointer hover:bg-gray-900 transition-colors
                    ${selected?.entry_id === entry.entry_id ? 'bg-gray-900 border-l-2 border-l-[#E8333A]' : ''}`}>
                  <div className="flex items-start justify-between gap-2 mb-1">
                    <p className="text-sm font-medium text-white truncate">{entry.topic}</p>
                    <span className={`text-xs px-2 py-0.5 rounded-full border flex-shrink-0 ${STATUS_LABEL[entry.status]?.color}`}>
                      {STATUS_LABEL[entry.status]?.label}
                    </span>
                  </div>
                  <p className="text-xs text-gray-500 truncate">{entry.content.slice(0, 80)}...</p>
                  <p className="text-xs text-gray-600 mt-1">Review: {entry.review_date}</p>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Detail panel */}
        <div className="flex-1 overflow-y-auto p-8">
          {!selected ? (
            <div className="h-full flex items-center justify-center text-gray-600">
              <div className="text-center">
                <div className="text-4xl mb-3">📋</div>
                <p>Select an entry to review</p>
              </div>
            </div>
          ) : (
            <div className="max-w-2xl">
              <div className="flex items-center justify-between mb-6">
                <div>
                  <h2 className="text-2xl font-bold">{selected.topic}</h2>
                  <p className="text-gray-500 text-sm mt-1">Entry ID: {selected.entry_id}</p>
                </div>
                <span className={`text-sm px-3 py-1 rounded-full border ${STATUS_LABEL[selected.status]?.color}`}>
                  {STATUS_LABEL[selected.status]?.label}
                </span>
              </div>

              <div className="bg-gray-900 border border-gray-800 rounded-xl p-6 mb-6">
                <div className="prose prose-sm prose-invert max-w-none text-gray-300">
                  <ReactMarkdown>{selected.content}</ReactMarkdown>
                </div>
              </div>

              <div className="bg-gray-900 border border-gray-800 rounded-xl p-4 mb-6 text-sm text-gray-400">
                <div className="flex gap-6">
                  <span>SME ID: <span className="text-white">{selected.sme_id}</span></span>
                  <span>Review Date: <span className="text-white">{selected.review_date}</span></span>
                </div>
              </div>

              {(selected.status === 'sme_approved' || selected.status === 'draft') && (
                <div className="flex gap-3">
                  <button
                    onClick={() => handleAdminApprove(selected.entry_id)}
                    disabled={actionLoading}
                    className="flex-1 bg-[#E8333A] hover:bg-[#c42a30] disabled:opacity-50 text-white font-semibold py-3 rounded-lg transition-colors">
                    {actionLoading ? 'Processing...' : '✓ Approve & Publish'}
                  </button>
                  <button
                    onClick={() => handleReject(selected.entry_id)}
                    disabled={actionLoading}
                    className="flex-1 bg-gray-800 hover:bg-gray-700 disabled:opacity-50 text-white font-semibold py-3 rounded-lg transition-colors border border-gray-700">
                    ✕ Reject
                  </button>
                </div>
              )}

              {selected.status === 'approved' && (
                <div className="bg-green-900/30 border border-green-800 rounded-xl p-4 text-green-300 text-sm text-center">
                  ✓ This entry is live in the knowledge base
                </div>
              )}

              {selected.status === 'rejected' && (
                <div className="bg-red-900/30 border border-red-800 rounded-xl p-4 text-red-300 text-sm text-center">
                  ✕ This entry has been rejected
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </main>
  )
}
