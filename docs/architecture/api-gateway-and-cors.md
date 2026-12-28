# API Gateway Routing and CORS Architecture

This document defines the local Stage 2 Nginx API Gateway (`gateway` on `nexus-net:80` / host `localhost:8080`) and frontend proxy behavior.

## 1. Gateway Routing Table

| API Prefix | Health Proxy Route | Upstream Container & Port | Active Profiles |
|---|---|---|---|
| `/api/v1/identity/` | `/health/identity/{live,ready}` | `identity-service:8001` | `core`, `operations`, `ai`, `all` |
| `/api/v1/suppliers/` | `/health/suppliers/{live,ready}` | `supplier-service:8002` | `core`, `operations`, `ai`, `all` |
| `/api/v1/procurement/` | `/health/procurement/{live,ready}` | `procurement-service:8003` | `operations`, `all` |
| `/api/v1/documents/` | `/health/documents/{live,ready}` | `document-service:8004` | `operations`, `all` |
| `/api/v1/shipments/` | `/health/shipments/{live,ready}` | `shipment-service:8005` | `operations`, `all` |
| `/api/v1/inventory/` | `/health/inventory/{live,ready}` | `inventory-service:8006` | `operations`, `all` |
| `/api/v1/risks/`, `/api/v1/risk/` | `/health/risks/{live,ready}`, `/health/risk/{live,ready}` | `risk-service:8007` | `ai`, `all` |
| `/api/v1/ai/` | `/health/ai/{live,ready}` | `ai-orchestration-service:8008` | `ai`, `all` |

- **Note on `/api/v1/risk` vs `/api/v1/risks`:** Existing `risk-service` code exposes `/api/v1/risk/status`, while the gateway specification includes `/api/v1/risks/`. Nginx matches `^/api/v1/risks?(/|$)` and preserves the original request path for both forms.
- **Dynamic DNS resolution:** Nginx uses Docker's embedded resolver (`127.0.0.11`) and variable-based `proxy_pass` targets so inactive profiles never prevent Nginx startup, returning RFC 9457 `502 Bad Gateway` (`application/problem+json`) when a profile-gated upstream is inactive.
- **Pass-through semantics:** Nginx performs zero authentication/token validation and forwards `Authorization`, `X-Correlation-ID`, `traceparent`, and `tracestate` verbatim with `5s` connect and `60s` read/send timeouts.

## 2. Authoritative CORS Policy

1. **Same-Origin SPA Development (`http://localhost:5173`):**
   - Browser requests target relative paths (`/api/v1/...`) via `frontend/src/shared/api/client.ts`.
   - Vite proxies `/api` -> `http://gateway:80` inside Docker Compose (`VITE_API_PROXY_TARGET=http://gateway:80`), or `http://localhost:8080` when Vite runs directly on the host.
   - Because browser requests are same-origin (`localhost:5173`), no browser CORS headers are needed.
2. **Direct Gateway Access (`http://localhost:8080`):**
   - **Nginx is the single authoritative CORS enforcement point** for external callers hitting `http://localhost:8080`, allowing only explicit origins (`http://localhost:5173`, `http://127.0.0.1:5173`).
   - Backend containers behind `gateway` run with `CORS_ORIGINS=[]` in Docker Compose (disabling FastAPI `CORSMiddleware` behind Nginx), and Nginx also strips any upstream `Access-Control-*` headers via `proxy_hide_header` so duplicate CORS headers cannot occur.
   - `OPTIONS` preflight requests are handled consistently at the gateway (`204 No Content` with `Access-Control-*` headers for approved origins; `204` without `Access-Control-Allow-Origin` for unapproved origins).
3. **Standalone Host Backend Debugging:**
   - When running a Python service directly on the host without Nginx, `.env` `CORS_ORIGINS=["http://localhost:5173"]` enables FastAPI `CORSMiddleware` for direct local debugging.
