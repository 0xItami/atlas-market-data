# ADR 0001: Separate durable processing from live fan-out

- Status: Accepted
- Date: 2026-09-13

## Context

Market events must be persisted despite transient worker failure, while connected clients need a
low-latency live view. Redis Pub/Sub alone loses messages when no subscriber is listening. Sending
every WebSocket client through a durable stream would create unnecessary consumer state and make
slow-client behavior part of ingestion.

## Decision

Use a bounded Redis Stream and consumer group for ingestion-to-worker delivery. After a successful
database commit, publish the canonical event on a Redis Pub/Sub channel for API fan-out.

## Consequences

The two paths have honest, different guarantees. Workers can retry durable messages and clients can
recover missed live messages from PostgreSQL. Redis operates both paths, so a larger deployment may
split them into separate instances when workload isolation warrants the cost.

