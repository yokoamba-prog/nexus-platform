# ADR-0002: NEXUS Experiment Domain Model

Status: Proposed
Stage: 2.1.1

## Context

NEXUS must manage research projects, experiment definitions,
and multiple executions without overwriting historical results.

## Decision

Use three distinct domain entities:

1. ResearchProject
2. Experiment
3. ExperimentRun

Use UUID identifiers and immutable dataclass snapshots.
Use explicit RunStatus values and validated state transitions.

## Consequences

- Repeated execution creates a new ExperimentRun.
- Completed runs cannot be transitioned or overwritten through
  the domain lifecycle API.
- Domain tests can execute without infrastructure services.
- Persistence and orchestration remain separate concerns.

## Deferred decisions

- PostgreSQL schema and migrations.
- Artifact storage implementation.
- Queue and worker orchestration.
- Multi-user ownership and authorization.
- Metric and parameter persistence schemas.
