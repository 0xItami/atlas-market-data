# Architecture

## Goals

Atlas optimizes for readable boundaries, predictable failure behavior, and a credible path from a
single-machine demo to separately deployed services. It is not optimized for exchange-level
latency. Correctness and explainability take priority over micro-optimizations.

## Components

### Ingestion process

A provider adapter emits the canonical `MarketEvent`. The ingestion service appends each event to
a bounded Redis Stream. Provider-specific schemas, reconnect logic, and authentication belong in
the adapter, not in the domain or worker.

### Persistence worker

Workers share a Redis consumer group. Each event is validated again at the process boundary,
inserted into PostgreSQL, published to the live channel, and then acknowledged. Stable event IDs
make retry after a partial failure harmless. Invalid payloads are acknowledged and logged so a
poison message cannot halt the partition; their original payload and failure class are retained in
a bounded dead-letter stream.

### API

REST endpoints provide historical events. WebSocket connections subscribe to
the live Pub/Sub channel and filter at the application edge. A production deployment should apply
authentication, connection quotas, and symbol entitlements at this boundary.

### PostgreSQL

PostgreSQL is the system of record for normalized market events. Composite indexes support the
current access path: recent events for one symbol. At larger volume, time partitioning and a tested
retention policy should be introduced before scaling storage vertically.

### Redis

Redis carries two distinct workloads:

1. A Stream provides durable worker hand-off and consumer-group coordination.
2. Pub/Sub provides low-latency, best-effort fan-out to connected API instances.

Keeping these contracts separate prevents live delivery concerns from contaminating durable
processing.

## Dependency rule

```text
API ───────────────┐
Infrastructure ────┼──> Application ──> Domain
Workers ───────────┘
```

The domain contains data invariants. The application layer contains use-case orchestration and
ports. Infrastructure implements the ports. API and worker modules are composition roots.

## Failure scenarios

| Failure | Expected behavior | Recovery |
|---|---|---|
| Provider disconnects | Adapter stops producing; existing data remains available | Adapter-specific reconnect and gap fill |
| Worker dies before commit | Stream entry remains pending | Another worker auto-claims it after the idle threshold |
| Worker dies after commit, before ack | Event is delivered again | Unique event ID turns replay into a no-op |
| Redis Pub/Sub subscriber is slow | Subscriber can miss live data | Reconnect and backfill through REST |
| PostgreSQL unavailable | Readiness fails; worker does not acknowledge | Restore database; queued stream entries resume |
| Redis unavailable | Readiness fails; live and ingestion paths pause | Restore Redis; PostgreSQL history remains readable |

## Security boundaries

- The example stack assumes a trusted development network.
- Production must terminate TLS, authenticate REST and WebSocket clients, authorize symbol access,
  keep databases on private networks, and source secrets from a managed secret store.
- Request bodies are validated and bounded. Metrics labels use route templates rather than raw URLs
  to avoid unbounded cardinality.
- No live broker connectivity exists in this repository.
