# ADR-003: Messaging Architecture — RabbitMQ Locally vs. Azure Service Bus in Production

- **Status:** Accepted
- **Date:** 2026-12-27
- **Context:** Microservices must communicate asynchronously via domain events without coupling local development to live cloud messaging resources.

## Decision

1. **Local Broker:** Use **RabbitMQ** (AMQP 0-9-1) inside Docker Compose for local development and integration testing.
2. **Production Broker:** Use **Azure Service Bus** (AMQP 1.0 Topics & Subscriptions) in Microsoft Azure.
3. **Separate Infrastructure Adapters:** Define a minimal domain-level messaging interface in `nexus-common` (introduced incrementally in Stage 2+) backed by **separate RabbitMQ and Azure Service Bus infrastructure adapters**.
4. **Explicit Semantic Independence:** Do not assume identical delivery, locking, ordering, or retry semantics between RabbitMQ and Azure Service Bus.

## Rationale

- **Why RabbitMQ locally:** Azure Service Bus has no full-parity lightweight local container emulator for all topic/subscription features; RabbitMQ runs reliably offline in Docker with durable topic exchanges and dead-letter queues.
- **Why Azure Service Bus in production:** Managed enterprise broker on Azure with Entra ID RBAC, native peek-lock, scheduled message delivery, and dead-letter sub-queues.
- **Why separate adapters with explicit semantic awareness:**
  - RabbitMQ relies on manual `ack`/`nack`, dead-letter exchanges (`x-dead-letter-exchange`), and TTL queues for delayed retries.
  - Azure Service Bus relies on Peek-Lock (`complete`/`abandon`/`dead_letter`), `AutoLockRenewer`, `MaxDeliveryCount`, and `scheduled_enqueue_time_utc`.

## Consequences

- **Positive:** Local-first development with zero cloud dependency while maintaining clean production path to Azure Service Bus.
- **Negative / Mitigations:** Adapter-specific behavior must be tested against each broker; all event consumers must be strictly **idempotent** (tracking processed `event_id`s) and tolerate at-least-once and out-of-order delivery.
