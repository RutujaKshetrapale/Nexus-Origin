export interface ProblemDetails {
  type?: string
  title?: string
  status?: number
  detail?: string
  instance?: string
  correlation_id?: string
}

export class ApiError extends Error {
  readonly status: number
  readonly title: string
  readonly detail: string
  readonly correlationId?: string
  readonly problem?: ProblemDetails

  constructor(options: {
    status: number
    title: string
    detail: string
    correlationId?: string
    problem?: ProblemDetails
  }) {
    super(options.detail || options.title)
    this.name = 'ApiError'
    this.status = options.status
    this.title = options.title
    this.detail = options.detail
    this.correlationId = options.correlationId
    this.problem = options.problem
  }

  get isUnauthorized(): boolean {
    return this.status === 401
  }

  get isForbidden(): boolean {
    return this.status === 403
  }
}

export interface ApiRequestOptions extends RequestInit {
  baseUrl?: string
  accessToken?: string
  getAccessToken?: () => Promise<string | undefined>
  onUnauthorized?: () => void
}

function getDefaultBaseUrl(): string {
  const metaEnv = (import.meta as unknown as { env?: Record<string, string | undefined> }).env
  return (metaEnv?.VITE_API_BASE_URL ?? '').replace(/\/$/, '')
}

export async function apiRequest<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
  const {
    baseUrl = getDefaultBaseUrl(),
    accessToken,
    getAccessToken,
    onUnauthorized,
    headers,
    ...rest
  } = options

  const mergedHeaders = new Headers(headers)
  mergedHeaders.set('Accept', 'application/json, application/problem+json')
  if (!mergedHeaders.has('X-Correlation-ID')) {
    mergedHeaders.set('X-Correlation-ID', crypto.randomUUID())
  }

  const token = accessToken ?? (getAccessToken ? await getAccessToken() : undefined)
  if (token) {
    mergedHeaders.set('Authorization', `Bearer ${token}`)
  }

  const response = await fetch(`${baseUrl}${path}`, {
    ...rest,
    headers: mergedHeaders,
  })

  if (response.status === 401) {
    onUnauthorized?.()
  }

  if (!response.ok) {
    const contentType = response.headers.get('content-type') ?? ''
    if (contentType.includes('application/problem+json')) {
      const problem = (await response.json()) as ProblemDetails
      throw new ApiError({
        status: problem.status ?? response.status,
        title: problem.title ?? 'Request Failed',
        detail: problem.detail ?? `API request failed (${response.status})`,
        correlationId: problem.correlation_id,
        problem,
      })
    }

    if (response.status === 401) {
      throw new ApiError({
        status: 401,
        title: 'Unauthorized',
        detail: 'Authentication is required or your session has expired.',
      })
    }

    if (response.status === 403) {
      throw new ApiError({
        status: 403,
        title: 'Forbidden',
        detail: 'You do not have permission to perform this action.',
      })
    }

    throw new ApiError({
      status: response.status,
      title: 'HTTP Error',
      detail: `API request failed (${response.status}) for ${path}`,
    })
  }

  if (response.status === 204 || response.headers.get('content-length') === '0') {
    return undefined as T
  }

  return (await response.json()) as T
}
