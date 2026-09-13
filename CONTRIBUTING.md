# Contributing

## Development workflow

1. Create a focused branch.
2. Add or update tests with the behavior change.
3. Run `ruff format --check .`, `ruff check .`, `mypy`, and `pytest`.
4. Explain operational or compatibility effects in the pull request.
5. Add an ADR when a change alters a durable architecture decision.

Keep domain concepts independent of frameworks. Prefer explicit names and small functions over
compressed abstractions. Comments should explain why a decision exists, not restate the code.

Commits should be imperative and scoped, for example `Add idempotent market event persistence`.

