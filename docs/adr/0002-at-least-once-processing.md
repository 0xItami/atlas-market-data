# ADR 0002: At-least-once processing with idempotent persistence

- Status: Accepted
- Date: 2026-09-13

## Context

Acknowledging before commit can lose data. Committing before acknowledgement can replay data when a
worker fails between those operations. Distributed exactly-once claims would add complexity without
removing the need for application-level idempotency.

## Decision

Acknowledge a stream entry only after database commit and live publish. Use a stable event UUID as
the primary idempotency key and preserve provider sequence numbers as a second uniqueness boundary.
Workers periodically auto-claim messages left pending beyond the configured idle threshold. Invalid
payloads move to a bounded dead-letter stream before acknowledgement.

## Consequences

Consumers must tolerate duplicates. Retry is safe and visible in metrics. If the publish succeeds
but acknowledgement fails, live clients may see a duplicate and should treat `event_id` as stable.
