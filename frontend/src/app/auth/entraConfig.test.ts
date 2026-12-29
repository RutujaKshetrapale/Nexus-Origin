import assert from 'node:assert/strict'
import { describe, it } from 'node:test'
import { resolveEntraConfig } from './entraConfig.ts'

describe('resolveEntraConfig', () => {
  it('returns enabled config with valid API scope', () => {
    const cfg = resolveEntraConfig({
      clientId: '11111111-1111-1111-1111-111111111111',
      tenantId: '22222222-2222-2222-2222-222222222222',
      apiScope: 'api://33333333-3333-3333-3333-333333333333/access_as_user',
      redirectUri: 'http://localhost:5173',
    })

    assert.equal(cfg.enabled, true)
    assert.equal(cfg.apiScope, 'api://33333333-3333-3333-3333-333333333333/access_as_user')
    assert.equal(cfg.clientId, '11111111-1111-1111-1111-111111111111')
    assert.equal(cfg.tenantId, '22222222-2222-2222-2222-222222222222')
  })

  it('rejects missing or empty API scope when Entra auth is enabled', () => {
    for (const badScope of [undefined, '', '   ']) {
      assert.throws(
        () =>
          resolveEntraConfig({
            clientId: '11111111-1111-1111-1111-111111111111',
            tenantId: '22222222-2222-2222-2222-222222222222',
            apiScope: badScope,
          }),
        /VITE_ENTRA_API_SCOPE/,
      )
    }
  })

  it('rejects placeholder API scope when Entra auth is enabled', () => {
    assert.throws(
      () =>
        resolveEntraConfig({
          clientId: '11111111-1111-1111-1111-111111111111',
          tenantId: '22222222-2222-2222-2222-222222222222',
          apiScope: 'api://<your-api-app-client-id>/access_as_user',
        }),
      /VITE_ENTRA_API_SCOPE/,
    )
  })

  it('preserves unconfigured local mode when Entra configuration is disabled', () => {
    const empty = resolveEntraConfig({})
    assert.equal(empty.enabled, false)
    assert.equal(empty.apiScope, '')

    const placeholders = resolveEntraConfig({
      clientId: '<your-spa-app-client-id>',
      tenantId: '<your-entra-tenant-id>',
      apiScope: 'api://<your-api-app-client-id>/access_as_user',
    })
    assert.equal(placeholders.enabled, false)
    assert.equal(placeholders.apiScope, '')
  })

  it('rejects partial Entra configuration when only clientId or tenantId is set', () => {
    assert.throws(
      () =>
        resolveEntraConfig({
          clientId: '11111111-1111-1111-1111-111111111111',
          tenantId: '',
        }),
      /Incomplete Microsoft Entra ID configuration/,
    )
    assert.throws(
      () =>
        resolveEntraConfig({
          clientId: '',
          tenantId: '22222222-2222-2222-2222-222222222222',
        }),
      /Incomplete Microsoft Entra ID configuration/,
    )
  })
})
