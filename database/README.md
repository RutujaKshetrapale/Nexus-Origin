# NEXUS ORIGIN — Database Migrations & Isolation

Each of the eight microservices owns an independent logical database (`nexus_<service>`) and an isolated Alembic migration directory:

- `database/identity-service/` (`nexus_identity`)
- `database/supplier-service/` (`nexus_supplier`)
- `database/procurement-service/` (`nexus_procurement`)
- `database/document-service/` (`nexus_document`)
- `database/shipment-service/` (`nexus_shipment`)
- `database/inventory-service/` (`nexus_inventory`)
- `database/risk-service/` (`nexus_risk`)
- `database/ai-orchestration-service/` (`nexus_ai`)

Migrations must execute using dedicated per-service **migrator credentials** (`MIGRATION_DATABASE_URL`), never runtime application credentials or SQL administrator accounts. Local SQL Server 2022 database and least-privilege principal provisioning is handled idempotently by `database/sql/init-databases.sql` via the `sql-init` service in `docker-compose.yml`.
