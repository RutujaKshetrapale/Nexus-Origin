import { createContext, useContext } from 'react'

export interface AuthUser {
  name: string
  username: string
}

export interface AuthContextValue {
  isConfigured: boolean
  isAuthenticated: boolean
  user: AuthUser | null
  authError: string | null
  signIn: () => Promise<void>
  signOut: () => Promise<void>
  getAccessToken: () => Promise<string | undefined>
  handleUnauthorized: () => void
  clearAuthError: () => void
}

export const AuthContext = createContext<AuthContextValue | null>(null)

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used inside AuthProvider.')
  }
  return ctx
}
