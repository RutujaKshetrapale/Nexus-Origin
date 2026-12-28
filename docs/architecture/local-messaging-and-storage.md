# Local Messaging (RabbitMQ) and Object Storage (Azurite) Architecture

This document describes the Stage 2 local infrastructure for asynchronous domain messaging (**RabbitMQ**) and Azure Blob Storage emulation (**Azurite**), and how both map to managed Azure services in production (see [ADR-003](file:///c:/Users/admin/Desktop/Projects/Nexus/docs/architecture/adr-003-messaging-rabbitmq-vs-service-bus.md)).

## 1. Local RabbitMQ Architecture

### Compose Services & Endpoints
- **`rabbitmq` (`rabbitmq:4.4.2-management-alpine`)**
  - **AMQP endpoint:** `rabbitmq:5672` (container-to-container on `nexus-net`) / `localhost:5672` (host)
  - **Management UI & HTTP API:** `http://rabbitmq:15672` (internal) / `http://localhost:15672` (host)
  - **Persistence:** Docker volume `rabbitmq_data:/var/lib/rabbitmq`
  - **Health check:** `rabbitmq-diagnostics -q ping`
  - **Credentials:** Environment-driven via `RABBITMQ_USER` and `RABBITMQ_PASSWORD` in `.env` (never committed).
- **`rabbitmq-init` (`rabbitmq:4.4.2-management-alpine`, `restart: "no"`)**
  - Waits for `rabbitmq` health and Management API readiness, then idempotently declares the shared exchange and dead-letter topology without hardcoding credentials or creating premature business queues.

### Exchange, Dead-Letter, and Queue Design

| Object | Type | Durable | Binding / Role |
|---|---|---|---|
| `nexus.events` | `topic` exchange | Yes | Primary integration event bus. Producers publish `EventEnvelope` JSON messages using domain routing keys. |
| `nexus.dlx` | `topic` exchange | Yes | Shared dead-letter exchange receiving messages rejected (`nack`/`reject` with `requeue=false`) or expired from service queues. |
| `nexus.dlq` | `classic` queue | Yes | Shared dead-letter sink bound to `nexus.dlx` with routing key `#`, capturing all dead-lettered events regardless of original routing key. |

### Routing-Key Convention
Producers publish with dot-delimited lowercase routing keys matching `EventTopic` in `nexus_contracts.enums`:
- Format: `<domain>.<entity>.<action>` (e.g., `identity.user.provisioned`, `procurement.po.approved`, `document.verified`, `shipment.delayed`).
- Future services will declare **independent service-owned queues** (e.g., `nexus.risk.shipment-events`) bound to `nexus.events` with narrow topic patterns (e.g., `shipment.*`, `risk.#`) and `x-dead-letter-exchange: nexus.dlx`.

### Dead-Letter Handling, Retry Strategy, and Consumer Idempotency
- **Dead-letter handling:** Service queues configure `x-dead-letter-exchange: nexus.dlx` (preserving the original routing key or optionally specifying a `x-dead-letter-routing-key`). When a consumer exhausts retries and negatively acknowledges without requeue (`basic_nack(..., requeue=False)`), RabbitMQ routes the message via `nexus.dlx` to `nexus.dlq` for inspection and replay.
- **Expected retry strategy for future consumers:**
  1. Transient failures should use bounded retries with exponential backoff (either via bounded in-process retries for short blips or dedicated per-service retry queues with per-message/queue TTL + `x-dead-letter-exchange` back to the service queue, tracking attempt counts in message headers).
  2. Never use unbounded `requeue=True` on poison messages, which causes tight redelivery loops.
  3. After `max_attempts`, route explicitly to `nexus.dlx` (`requeue=False`).
- **Why consumers must be idempotent:**
  - Both RabbitMQ and Azure Service Bus guarantee **at-least-once** (not exactly-once) delivery; redeliveries occur on worker crashes, network drops, lock expirations, or manual DLQ replays, and messages across partitions/queues can arrive out of order.
  - Every consumer must deduplicate by `EventEnvelope.event_id` (and enforce state-machine/version checks against its own service database) before applying side effects.

---

## 2. Local Azurite Architecture

### Compose Service & Endpoints
- **`azurite` (`mcr.microsoft.com/azure-storage/azurite:3.33.0`)**
  - **Blob endpoint:** `http://azurite:10000/devstoreaccount1` (container) / `http://127.0.0.1:10000/devstoreaccount1` (host)
  - **Queue endpoint:** `http://azurite:10001/devstoreaccount1` (container) / `http://127.0.0.1:10001/devstoreaccount1` (host)
  - **Table endpoint:** `http://azurite:10002/devstoreaccount1` (container) / `http://127.0.0.1:10002/devstoreaccount1` (host)
  - **Persistence:** Docker volume `azurite_data:/data`
  - **Health check:** Node TCP readiness probe on port `10000`.

### Connection Configuration
- Containerized services (`document-service`) consume `DOCUMENT_STORAGE_CONNECTION_STRING` (or `AZURE_STORAGE_CONNECTION_STRING`) from `.env`:
  ```text
  DefaultEndpointsProtocol=http;AccountName=devstoreaccount1;AccountKey=<azurite-devstoreaccount1-key>;BlobEndpoint=http://azurite:10000/devstoreaccount1;QueueEndpoint=http://azurite:10001/devstoreaccount1;TableEndpoint=http://azurite:10002/devstoreaccount1;
  ```
- Host-side CLI/SDK tools use `127.0.0.1` instead of `azurite` in the endpoint URLs.
- `document-service` binds `ServiceSettings.storage_connection_string` from environment variables with an empty default (`""`), ensuring zero hardcoded credentials in source code.

---

## 3. Developer Access

- **RabbitMQ Management UI:** Open `http://localhost:15672` and sign in with `RABBITMQ_USER` / `RABBITMQ_PASSWORD` from your local `.env`.
- **Azurite Storage Emulator:** Connect Azure Storage Explorer or `azure-storage-blob` from the host using the `127.0.0.1:10000` (Blob), `127.0.0.1:10001` (Queue), and `127.0.0.1:10002` (Table) endpoints for `devstoreaccount1`.

---

## 4. Mapping Local Adapters to Azure Production Services

| Concern | Local (`docker-compose.yml`) | Azure Production | Semantic Notes (ADR-003) |
|---|---|---|---|
| **Messaging Broker** | RabbitMQ (`amqp://rabbitmq:5672/`) | Azure Service Bus (AMQP 1.0 + Entra ID RBAC) | Separate adapters behind a minimal `nexus-common` interface; do not conflate semantics. |
| **Pub/Sub Routing** | `nexus.events` topic exchange + service queues | Service Bus Topic + per-service Subscriptions (SQL/Correlation filters) | RabbitMQ requires explicit `basic_ack`/`basic_nack`; Service Bus uses Peek-Lock (`complete`/`abandon`/`dead_letter`) with `AutoLockRenewer`. |
| **Dead-Lettering & Retries** | `nexus.dlx` -> `nexus.dlq`, TTL retry queues or consumer backoff | Native `MaxDeliveryCount` -> per-subscription `$DeadLetterQueue`, `scheduled_enqueue_time_utc` | Both require idempotent consumers keyed on `EventEnvelope.event_id`. |
| **Blob Storage** | Azurite (`http://azurite:10000/devstoreaccount1`, connection string in `.env`) | Azure Blob Storage (`https://<account>.blob.core.windows.net`, Managed Identity / `DefaultAzureCredential`) | Avoid storage account keys in Azure production; use RBAC (`Storage Blob Data Contributor`). |
