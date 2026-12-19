# Atlas Market Data

[![CI](https://github.com/0xItami/atlas-market-data/actions/workflows/ci.yml/badge.svg)](https://github.com/0xItami/atlas-market-data/actions/workflows/ci.yml)

The market-data service of [Atlas](https://github.com/0xItami/atlas), an event-driven paper-trading platform. It ingests,
normalizes, stores, and streams trades and quotes. The included feed is simulated; a real provider
adapter is on the roadmap.

> This repository supplies data infrastructure. It does not provide investment advice or route
> live orders.

## What it demonstrates

- Provider-neutral trade and quote events with validation at the ingestion boundary
- Durable, bounded Redis Streams for at-least-once background processing
- Idempotent PostgreSQL persistence using stable event identifiers
- Stale-message reclamation and a bounded dead-letter stream for poison events
- Low-latency Redis Pub/Sub fan-out to filtered WebSocket subscribers
- Async FastAPI and SQLAlchemy 2.0 without shared-session concurrency hazards
- Structured logs, request correlation, Prometheus metrics, liveness, and readiness probes
- Alembic migrations, containerized local infrastructure, and layered automated tests
- Architecture decisions and operating procedures kept next to the code

## System flow

```mermaid
flowchart LR
    P[Market data provider] -->|normalized events| I[Ingestion process]
    I -->|XADD| S[(Redis Stream)]
    S -->|consumer group| W[Persistence worker]
    W -->|idempotent insert| DB[(PostgreSQL)]
    W -->|publish after commit| PS[Redis Pub/Sub]
    PS --> WS[WebSocket clients]
    API[FastAPI] --> DB
    API --> PS
    C[REST clients] --> API
```

The stream and Pub/Sub channel serve different purposes. The stream is the durable hand-off to
workers; Pub/Sub is the low-latency live path after persistence succeeds. A slow or disconnected
WebSocket client does not delay ingestion, and historical recovery comes from PostgreSQL rather
than pretending Pub/Sub is durable.

## Quick start

Requirements: Docker with Compose.

```bash
cp .env.example .env
docker compose up --build
```

Then visit:

- OpenAPI UI: `http://localhost:8000/docs`
- Liveness: `http://localhost:8000/health/live`
- Readiness: `http://localhost:8000/health/ready`
- Prometheus metrics: `http://localhost:8000/metrics`

The Compose stack starts PostgreSQL, Redis, migrations, the API, a persistence worker, and a
deterministic simulated feed for `AAPL`, `MSFT`, and `NVDA`.

Stream live events from a browser console:

```javascript
const socket = new WebSocket(
  "ws://localhost:8000/v1/stream/market-data?symbols=AAPL,MSFT"
);
socket.onmessage = ({ data }) => console.log(JSON.parse(data));
```

## Local development

Python 3.12 or newer is required.

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -e ".[dev]"
pre-commit install
```

Useful commands:

```bash
make test       # fast test suite
make lint       # static lint checks
make typecheck  # strict type checks
make up         # entire local stack
```

Run processes independently when debugging:

```bash
alembic upgrade head
uvicorn atlas.api.main:app --reload
atlas worker
atlas ingest-simulated AAPL MSFT --events-per-second 10
```

## Repository map

```text
src/atlas/
├── api/             HTTP, WebSocket, and dependency wiring
├── application/     Use cases and infrastructure protocols
├── db/              SQLAlchemy mappings and database lifecycle
├── domain/          Validated provider-neutral market concepts
├── infrastructure/  Redis, PostgreSQL repositories, feed adapters
└── workers/         Long-running stream consumers
```

Dependencies point inward: domain code knows nothing about web frameworks or databases;
application services depend on protocols; infrastructure and API layers supply concrete adapters.

## Reliability contract

- **Delivery:** ingestion to persistence is at least once. The database primary key makes replay
  safe. A worker acknowledges a Redis message only after the database commit and live publish.
  Abandoned pending messages are reclaimed after a configurable idle period.
- **Ordering:** Atlas preserves provider sequence numbers but does not claim global ordering across
  symbols or providers.
- **Backpressure:** the Redis stream is bounded; worker batching is configurable. Pub/Sub is an
  intentionally lossy live view.
- **Precision:** prices and quantities use decimal values in Python and fixed-precision numerics
  in PostgreSQL. Binary floating point is not used at domain boundaries.
See [Architecture](docs/architecture.md), [Operations](docs/operations.md), and the
[ADRs](docs/adr/) for the reasoning behind these constraints.

## Roadmap

- Authenticated accounts and per-account risk limits
- A real provider adapter with reconnect, heartbeat, and gap-recovery logic
- Time-bucketed bars and retention/partition management
- Operational tooling to inspect and replay selected dead-letter events
- OpenTelemetry traces and deployable Prometheus/Grafana dashboards
- Snapshot, candle, and order-book projection services

The roadmap is intentionally separated from the implemented reliability contract. Features are
not presented as complete until their failure modes and tests exist.

## Contributing and security

Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a change. Report security issues using the
private process in [SECURITY.md](SECURITY.md).

Licensed under the MIT License.
