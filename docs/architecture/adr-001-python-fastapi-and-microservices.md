# ADR-001: Python 3.13, FastAPI, and Microservices Architecture

- **Status:** Accepted
- **Date:** 2026-12-27
- **Context:** NEXUS ORIGIN is an enterprise Supply Chain Intelligence Platform spanning supplier onboarding, procurement, document intelligence, shipment tracking, inventory, risk assessment, and AI agent orchestration.

## Decision

1. **Backend Language & Framework:** Standardize backend services on **Python 3.13** with **FastAPI**, **Pydantic v2**, and **SQLAlchemy 2.x** (async).
2. **Service Topology:** Decompose the platform into **eight bounded-context microservices**:
   - `identity-service`
   - `supplier-service`
   - `procurement-service`
   - `document-service`
   - `shipment-service`
   - `inventory-service`
   - `risk-service`
   - `ai-orchestration-service`
3. **Phased Capabilities:** Blockchain traceability and Azure Digital Twins are deferred to later implementation phases; early hash chaining and cross-domain projections do not justify additional standalone services.

## Rationale

- **Python 3.13 + FastAPI:**
  - Unifies the backend runtime across traditional transactional domains (`procurement`, `inventory`) and data/AI-heavy domains (`document`, `risk`, `ai-orchestration`), avoiding multi-language operational overhead.
  - FastAPI provides native async I/O, OpenAPI 3.1 contract generation, and tight integration with Pydantic v2 for strict request/response validation.
- **Eight Microservices:**
  - Matches clear domain ownership and independent release/scaling profiles (e.g., bursty document OCR and AI orchestration vs. high-consistency procurement and inventory).
  - Prevents a tightly coupled monolith while keeping service count bounded (no premature nano-services).

## Consequences

- **Positive:** Clear domain ownership, independent deployment and scaling, uniform Python tooling across all services.
- **Negative / Mitigations:** Distributed calls increase operational complexity; mitigated by strict database-per-service boundaries, asynchronous domain events for cross-service state propagation, correlation IDs, and Docker Compose profiles (`core`, `operations`, `ai`, `all`) for local developer ergonomics.
