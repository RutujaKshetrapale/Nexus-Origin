# NEXUS ORIGIN

Enterprise Supply Chain Intelligence Platform built with a local-first microservices architecture targeting Microsoft Azure.

## Implementation Status

- **Stage 1 (Completed):** Repository foundation, Architecture Decision Records (ADRs) and Entra ID authentication docs, `nexus-common` and `nexus-contracts` shared libraries, eight runnable FastAPI service skeletons, per-service Alembic migration directories, and the React + TypeScript + Vite SPA scaffold.
- **Stage 2 (Infrastructure Implemented — Runtime Validation Pending Local Docker Daemon):** Docker Compose profiles (`core`, `operations`, `ai`, `all`), SQL Server 2022 + idempotent database/principal provisioning (`database/sql/init-databases.sql`), RabbitMQ (`nexus.events`, `nexus.dlx`, `nexus.dlq`), Azurite storage emulator, Nginx API Gateway, Vite `/api` proxy, local auth-disabled and Entra-authenticated development modes, and GitHub Actions CI workflow are implemented in the repository.
  - **Validated:** Frontend tests/lint/build, backend shared-library and all eight service unit test suites (`ENVIRONMENT=test`, `AUTH_ENABLED=false`), and `docker compose --profile <profile> config -q` across `core`, `operations`, `ai`, and `all`.
  - **Not yet runtime-validated locally:** Live container startup, `sql-init` / `rabbitmq-init` execution, Nginx-to-backend proxying, and local Docker image builds require a running Docker Desktop daemon with sufficient host RAM (image builds also run in GitHub Actions CI).
- **Stage 3 (Not Started):** Domain schemas, Alembic migrations, messaging/storage adapters, and business module implementation.

## Technology Stack

- **Frontend:** React 19, TypeScript, Vite 8, Tailwind CSS, TanStack Query, React Router, Microsoft Entra ID (`@azure/msal-browser`, `@azure/msal-react`)
- **Backend:** Python 3.13 (Docker/CI target), FastAPI, SQLAlchemy 2.x (async via `aioodbc` + ODBC Driver 18), Pydantic v2, Alembic, `PyJWT[crypto]`
- **API Gateway:** Nginx (`nginx:1.29.7-alpine`)
- **Database:** Azure SQL (SQL Server 2022 `mcr.microsoft.com/mssql/server:2022-CU22-ubuntu-22.04` locally) with strict database-per-service isolation
- **Messaging:** RabbitMQ (`rabbitmq:4.4.2-management-alpine`) locally / Azure Service Bus in production
- **Object Storage:** Azurite (`mcr.microsoft.com/azure-storage/azurite:3.33.0`) locally / Azure Blob Storage in production

## Architecture Overview

```text
Browser (http://localhost:5173)
  │  Same-origin /api/* via Vite dev proxy
  ▼
Nginx API Gateway (gateway:80 / http://127.0.0.1:8080)
  ├── /api/v1/identity/*     ──► identity-service:8001      ──► nexus_identity
  ├── /api/v1/suppliers/*    ──► supplier-service:8002      ──► nexus_supplier
  ├── /api/v1/procurement/*  ──► procurement-service:8003   ──► nexus_procurement
  ├── /api/v1/documents/*    ──► document-service:8004      ──► nexus_document  (+ Azurite :10000)
  ├── /api/v1/shipments/*    ──► shipment-service:8005      ──► nexus_shipment
  ├── /api/v1/inventory/*    ──► inventory-service:8006     ──► nexus_inventory
  ├── /api/v1/risk(s)/*      ──► risk-service:8007          ──► nexus_risk
  └── /api/v1/ai/*           ──► ai-orchestration-service:8008 ──► nexus_ai
                                         ▲
                                         │ AMQP (nexus.events / nexus.dlx / nexus.dlq)
                                         ▼
                                    rabbitmq:5672
```

### Repository Layout

- `frontend/` — React + TypeScript + Vite SPA (`Dockerfile`, `.env.example`, `vite.config.ts`)
- `backend/libs/nexus-common/` — Cross-cutting FastAPI/SQLAlchemy/Entra ID auth, health, logging, and RFC 9457 error handling
- `backend/libs/nexus-contracts/` — Versioned `EventEnvelope` and shared primitive enums (`CurrencyCode`, `EventTopic`)
- `backend/services/` — Eight bounded microservices with individual `Dockerfile`s and `pyproject.toml`s
- `database/` — Per-service Alembic migration directories (`database/<service>/`) and idempotent SQL initialization (`database/sql/init-databases.sql`)
- `infra/nginx/` — Nginx API Gateway configuration (`nginx.conf`, `proxy_common.inc`)
- `docs/architecture/` — ADRs and guides for Entra ID auth, gateway/CORS, and local messaging/storage
- `.github/workflows/ci.yml` — Continuous integration workflow for frontend, backend libraries/services, and Compose validation

## Local Prerequisites

- **Docker Desktop** (Linux containers / WSL 2) with **Docker Compose** (`v2+` / `v5+`)
- **Host Resources:** At least **8 GB RAM** recommended (16 GB+ recommended for running the full `all` profile simultaneously with SQL Server 2022, RabbitMQ, Azurite, Vite, and all eight Python services)
- **Python 3.13+** (Docker images and CI standardize on Python 3.13; `unixodbc-dev` and Microsoft ODBC Driver 18 for SQL Server are installed inside service images)
- **Node.js 24+** and **npm**

## Environment Setup

1. Copy the root template to `.env` (never commit `.env`):
   ```bash
   cp .env.example .env
   ```
2. Populate strong, unique passwords for:
   - `MSSQL_SA_PASSWORD` (used **only** by `mssql` and the one-shot `sql-init` container)
   - `RABBITMQ_USER` and `RABBITMQ_PASSWORD`
   - All 16 per-service SQL principals (`<SERVICE>_APP_PASSWORD` and `<SERVICE>_MIGRATOR_PASSWORD`)
3. Set `RABBITMQ_URL` and every `<SERVICE>_DATABASE_URL` / `<SERVICE>_MIGRATION_DATABASE_URL` with **URL-encoded** passwords (runtime containers use `mssql:1433`; host-run migrations use `localhost:1433`).
4. Set `DOCUMENT_STORAGE_CONNECTION_STRING` for Azurite (`AccountName=devstoreaccount1` and the local emulator `AccountKey`).
5. *(Optional, for running Vite directly on the host)* Copy `frontend/.env.example` to `frontend/.env` and align `VITE_ENTRA_*` values with root `.env`.

> [!NOTE]
> `BaseServiceSettings` searches `(".env", "../../.env", "../../../.env")`, so host runs from the repository root, `backend/`, or a service directory resolve root `.env` consistently. Process environment variables injected by Docker Compose always take precedence.

## Authentication Modes

### Mode 1: Local Authentication-Disabled Mode (Default)

For local infrastructure/container testing without a Microsoft Entra ID app registration:
- Set `ENVIRONMENT=local` and `AUTH_ENABLED=false` in `.env`.
- Leave `ENTRA_TENANT_ID`, `ENTRA_API_CLIENT_ID`, `ENTRA_API_AUDIENCE`, `ENTRA_ISSUER`, `ENTRA_JWKS_URL`, and `VITE_ENTRA_*` empty.
- **Backend behavior:** Endpoints protected by `require_scopes(...)` inject a deterministic local-dev principal (`entra_oid = 00000000-0000-0000-0000-000000000000`). Setting `AUTH_ENABLED=false` outside `local` or `test` fails fast at startup.
- **Frontend behavior:** The SPA renders in its unconfigured state (`Entra ID: Awaiting .env setup`) without invoking MSAL redirects or `User.Read` fallbacks.

### Mode 2: Entra-Authenticated Development

For testing real Microsoft Entra ID OAuth 2.0 / OIDC login and JWT validation:
- Follow [docs/architecture/entra-id-auth.md](docs/architecture/entra-id-auth.md) to create the `nexus-origin-api` and `nexus-origin-web` app registrations.
- Set `AUTH_ENABLED=true` and populate real non-placeholder values for `ENTRA_TENANT_ID`, `ENTRA_API_AUDIENCE`, `ENTRA_ISSUER`, `ENTRA_JWKS_URL`, `VITE_ENTRA_CLIENT_ID`, `VITE_ENTRA_TENANT_ID`, and `VITE_ENTRA_API_SCOPE`.
- Unresolved `<your-...>` placeholders or missing `ENTRA_TENANT_ID` / `ENTRA_API_AUDIENCE` / `VITE_ENTRA_API_SCOPE` values are rejected at startup when auth is enabled.

## Docker Compose Profiles & Commands

| Profile | Active Services |
|---|---|
| `core` | `mssql`, `sql-init`, `rabbitmq`, `rabbitmq-init`, `azurite`, `gateway`, `frontend`, `identity-service`, `supplier-service` |
| `operations` | All `core` services + `procurement-service`, `document-service`, `shipment-service`, `inventory-service` |
| `ai` | All `core` services + `risk-service`, `ai-orchestration-service` |
| `all` | All infrastructure, gateway, frontend, and all eight microservices |

Common commands:

```bash
# Validate Compose configuration for a profile
docker compose --profile core config -q

# Build and start a profile in the background
docker compose --profile core up -d --build
docker compose --profile operations up -d --build
docker compose --profile ai up -d --build
docker compose --profile all up -d --build

# Inspect container status and logs
docker compose --profile all ps
docker compose --profile core logs -f gateway identity-service

# Stop containers while preserving persistent volumes (mssql_data, rabbitmq_data, azurite_data)
docker compose --profile all down
```

> [!WARNING]
> Do not run `docker compose down -v` unless you intentionally want to wipe `mssql_data`, `rabbitmq_data`, and `azurite_data`.

## Service Ports, Gateway Routes & Infrastructure Endpoints

### Host-Bound Ports (`127.0.0.1` only)

| Component | Host Port | Purpose |
|---|---|---|
| `frontend` | `5173` | React + Vite dev server (`http://localhost:5173`) |
| `gateway` | `8080` | Nginx API Gateway (`http://localhost:8080`) |
| `mssql` | `1433` | SQL Server 2022 TDS endpoint |
| `rabbitmq` | `5672` | AMQP 0-9-1 broker |
| `rabbitmq` | `15672` | RabbitMQ Management UI & HTTP API (`http://localhost:15672`) |
| `azurite` | `10000` | Blob endpoint (`http://127.0.0.1:10000/devstoreaccount1`) |
| `azurite` | `10001` | Queue endpoint (`http://127.0.0.1:10001/devstoreaccount1`) |
| `azurite` | `10002` | Table endpoint (`http://127.0.0.1:10002/devstoreaccount1`) |

### Internal Microservice Ports & Nginx Gateway Routes

Backend microservices expose ports only on the internal `nexus-net` Docker bridge network and are reached externally through `gateway` (`http://localhost:8080`) or Vite's `/api` proxy:

| Service | Internal Port | API Prefix | Health Proxy Routes |
|---|---|---|---|
| `identity-service` | `8001` | `/api/v1/identity/*` | `/health/identity/{live,ready}` |
| `supplier-service` | `8002` | `/api/v1/suppliers/*` | `/health/suppliers/{live,ready}` |
| `procurement-service` | `8003` | `/api/v1/procurement/*` | `/health/procurement/{live,ready}` |
| `document-service` | `8004` | `/api/v1/documents/*` | `/health/documents/{live,ready}` |
| `shipment-service` | `8005` | `/api/v1/shipments/*` | `/health/shipments/{live,ready}` |
| `inventory-service` | `8006` | `/api/v1/inventory/*` | `/health/inventory/{live,ready}` |
| `risk-service` | `8007` | `/api/v1/risk/*`, `/api/v1/risks/*` | `/health/risk/{live,ready}`, `/health/risks/{live,ready}` |
| `ai-orchestration-service` | `8008` | `/api/v1/ai/*` | `/health/ai/{live,ready}` |

Gateway behavior ([infra/nginx/nginx.conf](infra/nginx/nginx.conf)):
- `/health/live` returns `200 {"status":"live","service":"api-gateway"}`.
- Forwards `Authorization`, `X-Correlation-ID`, `traceparent`, and `tracestate` verbatim.
- Strips any upstream `Access-Control-*` headers and acts as the single external CORS authority (`http://localhost:5173`, `http://127.0.0.1:5173`); backend containers run with `CORS_ORIGINS=[]`.
- Returns RFC 9457 `application/problem+json` `502 Bad Gateway` when an upstream service is inactive in the current Compose profile, and `404` for unmatched routes.

### RabbitMQ & Azurite Details

- **RabbitMQ Management UI:** Open `http://localhost:15672` and log in with `RABBITMQ_USER` / `RABBITMQ_PASSWORD` from `.env`. `rabbitmq-init` idempotently declares durable topic exchanges `nexus.events` and `nexus.dlx`, durable classic queue `nexus.dlq`, and binding `nexus.dlx -> nexus.dlq` (`#`).
- **Azurite Endpoints:** Containerized `document-service` connects via `http://azurite:10000/devstoreaccount1` (`DOCUMENT_STORAGE_CONNECTION_STRING` / `AZURE_STORAGE_CONNECTION_STRING`). Host tools connect via `http://127.0.0.1:10000/devstoreaccount1`.

## Database-per-Service Design

`sql-init` runs [database/sql/init-databases.sql](database/sql/init-databases.sql) idempotently using UTF-16LE hex-encoded SQLCMD variables (preventing password-escaping/injection issues and preserving existing databases/passwords across reruns):

| Service | Logical Database | Migrator Principal (`db_ddladmin`, `db_datareader`, `db_datawriter`) | Runtime Principal (`db_datareader`, `db_datawriter`, `EXECUTE`) |
|---|---|---|---|
| `identity-service` | `nexus_identity` | `nexus_identity_migrator` | `nexus_identity_app` |
| `supplier-service` | `nexus_supplier` | `nexus_supplier_migrator` | `nexus_supplier_app` |
| `procurement-service` | `nexus_procurement` | `nexus_procurement_migrator` | `nexus_procurement_app` |
| `document-service` | `nexus_document` | `nexus_document_migrator` | `nexus_document_app` |
| `shipment-service` | `nexus_shipment` | `nexus_shipment_migrator` | `nexus_shipment_app` |
| `inventory-service` | `nexus_inventory` | `nexus_inventory_migrator` | `nexus_inventory_app` |
| `risk-service` | `nexus_risk` | `nexus_risk_migrator` | `nexus_risk_app` |
| `ai-orchestration-service` | `nexus_ai` | `nexus_ai_migrator` | `nexus_ai_app` |

Runtime containers receive only their own `DATABASE_URL` with `*_app` credentials—never `sa` or sibling service credentials.

## Local Testing Without Docker

```bash
# Frontend tests, lint, and production build
cd frontend
npm ci
npm test
npm run lint
npm run build
```

For Python shared-library and service unit tests from a local virtual environment (with `nexus-contracts`, `nexus-common`, and service `src` on `PYTHONPATH` or editable-installed; service `tests/conftest.py` sets `ENVIRONMENT=test` and `AUTH_ENABLED=false` deterministically without relying on `.env`):

```bash
ENVIRONMENT=test AUTH_ENABLED=false pytest backend/libs/nexus-contracts/tests backend/libs/nexus-common/tests
pytest backend/services/identity-service/tests
```

## Troubleshooting

- **Docker daemon / WSL 2 fails to start or crashes under load:** Ensure Docker Desktop is running (`docker desktop status`) and at least ~3–4 GB of free host RAM is available before starting `mssql` and service containers. Use `--profile core` instead of `--profile all` on constrained machines.
- **SQL login or URL connection errors:** Special characters (`@`, `:`, `/`, `?`, `#`, `%`, `&`) in `.env` passwords must be percent-encoded in `*_DATABASE_URL`, `*_MIGRATION_DATABASE_URL`, and `RABBITMQ_URL`, while raw passwords are kept in `*_PASSWORD`.
- **`502 Bad Gateway` from Nginx on `/api/v1/<service>/*`:** Expected when that service's Compose profile is not active (for example, calling `/api/v1/procurement/status` while only `--profile core` is running).
- **Duplicate CORS headers or browser CORS errors:** Ensure browser traffic uses `http://localhost:5173` (Vite proxy) or `http://localhost:8080` (Nginx), and keep `CORS_ORIGINS="[]"` inside Docker Compose backend containers.
- **Service startup `ValueError` on Entra config:** If `AUTH_ENABLED=true`, replace all `<your-...>` placeholders and set valid `ENTRA_TENANT_ID`, `ENTRA_API_AUDIENCE`, and `VITE_ENTRA_API_SCOPE`. For local dev without Entra, set `ENVIRONMENT=local` and `AUTH_ENABLED=false` with empty `ENTRA_*` / `VITE_ENTRA_*`.
- **`ModuleNotFoundError: nexus_common` / `nexus_contracts` in local `.venv`:** If the repository directory was moved or renamed, reinstall editable packages (`pip install -e ./backend/libs/nexus-contracts -e ./backend/libs/nexus-common`) or set `PYTHONPATH`.
