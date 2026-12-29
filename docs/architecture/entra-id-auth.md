# Microsoft Entra ID Authentication & Authorization Guide

NEXUS ORIGIN delegates **all user authentication and token issuance** to **Microsoft Entra ID** via **OAuth 2.0 / OpenID Connect**. Custom password storage, login endpoints, and custom JWT signing are explicitly prohibited.

## 1. App Registrations

Create two app registrations in your Microsoft Entra ID tenant:

### A. Backend API App Registration (`nexus-origin-api`)
1. **Expose an API:**
   - Set **Application ID URI**: `api://<API_CLIENT_ID>`
   - Add scope: `access_as_user` (Consent: Admins and users)
2. **Manifest / Token Configuration:**
   - Set `"requestedAccessTokenVersion": 2` (ensures v2.0 `iss` and `aud` claims).
   - Optional App Roles (for coarse-grained defaults): `Nexus.PlatformAdmin`, `Nexus.Buyer`, `Nexus.SupplierManager`, `Nexus.RiskAnalyst`.
3. **Record values (do NOT commit to Git):**
   - `ENTRA_TENANT_ID`: Directory (tenant) ID
   - `ENTRA_API_CLIENT_ID`: Application (client) ID
   - `ENTRA_API_AUDIENCE`: `api://<API_CLIENT_ID>` (must match v2 token `aud` claim)

### B. Frontend SPA App Registration (`nexus-origin-web`)
1. **Authentication (Platform: Single-page application):**
   - Redirect URI (local): `http://localhost:5173`
   - Enable **Authorization Code Flow with PKCE** (do not enable implicit grant).
2. **API Permissions:**
   - Add delegated permission: `nexus-origin-api` -> `access_as_user`.

## 2. Scopes, Issuer, Audience, and Tenant Validation

Every backend microservice validates incoming `Authorization: Bearer <access_token>` headers using `nexus_common.auth`:

- **JWKS Discovery / Keys:** `https://login.microsoftonline.com/<ENTRA_TENANT_ID>/discovery/v2.0/keys` (offloaded to a worker thread with a finite timeout and key caching enabled).
- **Accepted Algorithms:** `RS256` only.
- **Issuer (`iss`) validation:** `https://login.microsoftonline.com/<ENTRA_TENANT_ID>/v2.0`.
- **Audience (`aud`) validation:** Matches `ENTRA_API_AUDIENCE`.
- **Required Claims:** `exp`, `nbf`, `sub`, `iss`, `aud`, `oid`, and `tid`.
- **Single-Tenant Enforcement:** When `SINGLE_TENANT_AUTH=true` (default), `tid` must match `ENTRA_TENANT_ID`.
- **Authorization Helpers:**
  - `require_scopes(...)` enforces delegated OAuth `scp` claims (e.g., `access_as_user`).
  - `require_roles(...)` enforces application `roles` claims separately from delegated scopes.
- **Placeholder Protection:** Unresolved template values (`<your-...>`) are rejected at service startup.

## 3. Identity Service Role vs. Entra ID

| Responsibility | Microsoft Entra ID | `identity-service` |
| :--- | :--- | :--- |
| Password / MFA / SSO / OIDC login | Yes | No |
| Access token signing & JWKS | Yes | No |
| Application user profile (`oid` mapping) | No | Yes |
| Multi-tenant org memberships & RBAC permissions | No | Yes |

## 4. Local Development Modes & CORS

NEXUS ORIGIN supports two local development authentication modes (configured via `.env` and `frontend/.env`):

### Mode 1: Local Development Without Entra Registration (Default Local Mode)
1. Copy root `.env.example` to `.env` and populate the local infrastructure passwords (SQL Server, RabbitMQ, Azurite).
2. Keep `ENVIRONMENT=local`, `AUTH_ENABLED=false`, and empty `ENTRA_*` / `VITE_ENTRA_*` values.
   - `AUTH_ENABLED=false` is permitted **only** when `ENVIRONMENT=local` or `ENVIRONMENT=test`. Services fail fast at startup if `AUTH_ENABLED=false` is used in `staging`, `production`, or any other environment.
   - Empty `ENTRA_TENANT_ID` and `ENTRA_API_AUDIENCE` are permitted **only** when `AUTH_ENABLED=false` in `local` or `test`.
   - Backend endpoints protected by `require_scopes(..., "access_as_user")` inject a deterministic local-dev principal (`00000000-0000-0000-0000-000000000000`) so local container/integration workflows run without a tenant registration.
   - The frontend enters its unconfigured-authentication state (`Entra ID: Awaiting .env setup`) without invoking MSAL redirect or `User.Read` fallbacks.

### Mode 2: Entra-Authenticated Development (Real App Registration)
1. Create the API and SPA app registrations described in Section 1.
2. In `.env` (and `frontend/.env` when running Vite outside Docker), set `AUTH_ENABLED=true` and populate real non-placeholder values for `ENTRA_TENANT_ID`, `ENTRA_API_CLIENT_ID`, `ENTRA_API_AUDIENCE`, `ENTRA_ISSUER`, `ENTRA_JWKS_URL`, `VITE_ENTRA_CLIENT_ID`, `VITE_ENTRA_TENANT_ID`, and `VITE_ENTRA_API_SCOPE`.
   - When `AUTH_ENABLED=true`, unresolved `<your-...>` placeholders and empty `ENTRA_TENANT_ID` / `ENTRA_API_AUDIENCE` values are rejected at service startup in all environments (including `local` and `test`).
   - In the frontend, `VITE_ENTRA_API_SCOPE` is mandatory whenever Entra authentication is enabled and fails configuration clearly if missing, empty, or left as a placeholder (there is no fallback to `User.Read`).

### CORS & Vite Proxy
- For local frontend development, Vite proxies `/api/*` to the API Gateway (`http://gateway:80` inside Compose, `http://localhost:8080` on the host). In Stage 2+ and production, the API Gateway acts as the authoritative CORS enforcement boundary.
