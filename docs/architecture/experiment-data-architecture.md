# NEXUS Experiment Data Architecture

Status: Accepted for logical design
Stage: 2.1.2
Target database: PostgreSQL

## 1. Architecture objectives

The data architecture must:

- Preserve research and experiment history.
- Support many executions per experiment.
- Preserve the exact experiment specification used by each run.
- Support multi-file and versioned datasets.
- Capture a reproducibility manifest for every run.
- Track parameters, metrics, lifecycle events and artifacts.
- Separate relational metadata from large binary files.
- Prevent accidental modification or deletion of historical results.

## 2. Bounded data areas

### 2.1 Research area

ResearchProject is the top-level research workspace.

Experiment is the logical research or engineering activity.

ExperimentRevision is an immutable snapshot of the experiment definition.

A revision captures:
- Experiment name snapshot.
- Objective.
- Hypothesis.
- Methodology.
- Structured specification.
- Canonical specification SHA-256 digest.
- Revision number and creation metadata.

Editing an experiment creates a new revision. It does not mutate an existing revision.

### 2.2 Execution area

ExperimentRun represents one execution of one exact experiment revision.

RunManifest records the software, source, configuration and hardware environment.

RunParameter stores the effective parameter snapshot used for that run.

RunMetric records scalar measurements as append-only observations.

RunEvent records ordered lifecycle and operational events.

Artifact records metadata and durable object references for generated files.

### 2.3 Dataset area

Dataset represents a logical dataset.

DatasetVersion represents an immutable snapshot of the complete dataset.

DatasetVersionFile represents an individual file belonging to that snapshot.

RunDataset links an experiment run to an exact dataset version and its semantic role.

A dataset version may contain multiple files and directory structures.

## 3. Entity relationships

- ResearchProject 1:N Experiment
- Experiment 1:N ExperimentRevision
- Experiment 1:N ExperimentRun
- ExperimentRevision 1:N ExperimentRun
- ExperimentRun 1:1 RunManifest
- ExperimentRun 1:N RunParameter
- ExperimentRun 1:N RunMetric
- ExperimentRun 1:N RunEvent
- ExperimentRun 1:N Artifact
- Dataset 1:N DatasetVersion
- DatasetVersion 1:N DatasetVersionFile
- ExperimentRun N:M DatasetVersion through RunDataset

Every ExperimentRun must reference an ExperimentRevision belonging to the same Experiment.

A database composite foreign key must enforce:
(experiment_id, experiment_revision_id)
references
experiment_revisions(experiment_id, id).

The experiment_revisions table therefore requires a unique key on
(experiment_id, id), in addition to its primary key.

## 4. Experiment revision policy

Experiment revisions are immutable.

The following information is captured in every revision:
- Name snapshot.
- Research objective.
- Hypothesis.
- Methodology.
- Structured configuration specification.
- Specification digest.

A run references one exact revision.

Changing the logical experiment creates another revision. It never changes the revision referenced by an existing run.

Revision numbering is unique within one experiment.

## 5. Run numbering and concurrency

Run numbers are unique within an experiment.

Constraint:
UNIQUE(experiment_id, run_number).

Allocation procedure:

1. Start a database transaction.
2. Lock the parent experiment row using SELECT FOR UPDATE.
3. Calculate the next run number for that experiment.
4. Insert the run.
5. Insert its manifest and initial event.
6. Commit the transaction.

The unique constraint remains a database-level safeguard against duplicate allocation.

Run numbering is independent between different experiments.

## 6. Run manifest

Every run requires exactly one manifest.

Manifest creation and run creation occur in the same persistence transaction.

The manifest records:

Source:
- Git commit SHA.
- Worktree state: clean, dirty or unversioned.
- Source diff SHA-256 when applicable.
- Source snapshot object reference when required.

Software:
- Python version.
- Operating system.
- Framework name and version.
- CUDA runtime and driver versions.
- Dependency lockfile SHA-256.
- Effective configuration SHA-256.

Execution:
- Random seed.
- Compute device.
- Precision mode.
- Runtime metadata.

Hardware:
- GPU model.
- GPU VRAM.
- CPU information.
- System RAM.
- Accelerator properties.

Reproducibility classification:

complete:
Required source, dependency, configuration, data and environment
evidence has been captured.

partial:
Some provenance information is missing or cannot be reconstructed.

not_reproducible:
The available evidence is insufficient to reproduce the execution.

A clean Git worktree requires a recorded commit SHA.
A dirty worktree requires a captured source snapshot and diff digest.
Unversioned source must be archived before it can be classified as complete.

## 7. Dataset version integrity

Dataset versions are immutable.

Each dataset version contains:
- A unique version label.
- An aggregate manifest checksum.
- A file count.
- A total byte count.
- A structured metadata document.

Each DatasetVersionFile records:
- Normalized relative file path.
- SHA-256 of the file contents.
- File size.
- Media type when known.
- Storage backend.
- Storage container.
- Durable object key.

The aggregate checksum is calculated from a canonical manifest:
files are sorted by normalized relative path and represented using
their paths, content checksums and sizes.

The canonical manifest format must have a version identifier.

Dataset version registration occurs only after all referenced files
have been uploaded and verified.

## 8. Metrics and event integrity

RunMetric is an append-only measurement.

Each observation has a monotonically increasing run-local sequence number.

Unique:
UNIQUE(run_id, sequence_number).

The metric key identifies the measured quantity.
The optional step identifies a training, simulation or evaluation step.
The context JSON stores additional dimensions.

Only finite numeric values are accepted.

RunEvent uses the same run-local ordering concept.

Unique:
UNIQUE(run_id, sequence_number).

Events are append-only at the application policy level.
Updates and deletions are prohibited through the persistence interface.
Database permissions or triggers may enforce this in a later stage.

## 9. Storage architecture

PostgreSQL stores:
- Research metadata.
- Experiment definitions and revisions.
- Run metadata and states.
- Run manifests.
- Parameter and metric observations.
- Dataset version metadata.
- Artifact manifests.
- Lifecycle event records.

Object storage stores:
- Dataset files.
- Model weights.
- Model checkpoints.
- Large reports.
- Generated outputs.
- Large logs.

Durable object references use:
storage_backend,
storage_container,
object_key.

Expiring signed URLs must not be stored as permanent object identity.

Google Drive is an initial development adapter only.
The domain and repository interfaces must not depend on Google Drive paths.

Future adapters may target S3-compatible object storage.

## 10. Constraints and uniqueness

ResearchProject:
- UUID primary key.
- Required non-empty name.
- Supported lifecycle status.

Experiment:
- UUID primary key.
- Project foreign key.
- Required name.
- Supported lifecycle status.

ExperimentRevision:
- Unique (experiment_id, revision_number).
- Unique (experiment_id, id).
- Required objective and specification.
- Valid SHA-256 digest.
- Immutable after creation.

ExperimentRun:
- Unique (experiment_id, run_number).
- Composite foreign key to its experiment revision.
- Supported run lifecycle status.
- Valid lifecycle timestamps.

RunManifest:
- run_id is primary key and foreign key.
- One manifest per run.
- Valid provenance and reproducibility fields.

RunParameter:
- Unique (run_id, parameter_key).
- JSON value must be serializable.

RunMetric:
- Unique (run_id, sequence_number).
- Finite numeric value.
- Non-negative sequence number.
- Optional non-negative step.

DatasetVersion:
- Unique (dataset_id, version_label).
- Non-negative file count and total size.
- Valid aggregate SHA-256 digest.

DatasetVersionFile:
- Unique (dataset_version_id, relative_path).
- Non-negative size.
- Valid SHA-256 digest.
- Relative paths must not escape the dataset root.

RunDataset:
- Composite primary key (run_id, dataset_version_id, role).
- Role restricted to a defined vocabulary.

Artifact:
- Valid SHA-256 digest.
- Non-negative size.
- Durable object reference.

RunEvent:
- Unique (run_id, sequence_number).
- Non-negative sequence number.
- Append-only policy.

## 11. Index strategy

Recommended initial indexes:

- experiments(project_id, status)
- experiment_revisions(experiment_id, revision_number)
- experiment_runs(experiment_id, created_at DESC)
- experiment_runs(status, queued_at)
- run_metrics(run_id, metric_key, step)
- run_events(run_id, sequence_number)
- artifacts(run_id, created_at)
- dataset_versions(dataset_id, version_label)
- dataset_version_files(dataset_version_id, relative_path)

Unique constraints also provide the necessary indexes for their keys.

Query plans and additional indexes will be validated using realistic data.

## 12. Transaction boundaries

Creating a run is an atomic operation:

1. Lock and validate the experiment.
2. Validate the selected experiment revision.
3. Allocate the run number.
4. Insert the ExperimentRun.
5. Insert exactly one RunManifest.
6. Insert the initial RunEvent.
7. Commit.

Run status changes and their lifecycle events must be committed
in the same transaction.

Dataset version registration must verify its complete file manifest
before the version becomes available for use.

Artifact metadata is registered only after object upload and checksum
verification succeed. Failed registrations must not be treated as
available artifacts.

## 13. Deletion and retention policy

Research projects are archived rather than hard-deleted.

Experiment revisions and historical runs are preserved.

Dataset versions are immutable after registration.

Artifacts follow an explicit retention and deletion policy.

Object storage cleanup must account for references from runs and
dataset versions before deleting physical objects.

## 14. Deferred implementation decisions

- User accounts and project membership.
- Authorization and multi-tenancy.
- SQLAlchemy persistence mappings.
- Alembic migration design.
- Transactional outbox and asynchronous scheduling.
- Metrics partitioning at scale.
- Object storage provider.
- Backup and disaster recovery.
- Production database topology.

## 15. Implementation boundary

This document defines the logical data architecture and initial
physical schema requirements.

It is not yet an executable SQL migration.

Physical SQL, constraints, transaction behavior and query plans
must be validated during persistence implementation.
