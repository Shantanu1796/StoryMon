import { createContext, useContext, useEffect, useMemo, useState } from 'react'
import { getMe, login as loginRequest, signup as signupRequest, verifyEmail as verifyEmailRequest } from '../api/auth'

const TOKEN_KEY = 'storymon_access_token'
const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => window.localStorage.getItem(TOKEN_KEY))
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true
    if (!token) {
      setLoading(false)
      return () => { active = false }
    }
    getMe(token)
      .then((profile) => { if (active) setUser(profile) })
      .catch(() => {
        window.localStorage.removeItem(TOKEN_KEY)
        if (active) { setToken(null); setUser(null) }
      })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [token])

  const acceptSession = (session) => {
    window.localStorage.setItem(TOKEN_KEY, session.access_token)
    setToken(session.access_token)
    setUser(session.user)
  }

  const value = useMemo(() => ({
    token,
    user,
    loading,
    login: async (credentials) => {
      const session = await loginRequest(credentials)
      acceptSession(session)
      return session
    },
    signup: async (details) => signupRequest(details),
    verifyEmail: async (tokenValue) => {
      acceptSession(await verifyEmailRequest(tokenValue))
    },
    logout: () => {
      window.localStorage.removeItem(TOKEN_KEY)
      setToken(null)
      setUser(null)
    },
  }), [token, user, loading])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside AuthProvider')
  return context
}

