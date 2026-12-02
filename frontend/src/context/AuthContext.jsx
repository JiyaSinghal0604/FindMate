import { createContext, useContext, useEffect, useState } from 'react'
import client from '../api/client.js'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const saved = localStorage.getItem('findmate_user')
      return saved ? JSON.parse(saved) : null
    } catch {
      return null
    }
  })
  const [loading, setLoading] = useState(() => !!localStorage.getItem('findmate_token'))

  async function refreshUser() {
    const token = localStorage.getItem('findmate_token')
    if (!token) {
      setUser(null)
      setLoading(false)
      return null
    }
    try {
      const res = await client.get('/auth/me')
      setUser(res.data)
      localStorage.setItem('findmate_user', JSON.stringify(res.data))
      return res.data
    } catch {
      localStorage.removeItem('findmate_token')
      localStorage.removeItem('findmate_user')
      setUser(null)
      return null
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    refreshUser()
  }, [])

  function loginSession(token, userData) {
    localStorage.setItem('findmate_token', token)
    localStorage.setItem('findmate_user', JSON.stringify(userData))
    setUser(userData)
  }

  function logout() {
    localStorage.removeItem('findmate_token')
    localStorage.removeItem('findmate_user')
    setUser(null)
  }

  return (
    <AuthContext.Provider value={{ user, loading, loginSession, logout, refreshUser }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}
