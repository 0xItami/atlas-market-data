# ADR 0003: Decimal values at financial boundaries

- Status: Accepted
- Date: 2026-09-13

## Context

Binary floating-point values cannot exactly represent many decimal prices and quantities. Small
representation errors become confusing in risk checks, equality comparisons, and public APIs.

## Decision

Represent financial quantities with Python `Decimal`, serialize them as JSON decimal strings, and
store them as PostgreSQL `NUMERIC(20, 8)`.

## Consequences

Arithmetic is predictable and API clients must preserve decimal semantics. Instrument-specific tick
and lot-size enforcement remains a future domain capability.

