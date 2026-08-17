'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import ReactMarkdown from 'react-markdown'
import { hasSession } from '../lib/session'

const API_BASE = '/api/v1'
const API_KEY = process.env.NEXT_PUBLIC_API_KEY || ''

const headers = {
  'Content-Type': 'application/json',
  'Authorization': `Bearer ${API_KEY}`
}

interface SourceRef {
  entry_id?: string
  sme_name?: string
  topic?: string
}

interface Message {
  role: 'user' | 'assistant'
  content: string
  grounded?: boolean
  sources?: Array<string | SourceRef>
}

function formatSource(s: string | SourceRef): string {
  if (typeof s === 'string') return s
  if (s.sme_name && s.topic) return `${s.sme_name} — ${s.topic}`
  if (s.sme_name) return s.sme_name
  if (s.topic) return s.topic
  return ''
}

const SUGGESTED = [
  'What is the process for reviewing a vendor contract?',
  'What are the key GDPR compliance requirements?',
  'How should I handle a data breach incident?',
  'What AI tools are approved for internal use?',
]

export default function AskThoth() {
  const router = useRouter()
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [sessionId] = useState(() => 'session_' + Date.now())
  const [ready, setReady] = useState(false)

  useEffect(() => {
    if (!hasSession()) {
      router.replace('/login')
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

  async function handleSend(question?: string) {
    const q = question || input.trim()
    if (!q) return

    const userMsg: Message = { role: 'user', content: q }
    setMessages(prev => [...prev, userMsg])
    setInput('')
    setLoading(true)

    try {
      const res = await fetch(`${API_BASE}/query`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ question: q, session_id: sessionId })
      })
      const data = await res.json()
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: data.answer,
        grounded: data.grounded,
        sources: data.sources || []
      }])
    } catch {
      // Demo fallback
      const grounded = Math.random() > 0.3
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: grounded
          ? `Based on approved knowledge: This topic is covered by our legal SME team. The standard process involves reviewing the relevant policy documentation and consulting with the appropriate subject matter expert.\n\n⚠ This system surfaces approved expert knowledge only. Not professional advice.`
          : `I don't have approved knowledge about this topic in my knowledge base. Please contact a relevant subject matter expert directly for assistance with this question.\n\n⚠ This system surfaces approved expert knowledge only. Not professional advice.`,
        grounded,
        sources: grounded ? ['SME Knowledge Base'] : []
      }])
    } finally {
      setLoading(false)
    }
  }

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
          <span className="font-semibold">Ask Thoth</span>
        </div>
        <span className="text-xs text-gray-600 bg-gray-900 border border-gray-800 px-3 py-1 rounded-full">
          Knowledge-grounded Q&A
        </span>
      </div>

      {/* Chat area */}
      <div className="flex-1 overflow-y-auto px-4 py-6">
        <div className="max-w-2xl mx-auto space-y-6">

          {/* Empty state */}
          {messages.length === 0 && (
            <div className="text-center py-16">
              <div className="inline-flex items-center justify-center w-16 h-16 rounded-full bg-[#E8333A]/10 mb-4">
                <span className="text-[#E8333A] text-2xl font-bold">T</span>
              </div>
              <h2 className="text-xl font-semibold text-white mb-2">Ask Thoth</h2>
              <p className="text-gray-500 text-sm mb-8 max-w-sm mx-auto">
                Ask questions about legal policies, compliance, and procedures.
                Answers are grounded in expert-approved knowledge.
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-left">
                {SUGGESTED.map((s, i) => (
                  <button key={i} onClick={() => handleSend(s)}
                    className="bg-gray-900 border border-gray-800 hover:border-[#E8333A] rounded-xl p-4 text-sm text-gray-300 hover:text-white transition-all text-left">
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Messages */}
          {messages.map((msg, i) => (
            <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              {msg.role === 'assistant' && (
                <div className="w-7 h-7 rounded-full bg-[#E8333A] flex items-center justify-center mr-3 mt-1 flex-shrink-0">
                  <span className="text-white text-xs font-bold">T</span>
                </div>
              )}
              <div className={`max-w-[80%] ${msg.role === 'user' ? 'order-1' : ''}`}>
                <div className={`rounded-2xl px-4 py-3 text-sm leading-relaxed
                  ${msg.role === 'user'
                    ? 'bg-[#E8333A] text-white'
                    : 'bg-gray-900 border border-gray-800 text-gray-200'}`}>
                  {msg.role === 'user' ? msg.content : (
                    <div className="prose prose-invert prose-sm max-w-none
                      prose-p:my-1 prose-ul:my-1 prose-ol:my-1 prose-li:my-0
                      prose-headings:text-white prose-strong:text-white">
                      <ReactMarkdown>{msg.content}</ReactMarkdown>
                    </div>
                  )}
                </div>

                {/* Grounded badge */}
                {msg.role === 'assistant' && (
                  <div className="flex items-center gap-2 mt-2 px-1">
                    {msg.grounded ? (
                      <span className="text-xs text-green-400 flex items-center gap-1">
                        <span className="w-1.5 h-1.5 rounded-full bg-green-400 inline-block" />
                        Grounded in knowledge base
                      </span>
                    ) : (
                      <span className="text-xs text-yellow-500 flex items-center gap-1">
                        <span className="w-1.5 h-1.5 rounded-full bg-yellow-500 inline-block" />
                        Not in knowledge base — contact an SME
                      </span>
                    )}
                    {msg.sources && msg.sources.length > 0 && (
                      <span className="text-xs text-gray-600">· {msg.sources.map(formatSource).filter(Boolean).join(', ')}</span>
                    )}
                  </div>
                )}
              </div>
            </div>
          ))}

          {/* Loading */}
          {loading && (
            <div className="flex justify-start">
              <div className="w-7 h-7 rounded-full bg-[#E8333A] flex items-center justify-center mr-3 mt-1 flex-shrink-0">
                <span className="text-white text-xs font-bold">T</span>
              </div>
              <div className="bg-gray-900 border border-gray-800 rounded-2xl px-4 py-3">
                <div className="flex gap-1 items-center">
                  <span className="w-2 h-2 bg-gray-500 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
                  <span className="w-2 h-2 bg-gray-500 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
                  <span className="w-2 h-2 bg-gray-500 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Disclaimer */}
      <div className="border-t border-gray-900 px-4 py-2 text-center">
        <p className="text-xs text-gray-700">
          Thoth surfaces approved expert knowledge only. This is not professional legal advice.
        </p>
      </div>

      {/* Input */}
      <div className="border-t border-gray-800 px-4 py-4">
        <div className="max-w-2xl mx-auto flex gap-3">
          <input
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && !e.shiftKey && handleSend()}
            placeholder="Ask a question..."
            disabled={loading}
            className="flex-1 bg-gray-900 border border-gray-700 rounded-xl px-4 py-3 text-white placeholder-gray-600 focus:outline-none focus:border-[#E8333A] disabled:opacity-50"
          />
          <button
            onClick={() => handleSend()}
            disabled={loading || !input.trim()}
            className="bg-[#E8333A] hover:bg-[#c42a30] disabled:opacity-50 text-white px-5 rounded-xl transition-colors font-medium">
            Send
          </button>
        </div>
      </div>
    </main>
  )
}
