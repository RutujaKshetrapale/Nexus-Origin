export interface EntraEnvInput {
  clientId?: string
  tenantId?: string
  apiScope?: string
  redirectUri?: string
}

export interface ResolvedEntraConfig {
  enabled: boolean
  clientId: string
  tenantId: string
  apiScope: string
  redirectUri: string
}

const PLACEHOLDER_RE = /<[^>]+>/

function isPlaceholder(value: string): boolean {
  return PLACEHOLDER_RE.test(value)
}

function isConfiguredValue(value: string): boolean {
  return Boolean(value) && !isPlaceholder(value)
}

export function resolveEntraConfig(env: EntraEnvInput): ResolvedEntraConfig {
  const clientId = (env.clientId ?? '').trim()
  const tenantId = (env.tenantId ?? '').trim()
  const apiScope = (env.apiScope ?? '').trim()
  const redirectUri = (env.redirectUri ?? '').trim()

  const hasClientId = isConfiguredValue(clientId)
  const hasTenantId = isConfiguredValue(tenantId)

  if (!hasClientId && !hasTenantId) {
    return {
      enabled: false,
      clientId: '00000000-0000-0000-0000-000000000000',
      tenantId: 'common',
      apiScope: '',
      redirectUri,
    }
  }

  if (!hasClientId || !hasTenantId) {
    throw new Error(
      'Incomplete Microsoft Entra ID configuration: both VITE_ENTRA_CLIENT_ID and VITE_ENTRA_TENANT_ID must be set together.',
    )
  }

  if (!isConfiguredValue(apiScope)) {
    throw new Error(
      'Invalid Microsoft Entra ID configuration: VITE_ENTRA_API_SCOPE must be set to a valid API scope (for example, api://<api-client-id>/access_as_user) when Entra authentication is enabled.',
    )
  }

  return {
    enabled: true,
    clientId,
    tenantId,
    apiScope,
    redirectUri,
  }
}
