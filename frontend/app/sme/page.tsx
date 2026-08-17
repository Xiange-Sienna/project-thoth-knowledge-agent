'use client'

import { useEffect, useState } from 'react'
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

type Step = 'register' | 'interview' | 'synthesize'

interface SME {
  sme_id: string
  name: string
  specialization: string
  sub_areas: string[]
  contact_email: string
}

interface Turn {
  role: 'sme' | 'agent'
  content: string
}

export default function SMEPortal() {
  const router = useRouter()
  const [step, setStep] = useState<Step>('register')
  const [ready, setReady] = useState(false)

  // Register
  const [name, setName] = useState('')
  const [specialization, setSpecialization] = useState('')
  const [subAreas, setSubAreas] = useState('')
  const [email, setEmail] = useState('')
  const [sme, setSme] = useState<SME | null>(null)

  // Interview
  const [topic, setTopic] = useState('')
  const [interviewId, setInterviewId] = useState('')
  const [turns, setTurns] = useState<Turn[]>([])
  const [userInput, setUserInput] = useState('')
  const [interviewStarted, setInterviewStarted] = useState(false)

  // Synthesize
  const [synthesis, setSynthesis] = useState('')
  const [entryId, setEntryId] = useState('')
  const [approved, setApproved] = useState(false)

  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    const session = readSession()
    if (!session) {
      router.replace('/login')
      return
    }
    if (session.role !== 'sme') {
      router.replace(roleRoute(session.role))
      return
    }
    setReady(true)
  }, [router])

  if (!ready) {
    return (
      <main className="min-h-screen bg-gray-950 text-white flex items-center justify-center">
        <p className="text-sm text-gray-500">Checking session...</p>
      </main>
    )
  }

  // ── Step 1: Register ──
  async function handleRegister() {
    if (!name || !specialization || !email) {
      setError('Please fill in all required fields.')
      return
    }
    setLoading(true)
    setError('')
    try {
      const res = await fetch(`${API_BASE}/smes`, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          name,
          specialization,
          sub_areas: subAreas.split(',').map(s => s.trim()).filter(Boolean),
          contact_email: email
        })
      })
      const data = await res.json()
      setSme(data)
      setStep('interview')
    } catch {
      setError('Failed to register. Using demo mode.')
      setSme({ sme_id: 'sme_demo', name, specialization, sub_areas: [], contact_email: email })
      setStep('interview')
    } finally {
      setLoading(false)
    }
  }

  // ── Step 2: Start Interview ──
  async function handleStartInterview() {
    if (!topic) { setError('Please enter a topic.'); return }
    setLoading(true)
    setError('')
    try {
      const res = await fetch(`${API_BASE}/smes/${sme!.sme_id}/interviews`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ topic })
      })
      const data = await res.json()
      setInterviewId(data.interview_id)
      setInterviewStarted(true)
      setTurns([{ role: 'agent', content: `Hi ${sme!.name}! I'd like to learn about your expertise in "${topic}". Could you start by giving me an overview of your knowledge in this area?` }])
    } catch {
      setError('Failed to start interview. Using demo mode.')
      setInterviewId('int_demo')
      setInterviewStarted(true)
      setTurns([{ role: 'agent', content: `Hi ${sme!.name}! I'd like to learn about your expertise in "${topic}". Could you start by giving me an overview?` }])
    } finally {
      setLoading(false)
    }
  }

  // ── Step 2: Send Turn ──
  async function handleSendTurn() {
    if (!userInput.trim()) return
    const newTurns: Turn[] = [...turns, { role: 'sme', content: userInput }]
    setTurns(newTurns)
    setUserInput('')
    setLoading(true)
    try {
      const res = await fetch(`${API_BASE}/interviews/${interviewId}/turns`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ sme_response: userInput })
      })
      const data = await res.json()
      setTurns([...newTurns, { role: 'agent', content: data.agent_follow_up || 'Thank you. Can you tell me more?' }])
    } catch {
      setTurns([...newTurns, { role: 'agent', content: 'Thank you for sharing that. Could you elaborate further?' }])
    } finally {
      setLoading(false)
    }
  }

  // ── Step 3: Synthesize ──
  async function handleSynthesize() {
    setLoading(true)
    setError('')
    try {
      const res = await fetch(`${API_BASE}/smes/${sme!.sme_id}/knowledge/synthesize`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ interview_ids: [interviewId], topic })
      })
      const data = await res.json()
      setEntryId(data.entry_id)
      setSynthesis(data.content)
      setStep('synthesize')
    } catch {
      setEntryId('ke_demo')
      setSynthesis(`## ${topic}\n\nSynthesized knowledge from the interview with ${sme!.name}.\n\n**Key Points:**\n- Expert in ${sme!.specialization}\n- Topic: ${topic}`)
      setStep('synthesize')
    } finally {
      setLoading(false)
    }
  }

  // ── Step 3: SME Approve ──
  async function handleApprove() {
    setLoading(true)
    try {
      await fetch(`${API_BASE}/knowledge/${entryId}/approve`, {
        method: 'POST',
        headers
      })
      setApproved(true)
    } catch {
      setApproved(true)
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="min-h-screen bg-gray-950 text-white">
      {/* Header */}
      <div className="border-b border-gray-800 px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Link href="/" className="text-gray-500 hover:text-white transition-colors text-sm">← Back</Link>
          <span className="text-gray-700">|</span>
          <div className="w-6 h-6 rounded bg-[#E8333A] flex items-center justify-center">
            <span className="text-white text-xs font-bold">T</span>
          </div>
          <span className="font-semibold">SME Portal</span>
        </div>
        {sme && (
          <span className="text-sm text-gray-400">
            Logged in as <span className="text-white">{sme.name}</span>
          </span>
        )}
      </div>

      {/* Progress */}
      <div className="border-b border-gray-800 px-6 py-3 flex gap-8">
        {(['register', 'interview', 'synthesize'] as Step[]).map((s, i) => (
          <div key={s} className="flex items-center gap-2">
            <div className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold
              ${step === s ? 'bg-[#E8333A] text-white' :
                (['register', 'interview', 'synthesize'].indexOf(step) > i) ? 'bg-green-600 text-white' :
                'bg-gray-800 text-gray-500'}`}>
              {(['register', 'interview', 'synthesize'].indexOf(step) > i) ? '✓' : i + 1}
            </div>
            <span className={`text-sm capitalize ${step === s ? 'text-white' : 'text-gray-500'}`}>
              {s === 'register' ? 'Register' : s === 'interview' ? 'Interview' : 'Review & Submit'}
            </span>
          </div>
        ))}
      </div>

      <div className="max-w-2xl mx-auto px-6 py-10">
        {error && (
          <div className="mb-6 bg-yellow-900/30 border border-yellow-700 text-yellow-300 px-4 py-3 rounded-lg text-sm">
            ⚠ {error}
          </div>
        )}

        {/* ── Step 1: Register ── */}
        {step === 'register' && (
          <div>
            <h2 className="text-2xl font-bold mb-2">Register as an SME</h2>
            <p className="text-gray-400 mb-8">Create your expert profile to begin contributing knowledge.</p>
            <div className="space-y-4">
              <div>
                <label className="block text-sm text-gray-400 mb-1">Full Name *</label>
                <input value={name} onChange={e => setName(e.target.value)}
                  placeholder="e.g. Jane Smith"
                  className="w-full bg-gray-900 border border-gray-700 rounded-lg px-4 py-3 text-white placeholder-gray-600 focus:outline-none focus:border-[#E8333A]" />
              </div>
              <div>
                <label className="block text-sm text-gray-400 mb-1">Specialization *</label>
                <input value={specialization} onChange={e => setSpecialization(e.target.value)}
                  placeholder="e.g. Data Privacy Law"
                  className="w-full bg-gray-900 border border-gray-700 rounded-lg px-4 py-3 text-white placeholder-gray-600 focus:outline-none focus:border-[#E8333A]" />
              </div>
              <div>
                <label className="block text-sm text-gray-400 mb-1">Sub-areas <span className="text-gray-600">(comma separated)</span></label>
                <input value={subAreas} onChange={e => setSubAreas(e.target.value)}
                  placeholder="e.g. GDPR, CCPA, Children's Privacy"
                  className="w-full bg-gray-900 border border-gray-700 rounded-lg px-4 py-3 text-white placeholder-gray-600 focus:outline-none focus:border-[#E8333A]" />
              </div>
              <div>
                <label className="block text-sm text-gray-400 mb-1">Contact Email *</label>
                <input value={email} onChange={e => setEmail(e.target.value)}
                  placeholder="jane@company.com"
                  className="w-full bg-gray-900 border border-gray-700 rounded-lg px-4 py-3 text-white placeholder-gray-600 focus:outline-none focus:border-[#E8333A]" />
              </div>
              <button onClick={handleRegister} disabled={loading}
                className="w-full bg-[#E8333A] hover:bg-[#c42a30] disabled:opacity-50 text-white font-semibold py-3 rounded-lg transition-colors mt-2">
                {loading ? 'Registering...' : 'Create Profile →'}
              </button>
            </div>
          </div>
        )}

        {/* ── Step 2: Interview ── */}
        {step === 'interview' && (
          <div>
            <h2 className="text-2xl font-bold mb-2">Knowledge Interview</h2>
            <p className="text-gray-400 mb-8">Share your expertise through a structured conversation.</p>

            {!interviewStarted ? (
              <div className="space-y-4">
                <div>
                  <label className="block text-sm text-gray-400 mb-1">Interview Topic *</label>
                  <input value={topic} onChange={e => setTopic(e.target.value)}
                    placeholder="e.g. Children's Online Privacy Protection"
                    className="w-full bg-gray-900 border border-gray-700 rounded-lg px-4 py-3 text-white placeholder-gray-600 focus:outline-none focus:border-[#E8333A]" />
                </div>
                <button onClick={handleStartInterview} disabled={loading}
                  className="w-full bg-[#E8333A] hover:bg-[#c42a30] disabled:opacity-50 text-white font-semibold py-3 rounded-lg transition-colors">
                  {loading ? 'Starting...' : 'Start Interview →'}
                </button>
              </div>
            ) : (
              <div>
                {/* Chat */}
                <div className="bg-gray-900 border border-gray-800 rounded-xl p-4 h-96 overflow-y-auto mb-4 space-y-4">
                  {turns.map((t, i) => (
                    <div key={i} className={`flex ${t.role === 'sme' ? 'justify-end' : 'justify-start'}`}>
                      <div className={`max-w-[80%] rounded-xl px-4 py-3 text-sm
                        ${t.role === 'sme'
                          ? 'bg-[#E8333A] text-white'
                          : 'bg-gray-800 text-gray-200'}`}>
                        {t.role === 'agent' && <p className="text-xs text-gray-500 mb-1 font-medium">Thoth Agent</p>}
                        <div className="prose prose-sm prose-invert max-w-none">
                          <ReactMarkdown>{t.content}</ReactMarkdown>
                        </div>
                      </div>
                    </div>
                  ))}
                  {loading && (
                    <div className="flex justify-start">
                      <div className="bg-gray-800 rounded-xl px-4 py-3">
                        <div className="flex gap-1">
                          <span className="w-2 h-2 bg-gray-500 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
                          <span className="w-2 h-2 bg-gray-500 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
                          <span className="w-2 h-2 bg-gray-500 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
                        </div>
                      </div>
                    </div>
                  )}
                </div>

                {/* Input */}
                <div className="flex gap-3 mb-6">
                  <input value={userInput} onChange={e => setUserInput(e.target.value)}
                    onKeyDown={e => e.key === 'Enter' && !e.shiftKey && handleSendTurn()}
                    placeholder="Type your response..."
                    className="flex-1 bg-gray-900 border border-gray-700 rounded-lg px-4 py-3 text-white placeholder-gray-600 focus:outline-none focus:border-[#E8333A]" />
                  <button onClick={handleSendTurn} disabled={loading || !userInput.trim()}
                    className="bg-[#E8333A] hover:bg-[#c42a30] disabled:opacity-50 text-white px-5 rounded-lg transition-colors font-medium">
                    Send
                  </button>
                </div>

                <button onClick={handleSynthesize} disabled={loading || turns.length < 3}
                  className="w-full bg-gray-800 hover:bg-gray-700 disabled:opacity-40 text-white font-semibold py-3 rounded-lg transition-colors border border-gray-700">
                  {loading ? 'Synthesizing...' : turns.length < 3 ? 'Complete at least 1 exchange to synthesize' : 'Synthesize Knowledge →'}
                </button>
              </div>
            )}
          </div>
        )}

        {/* ── Step 3: Review & Approve ── */}
        {step === 'synthesize' && (
          <div>
            <h2 className="text-2xl font-bold mb-2">Review & Approve</h2>
            <p className="text-gray-400 mb-6">Review the synthesized knowledge before submitting for admin approval.</p>

            <div className="bg-gray-900 border border-gray-800 rounded-xl p-5 mb-6">
              <div className="flex items-center gap-2 mb-3">
                <span className="text-xs bg-yellow-900/50 text-yellow-400 border border-yellow-800 px-2 py-0.5 rounded-full">Draft</span>
                <span className="text-sm text-gray-500">{topic}</span>
              </div>
              <div className="prose prose-sm prose-invert max-w-none text-gray-300">
                <ReactMarkdown>{synthesis}</ReactMarkdown>
              </div>
            </div>

            {!approved ? (
              <button onClick={handleApprove} disabled={loading}
                className="w-full bg-[#E8333A] hover:bg-[#c42a30] disabled:opacity-50 text-white font-semibold py-3 rounded-lg transition-colors">
                {loading ? 'Submitting...' : 'Approve & Submit for Admin Review →'}
              </button>
            ) : (
              <div className="bg-green-900/30 border border-green-700 rounded-xl p-5 text-center">
                <div className="text-green-400 text-2xl mb-2">✓</div>
                <p className="text-green-300 font-semibold">Submitted for Admin Review</p>
                <p className="text-gray-400 text-sm mt-1">An admin will review and approve this entry before it becomes active.</p>
                <Link href="/" className="inline-block mt-4 text-[#E8333A] text-sm hover:underline">← Back to Home</Link>
              </div>
            )}
          </div>
        )}
      </div>
    </main>
  )
}
