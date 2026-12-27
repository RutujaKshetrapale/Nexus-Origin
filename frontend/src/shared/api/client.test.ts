import assert from 'node:assert/strict'
import { afterEach, describe, it } from 'node:test'
import { ApiError, apiRequest } from './client.ts'

const originalFetch = globalThis.fetch

afterEach(() => {
  globalThis.fetch = originalFetch
})

describe('apiRequest', () => {
  it('handles 204 No Content without parsing JSON', async () => {
    let capturedAuth: string | null = null
    let capturedCorrelationId: string | null = null

    globalThis.fetch = (async (_url: string | URL | Request, init?: RequestInit) => {
      const headers = new Headers(init?.headers)
      capturedAuth = headers.get('Authorization')
      capturedCorrelationId = headers.get('X-Correlation-ID')
      return new Response(null, { status: 204 })
    }) as typeof fetch

    const result = await apiRequest<void>('/api/v1/suppliers/123', {
      baseUrl: 'http://localhost:8080',
      method: 'DELETE',
      getAccessToken: async () => 'token-abc',
    })

    assert.equal(result, undefined)
    assert.equal(capturedAuth, 'Bearer token-abc')
    assert.ok(capturedCorrelationId)
  })

  it('parses RFC 9457 application/problem+json errors into ApiError', async () => {
    globalThis.fetch = (async () =>
      new Response(
        JSON.stringify({
          type: 'about:blank',
          title: 'Validation Error',
          status: 422,
          detail: 'Supplier code is required.',
          correlation_id: 'corr-422',
        }),
        {
          status: 422,
          headers: { 'content-type': 'application/problem+json' },
        },
      )) as typeof fetch

    await assert.rejects(
      () => apiRequest('/api/v1/suppliers', { baseUrl: 'http://localhost:8080' }),
      (err: unknown) => {
        assert.ok(err instanceof ApiError)
        assert.equal(err.status, 422)
        assert.equal(err.title, 'Validation Error')
        assert.equal(err.detail, 'Supplier code is required.')
        assert.equal(err.correlationId, 'corr-422')
        return true
      },
    )
  })

  it('handles 401 unauthorized and triggers onUnauthorized callback', async () => {
    let unauthorizedTriggered = false
    globalThis.fetch = (async () => new Response(null, { status: 401 })) as typeof fetch

    await assert.rejects(
      () =>
        apiRequest('/api/v1/identity/status', {
          baseUrl: 'http://localhost:8080',
          onUnauthorized: () => {
            unauthorizedTriggered = true
          },
        }),
      (err: unknown) => {
        assert.ok(err instanceof ApiError)
        assert.equal(err.isUnauthorized, true)
        assert.equal(err.isForbidden, false)
        return true
      },
    )

    assert.equal(unauthorizedTriggered, true)
  })

  it('handles 403 forbidden and normal JSON responses', async () => {
    globalThis.fetch = (async () =>
      new Response(JSON.stringify({ status: 'live' }), {
        status: 200,
        headers: { 'content-type': 'application/json' },
      })) as typeof fetch

    const ok = await apiRequest<{ status: string }>('/health/live', {
      baseUrl: 'http://localhost:8080',
    })
    assert.deepEqual(ok, { status: 'live' })

    globalThis.fetch = (async () => new Response(null, { status: 403 })) as typeof fetch

    await assert.rejects(
      () => apiRequest('/api/v1/identity/admin', { baseUrl: 'http://localhost:8080' }),
      (err: unknown) => {
        assert.ok(err instanceof ApiError)
        assert.equal(err.isForbidden, true)
        return true
      },
    )
  })
})
