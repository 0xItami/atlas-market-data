# Operations

## Service health

- `/health/live` confirms the API process can serve requests.
- `/health/ready` checks PostgreSQL and Redis and returns 503 when either dependency is unavailable.
- `/metrics` exposes request counts, latency histograms, and worker event outcomes for Prometheus.

Do not use readiness as liveness. A dependency outage should remove an instance from traffic, not
force it into a restart loop.

## Logs and correlation

Atlas logs human-readable output locally and JSON outside the local environment. API responses
include `X-Request-ID`; a caller-provided value is preserved. Forward that header between services
when adding downstream integrations.

## Database changes

Migrations run as a one-shot Compose service before the API and worker start.

```bash
alembic upgrade head
alembic downgrade -1
```

Production rollback should normally deploy a forward-compatible corrective migration. Downgrade is
appropriate only when data loss and lock behavior have been reviewed.

## Incident checks

1. Check readiness and the error-rate/latency metrics.
2. Compare stream length with worker throughput to identify backlog growth.
3. Inspect the consumer group for pending messages and inactive consumers.
4. Inspect the dead-letter stream before replaying a corrected event.
5. Check PostgreSQL connection saturation and slow queries.
6. Verify provider sequence continuity per symbol.

Workers reclaim pending messages after `ATLAS_WORKER_PENDING_IDLE_MILLISECONDS`. Set this above the
expected worst-case transaction time to prevent healthy work from being claimed prematurely.

## Scaling

- Add API replicas for REST and WebSocket connections; each subscribes independently to Pub/Sub.
- Add workers within the same consumer group for persistence throughput.
- Size the database pool per process, then keep the aggregate below PostgreSQL's connection limit.
- Partition market events by time before table and index maintenance becomes operationally costly.
