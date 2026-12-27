# ADR-002: Azure SQL and Database-per-Service Isolation

- **Status:** Accepted
- **Date:** 2026-12-27
- **Context:** Enterprise supply chain workflows require strong ACID guarantees for purchase orders, inventory balances, and audit records, alongside strict isolation between microservices.

## Decision

1. **Database Engine:** Use **Microsoft Azure SQL** in cloud environments and **SQL Server 2022** in local Docker development, accessed via **SQLAlchemy 2.x** (`aioodbc` + ODBC Driver 18) and migrated via **Alembic**.
2. **Database-per-Service:** Each of the eight microservices owns its own logical database (`nexus_<service>`). Cross-service database queries, foreign keys, or shared ORM models are strictly forbidden.
3. **Separation of Migration vs. Runtime Privileges:**
   - Each database has a dedicated **migrator principal** (`db_ddladmin`, `db_datareader`, `db_datawriter` on its own database) used exclusively during schema migrations.
   - Each service runs with a **least-privilege runtime principal** (`db_datareader`, `db_datawriter`, plus `EXECUTE` where needed on its own database only; zero DDL or admin permissions).
   - SQL administrator credentials are never mounted into application containers.

## Rationale

- **Azure SQL:** Fits Microsoft Azure-native enterprise environments, supports ACID transactions (needed for inventory movements, PO state transitions, and transactional outbox tables), and integrates with Microsoft Entra Managed Identities.
- **Database-per-Service:** Enforces true loose coupling so services can evolve schemas independently without breaking other teams' queries.
- **Privilege Separation:** Limits blast radius if an application container is compromised; runtime code cannot drop or alter tables or read sibling service databases.

## Consequences

- **Positive:** Strong transactional integrity, clear data ownership, production-aligned security posture from day one.
- **Negative / Mitigations:** No cross-service SQL joins; cross-domain views use API composition or event-driven read models. Eight services require bounded SQLAlchemy connection pools to stay within Azure SQL session limits.
