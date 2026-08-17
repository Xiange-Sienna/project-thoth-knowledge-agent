export type Role = 'sme' | 'admin' | 'user'

export interface SessionData {
  role: Role
  email: string
  token: string
}

const STORAGE_KEY = 'thoth_session'

export function readSession(): SessionData | null {
  if (typeof window === 'undefined') return null
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    if (!raw) return null
    return JSON.parse(raw) as SessionData
  } catch {
    return null
  }
}

export function writeSession(session: SessionData) {
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(session))
}

export function clearSession() {
  window.localStorage.removeItem(STORAGE_KEY)
}

export function roleRoute(role: Role) {
  if (role === 'sme') return '/sme'
  if (role === 'admin') return '/admin'
  return '/ask'
}

export function hasSession() {
  return Boolean(readSession())
}
