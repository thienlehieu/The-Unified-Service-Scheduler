# The Unified Service Scheduler Constitution

## Core Principles

### I. Code Quality (NON-NEGOTIABLE)
All production code must be clean, readable, and maintainable. Functions must have a single, clear responsibility. Cyclomatic complexity per function must not exceed 10. Magic numbers and strings must be replaced with named constants. Dead code must not be committed. All public APIs must have explicit types/signatures. Code reviews are required for every merge; reviewers must verify adherence to these standards before approval.

### II. Test-First Development (NON-NEGOTIABLE)
TDD is mandatory: tests are written and approved before implementation begins. The Red-Green-Refactor cycle is strictly enforced. No feature is considered done until its tests pass in CI. Test code is held to the same quality standard as production code — no duplication, no magic values, clear naming. Flaky tests must be fixed or deleted immediately; they are never skipped.

### III. Testing Standards
- **Unit tests**: Required for all business logic, domain services, and utility functions. Target ≥ 90% line coverage on service and domain layers.
- **Integration tests**: Required for all database interactions, external service calls, message queue producers/consumers, and API endpoint contracts.
- **End-to-end tests**: Required for all critical scheduling workflows (create, update, cancel, conflict resolution).
- **Performance tests**: Required for any endpoint or job expected to handle > 100 requests/second or process > 1 000 records per run.
- Test naming convention: `[unit]_[scenario]_[expectedOutcome]` (e.g., `scheduleJob_withConflict_returnsConflictError`).

### IV. Data Consistency
All writes to persistent storage must be wrapped in explicit transactions. Optimistic locking (version/ETag fields) is required on any entity subject to concurrent modification. Idempotency keys are required on all state-mutating API endpoints and message consumers. Database migrations must be backward-compatible (no destructive schema changes without a multi-step migration plan). Soft deletes are preferred over hard deletes; hard deletes require explicit justification and approval. All cross-service data exchange must use a versioned, schema-validated contract (e.g., JSON Schema or Protobuf).

### V. Performance Requirements
- **API response time**: p95 ≤ 200 ms for read endpoints; p95 ≤ 500 ms for write endpoints under normal load.
- **Scheduler throughput**: Must process ≥ 1 000 scheduled jobs per minute without degradation.
- **Database queries**: All queries touching tables with > 10 000 rows must be covered by an appropriate index. N+1 query patterns are forbidden.
- **Caching**: Read-heavy data with low volatility (e.g., service configurations, resource availability windows) must be cached. Cache invalidation strategy must be documented alongside the cache implementation.
- **Async by default**: Long-running operations (> 500 ms) must be handled asynchronously via the job queue; synchronous endpoints must not block on them.

## Quality Gates

Every pull request must pass all of the following before merge:
- All unit and integration tests green in CI
- Code coverage thresholds met (≥ 90% on service/domain layers, ≥ 70% overall)
- No new linter errors or warnings
- No high/critical severity findings from static analysis (SAST)
- Performance test baselines not regressed by > 10%
- At least one peer review approval
- Migration scripts reviewed and tested against a staging database snapshot

Deployment to production additionally requires:
- All quality gates above on the `main` branch
- Load test results reviewed and approved
- Rollback plan documented in the PR description

## Development Workflow

1. **Branch from `main`** using the naming pattern `feature/<ticket-id>-short-description` or `fix/<ticket-id>-short-description`.
2. **Write failing tests first** and get them approved before implementing.
3. **Implement** until all tests pass; refactor before opening a PR.
4. **Open a PR** — description must include: motivation, approach, test coverage summary, migration notes (if any), and rollback plan.
5. **Resolve all review comments** before merge; do not merge with unresolved threads.
6. **Squash-merge** to `main`; commit message must reference the ticket ID.

## Governance

This constitution supersedes all other documented practices. Any amendment requires:
1. A written proposal describing the change and its rationale.
2. Approval from at least two senior engineers.
3. A migration plan for existing code that violates the new rule.
4. An updated version number and amendment date below.

All PRs and code reviews must explicitly verify compliance with this constitution. Deviations must be documented as technical debt with a linked ticket and a remediation deadline.

**Version**: 1.0.0 | **Ratified**: 2026-06-01 | **Last Amended**: 2026-06-01
