import { PublicClientApplication, type Configuration, type RedirectRequest } from '@azure/msal-browser'
import { resolveEntraConfig } from './entraConfig'

const resolvedEntra = resolveEntraConfig({
  clientId: import.meta.env.VITE_ENTRA_CLIENT_ID,
  tenantId: import.meta.env.VITE_ENTRA_TENANT_ID,
  apiScope: import.meta.env.VITE_ENTRA_API_SCOPE,
  redirectUri: import.meta.env.VITE_ENTRA_REDIRECT_URI ?? window.location.origin,
})

export const isEntraConfigured = resolvedEntra.enabled
export const apiScope = resolvedEntra.apiScope

export const msalConfig: Configuration = {
  auth: {
    clientId: resolvedEntra.clientId,
    authority: `https://login.microsoftonline.com/${resolvedEntra.tenantId}`,
    redirectUri: resolvedEntra.redirectUri || window.location.origin,
  },
  cache: {
    cacheLocation: 'sessionStorage',
  },
}

export const loginRequest: RedirectRequest = {
  scopes: resolvedEntra.enabled ? [resolvedEntra.apiScope] : [],
}

export const msalInstance = new PublicClientApplication(msalConfig)

export async function initializeMsal(): Promise<void> {
  await msalInstance.initialize()
  if (isEntraConfigured) {
    const response = await msalInstance.handleRedirectPromise()
    if (response?.account) {
      msalInstance.setActiveAccount(response.account)
    } else if (!msalInstance.getActiveAccount()) {
      const accounts = msalInstance.getAllAccounts()
      if (accounts.length > 0) {
        msalInstance.setActiveAccount(accounts[0])
      }
    }
  }
}
