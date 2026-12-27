import { InteractionRequiredAuthError } from '@azure/msal-browser'
import { MsalProvider, useIsAuthenticated, useMsal } from '@azure/msal-react'
import { useCallback, useMemo, useState, type ReactNode } from 'react'
import { AuthContext, type AuthContextValue, type AuthUser } from './authContext'
import { isEntraConfigured, loginRequest, msalInstance } from './msalConfig'

function ConfiguredAuthState({ children }: { children: ReactNode }) {
  const { instance, accounts } = useMsal()
  const isAuthenticated = useIsAuthenticated()
  const [authError, setAuthError] = useState<string | null>(null)

  const activeAccount = instance.getActiveAccount() ?? accounts[0] ?? null

  const user = useMemo<AuthUser | null>(() => {
    if (!activeAccount) {
      return null
    }
    return {
      name: activeAccount.name ?? activeAccount.username,
      username: activeAccount.username,
    }
  }, [activeAccount])

  const signIn = useCallback(async () => {
    setAuthError(null)
    try {
      await instance.loginRedirect(loginRequest)
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : 'Sign-in failed.')
    }
  }, [instance])

  const signOut = useCallback(async () => {
    setAuthError(null)
    try {
      await instance.logoutRedirect({ account: activeAccount ?? undefined })
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : 'Sign-out failed.')
    }
  }, [instance, activeAccount])

  const getAccessToken = useCallback(async (): Promise<string | undefined> => {
    if (!activeAccount) {
      return undefined
    }
    try {
      const result = await instance.acquireTokenSilent({
        ...loginRequest,
        account: activeAccount,
      })
      return result.accessToken
    } catch (err) {
      if (err instanceof InteractionRequiredAuthError) {
        setAuthError('Your session has expired. Please sign in again.')
        await instance.acquireTokenRedirect({
          ...loginRequest,
          account: activeAccount,
        })
        return undefined
      }
      setAuthError(err instanceof Error ? err.message : 'Failed to acquire access token.')
      throw err
    }
  }, [instance, activeAccount])

  const handleUnauthorized = useCallback(() => {
    setAuthError('Session expired or unauthorized. Please sign in again.')
  }, [])

  const clearAuthError = useCallback(() => setAuthError(null), [])

  const value = useMemo<AuthContextValue>(
    () => ({
      isConfigured: true,
      isAuthenticated,
      user,
      authError,
      signIn,
      signOut,
      getAccessToken,
      handleUnauthorized,
      clearAuthError,
    }),
    [
      isAuthenticated,
      user,
      authError,
      signIn,
      signOut,
      getAccessToken,
      handleUnauthorized,
      clearAuthError,
    ],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [unconfiguredError, setUnconfiguredError] = useState<string | null>(null)

  const fallbackValue = useMemo<AuthContextValue>(
    () => ({
      isConfigured: false,
      isAuthenticated: false,
      user: null,
      authError: unconfiguredError,
      signIn: async () => {
        setUnconfiguredError(
          'Microsoft Entra ID is not configured. Populate frontend/.env from .env.example.',
        )
      },
      signOut: async () => {},
      getAccessToken: async () => undefined,
      handleUnauthorized: () => {
        setUnconfiguredError('Authentication is required for this operation.')
      },
      clearAuthError: () => setUnconfiguredError(null),
    }),
    [unconfiguredError],
  )

  if (!isEntraConfigured) {
    return <AuthContext.Provider value={fallbackValue}>{children}</AuthContext.Provider>
  }

  return (
    <MsalProvider instance={msalInstance}>
      <ConfiguredAuthState>{children}</ConfiguredAuthState>
    </MsalProvider>
  )
}
