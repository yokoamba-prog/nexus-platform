# ADR-0003: NEXUS Experiment Data Architecture

Status: Accepted for logical design
Stage: 2.1.2

## Context

NEXUS must preserve research projects, experiment definitions,
revisions, repeated executions, dataset lineage, reproducibility
evidence, metrics, events and generated artifacts.

The architecture must support AI training, computer vision,
reinforcement learning, scientific computing and simulation
without making the research domain dependent on one compute provider.

## Decisions

### 1. Relational metadata database

Use PostgreSQL for research identities, relationships,
experiment revisions, run metadata, manifests, parameters,
metrics, dataset metadata, artifact references and events.

### 2. Separate immutable experiment revisions

An Experiment is a logical research activity.
An ExperimentRevision is an immutable specification snapshot.

Every run references the exact revision used.

### 3. Composite referential integrity

An ExperimentRun stores both experiment_id and
experiment_revision_id.

A composite foreign key guarantees that the selected revision
belongs to the same Experiment.

### 4. Concurrency-safe run numbering

Run numbers are unique within an experiment.

The application locks the parent experiment row while allocating
the next number inside a database transaction.

A unique database constraint remains the final safeguard.

### 5. One reproducibility manifest per run

A RunManifest captures source provenance, dependencies,
configuration, runtime and hardware.

Run creation and manifest persistence must occur atomically.

Incomplete provenance is explicitly classified rather than
silently presented as fully reproducible.

### 6. Multi-file immutable dataset versions

A DatasetVersion contains multiple DatasetVersionFiles.

Every file has its own content checksum and durable storage reference.
The dataset version also has a checksum over a canonical file manifest.

### 7. Append-only observations

RunMetric and RunEvent are ordered records.

Each uses a unique run-local sequence number.

Historical observations are not overwritten by later measurements.

### 8. External object storage

PostgreSQL stores metadata and durable object references.

Dataset files, model checkpoints, weights and large outputs
are stored outside the relational database.

### 9. Initial storage adapter

Google Drive may be used as an initial development adapter.

The storage interface must remain provider-agnostic.

### 10. Historical retention

Research projects are archived rather than hard-deleted.
Experiment revisions, completed runs and their provenance are preserved.

## Consequences

- ExperimentRun domain mapping must eventually include experiment
  revision identity and run numbering.
- Domain and persistence layers need a transactional run-creation service.
- Dataset version registration requires file-manifest verification.
- Artifact registration must include checksum verification.
- Storage adapters remain replaceable.
- The schema supports reproducibility auditing and research lineage.
- Metrics may require partitioning at a later scale.

## Alternatives rejected

### Mutable experiment definition only

Rejected because historical executions could no longer prove
which exact specification produced their results.

### Store all datasets and checkpoints in PostgreSQL

Rejected because large binary objects should not inflate
the relational metadata database.

### Single object path per dataset version

Rejected because real datasets commonly contain multiple files,
directories, metadata and manifests.

### Allocate run numbers using MAX + 1 without locking

Rejected because concurrent requests could allocate the same number.

### Treat a Git commit SHA as sufficient provenance

Rejected because dependencies, dataset versions, hardware,
configuration and dirty source state also influence results.

## Deferred decisions

- PostgreSQL topology and deployment.
- SQLAlchemy mappings and Alembic migrations.
- Database connection pooling.
- Transactional outbox and job dispatch.
- Authentication, membership and authorization.
- Metric partitioning and retention.
- Artifact storage provider and cleanup lifecycle.
- Backup and disaster recovery.

## Implementation boundary

This ADR approves the logical architecture.

It does not authorize an unreviewed production migration.
Physical SQL and transaction behavior will be validated
in a subsequent persistence implementation stage.
