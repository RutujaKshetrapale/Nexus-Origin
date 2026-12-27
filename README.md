# NEXUS ORIGIN

Enterprise Supply Chain Intelligence Platform built with a local-first microservices architecture targeting Microsoft Azure.

## Technology Stack

- **Frontend:** React, TypeScript, Vite, Microsoft Entra ID (`@azure/msal-browser`)
- **Backend:** Python 3.13, FastAPI, SQLAlchemy 2.x, Pydantic v2, Alembic
- **Database:** Azure SQL (SQL Server 2022 locally) with strict database-per-service isolation
- **Messaging:** RabbitMQ (local) / Azure Service Bus (production) — introduced in Stage 2+
- **Containerization:** Docker

## Repository Layout

- `frontend/` — React + TypeScript + Vite SPA
- `backend/` — Python backend workspace:
  - `backend/libs/nexus-common` — Cross-cutting FastAPI/SQLAlchemy/Entra ID infrastructure utilities
  - `backend/libs/nexus-contracts` — Versioned integration event envelope and shared primitive enums
  - `backend/services/` — Eight bounded microservices:
    - `identity-service` (port `8001`)
    - `supplier-service` (port `8002`)
    - `procurement-service` (port `8003`)
    - `document-service` (port `8004`)
    - `shipment-service` (port `8005`)
    - `inventory-service` (port `8006`)
    - `risk-service` (port `8007`)
    - `ai-orchestration-service` (port `8008`)
- `database/` — Per-service Alembic migration configurations (`database/<service>/`) and database setup scripts (Stage 2)
- `docs/architecture/` — Architecture Decision Records (ADRs) and Entra ID setup guide

## Local Environment Loading & CORS Policy

- **Consistent `.env` Loading:** `BaseServiceSettings` searches `(".env", "../../.env", "../../../.env")`, so running a service from either the repository root (`Nexus/`), `backend/`, or a service folder (`Nexus/backend/services/<service>/`) resolves the root `.env` consistently. Process environment variables (such as Docker Compose `environment` / `env_file`) always take precedence over `.env` files.
- **CORS & Vite Proxy:**
  - During local SPA development (`http://localhost:5173`), Vite proxies `/api/*` requests to `VITE_API_PROXY_TARGET` (default `http://localhost:8080`, the Stage 2 Nginx API Gateway), avoiding browser cross-origin requests.
  - Each FastAPI service also registers `CORSMiddleware` configured via `CORS_ORIGINS` (default `["http://localhost:5173"]`, `allow_credentials=False`, explicit `Authorization`, `Content-Type`, and `X-Correlation-ID` headers) for direct local service debugging.
  - In Stage 2+ and Azure production, the **API Gateway** (Nginx locally, Azure API Management / Container Apps Ingress in cloud) enforces the single external CORS policy restricted to approved SPA origins.

## Implementation Stages

- **Stage 1 (Current):** Repository foundation, ADRs & Entra ID docs, `nexus-common` & `nexus-contracts`, eight runnable service skeletons, database migration folders, and React + TypeScript scaffold.
- **Stage 2 (Pending):** Docker Compose profiles (`core`, `operations`, `ai`, `all`), SQL Server 2022, RabbitMQ, Azurite, and Nginx API Gateway.
- **Stage 3 (Pending):** Container builds, database initialization, Alembic migrations, and full stack health verification.
