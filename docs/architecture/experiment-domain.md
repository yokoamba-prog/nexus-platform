# NEXUS Experiment Domain Model

Status: Stage 2.1.1
Scope: Domain entities and lifecycle rules
Dependencies: Python standard library only

## 1. Domain boundaries

ResearchProject is the top-level research workspace.
Experiment defines a research or engineering experiment.
ExperimentRun represents one execution of an Experiment.

One Experiment can have many ExperimentRuns. A new execution
must create a new run; completed or failed runs are not reused.

## 2. Core entities

- ResearchProject: project identity, description and lifecycle status.
- Experiment: project reference, name, objective and hypothesis.
- ExperimentRun: execution identity, status and lifecycle timestamps.

Each entity uses a UUID identifier.

## 3. Run lifecycle

CREATED -> QUEUED -> PREPARING -> RUNNING

RUNNING may transition to:
- COMPLETED
- FAILED
- CANCELLED
- INTERRUPTED

QUEUED and PREPARING may also fail, be cancelled, or be interrupted.
CREATED may be cancelled before scheduling.

Terminal states cannot transition to another state.

## 4. Invariants

- Names and required objectives cannot be blank.
- All timestamps must be timezone-aware and normalized to UTC.
- Lifecycle timestamps cannot move backwards.
- FAILED runs require a failure reason.
- failure_reason is only valid for FAILED runs.
- Domain entities are immutable snapshots.
- Invalid transitions raise explicit domain exceptions.

## 5. Persistence boundary

This stage intentionally does not depend on PostgreSQL, ORM,
Redis, MLflow, or a cloud provider.

Persistence mappings and repository interfaces will be designed
in later substages. The domain model remains independent of them.
