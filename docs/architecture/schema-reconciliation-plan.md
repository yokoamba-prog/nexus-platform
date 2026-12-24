# NEXUS Schema Reconciliation Plan

Stage: 2.1.4.1 — Schema Reconciliation
Status: Proposed design, not executable schema
Database target: PostgreSQL
Parent baseline: Stage 2.1.2 ERD and Data Dictionary
Lifecycle authority: Stage 2.1.3 specification and ADR 0004

## 1. Audit Result

The initial read-only audit identified:

- 13 tables in the ERD and Data Dictionary.
- 96 columns represented by the ERD parser.
- 114 columns represented by the Data Dictionary parser.
- 18 Data Dictionary columns not represented in the ERD.
- No ERD columns missing from the Data Dictionary.
- 34 differences in physical type notation between the two documents.

The 34 type differences are mostly differences in declared precision, such as
VARCHAR versus VARCHAR(200), CHAR versus CHAR(64), and DOUBLE versus
DOUBLE PRECISION. These are not automatically 34 independent database defects,
but they must be reconciled to one explicit physical schema contract.

This audit checks table and column names and type notation. It does not yet
prove that every primary key, foreign key, nullability rule, check constraint,
default, index, or transaction invariant is correct.

## 2. Canonical Source-of-Truth Policy

The Data Dictionary is the authoritative physical schema contract for:
- PostgreSQL column types and precision;
- nullability;
- primary and foreign keys;
- uniqueness and check constraints;
- defaults and generated values;
- column semantics.

The Mermaid ERD must mirror the same column names and physical types.
It is a visual representation, not a competing schema definition.

The lifecycle specification and ADR define lifecycle and integrity behavior.
Where they impose requirements absent from the current Data Dictionary,
the Data Dictionary and ERD must be updated before implementation.

No SQL migration may be generated from a partially reconciled schema.

## 3. Resolution of the 18 Initial Missing ERD Columns

| Table | Column | Decision |
|---|---|---|
| artifacts | created_at | ADD to ERD |
| artifacts | media_type | ADD to ERD |
| artifacts | metadata_json | ADD to ERD |
| dataset_version_files | media_type | ADD to ERD |
| dataset_versions | manifest_format | ADD to ERD |
| experiment_revisions | created_by | ADD to ERD; nullable actor reference, identity FK deferred |
| experiment_runs | failure_reason | ADD to ERD |
| experiment_runs | queued_at | ADD to ERD |
| experiments | description | ADD to ERD |
| run_datasets | created_at | ADD to ERD |
| run_manifests | captured_at | RENAME to created_at |
| run_manifests | compute_device | RENAME to observed_compute_device |
| run_manifests | cuda_driver_version | ADD to ERD |
| run_manifests | framework_name | ADD to ERD |
| run_manifests | precision | ADD to ERD |
| run_manifests | source_diff_sha256 | ADD to ERD |
| run_manifests | source_snapshot_object_key | ADD to ERD, with portable storage identity |
| run_parameters | created_at | ADD to ERD |

## 4. Additional Schema Changes Required by Stage 2.1.3

### 4.1 Experiment revisions

Add:

- specification_canonicalization_profile VARCHAR(50) NOT NULL

The profile identifies the canonicalization rules used for
specification_sha256. The initial profile is nexus-jcs-v1.

The existing created_by UUID remains nullable. The actor foreign key is deferred
until the identity and authorization subsystem has a defined actor table.

### 4.2 Run manifests

The RunManifest schema must represent the PENDING and FINALIZED lifecycle.

Required fields and changes:

| Column | PostgreSQL type | Nullability | Meaning |
|---|---|---|---|
| run_id | UUID | NOT NULL, PK/FK | Parent run |
| manifest_state | VARCHAR(20) | NOT NULL | PENDING or FINALIZED |
| created_at | TIMESTAMPTZ | NOT NULL | Manifest row creation |
| finalized_at | TIMESTAMPTZ | NULL until finalization | Manifest freeze time |
| source_git_sha | VARCHAR(64) | NULL | Source commit identity |
| source_worktree_state | VARCHAR(20) | NOT NULL | clean, dirty, unversioned |
| source_diff_sha256 | CHAR(64) | NULL | Digest of applicable source diff |
| source_snapshot_storage_backend | VARCHAR(50) | NULL | Snapshot storage adapter |
| source_snapshot_storage_container | VARCHAR(200) | NULL | Optional bucket/container |
| source_snapshot_object_key | TEXT | NULL | Durable snapshot object key |
| source_snapshot_sha256 | CHAR(64) | NULL | Snapshot payload checksum |
| reproducibility_status | VARCHAR(30) | NULL while PENDING | complete, partial, not_reproducible |
| python_version | VARCHAR(50) | NULL until observed | Actual worker Python |
| framework_name | VARCHAR(100) | NULL | Actual framework |
| framework_version | VARCHAR(50) | NULL | Actual framework version |
| cuda_version | VARCHAR(50) | NULL | Actual CUDA runtime |
| cuda_driver_version | VARCHAR(50) | NULL | Actual CUDA driver |
| requested_compute_device | VARCHAR(50) | NOT NULL | Requested device or auto policy |
| observed_compute_device | VARCHAR(50) | NULL until observed | Actual worker device |
| precision | VARCHAR(30) | NULL until observed | Actual execution precision |
| random_seed | BIGINT | NULL | Effective seed when applicable |
| dependency_lock_sha256 | CHAR(64) | NULL | Dependency lock fingerprint |
| config_sha256 | CHAR(64) | NOT NULL | Effective configuration digest |
| config_canonicalization_profile | VARCHAR(50) | NOT NULL | Canonicalization profile |
| hardware_json | JSONB | NOT NULL | Hardware evidence or explicit pending markers |
| runtime_json | JSONB | NOT NULL | Runtime evidence or explicit pending markers |

The former captured_at field is replaced by created_at. It must not be retained
as an ambiguous second timestamp.

The former compute_device field is renamed observed_compute_device. A separate
requested_compute_device captures the scheduler or caller's request.

The source snapshot reference uses storage_backend, optional storage_container,
object_key and source_snapshot_sha256. source_diff_sha256 and
source_snapshot_sha256 have different meanings and must not be conflated.

Manifest rules:

- A new manifest is inserted in PENDING state in the run-creation transaction.
- created_at records the creation of the manifest row.
- Worker-observed values remain NULL until actual evidence is collected.
- hardware_json and runtime_json are valid JSON objects and explicitly identify
  pending evidence.
- FINALIZED requires finalized_at and reproducibility_status.
- PENDING requires finalized_at and reproducibility_status to remain NULL.
- Finalization is immutable.
- Finalization and PREPARING -> RUNNING must commit atomically.
- If a run terminates before RUNNING, finalization and terminal status/event
  must commit atomically with partial or not_reproducible classification.

The final physical schema must enforce these rules with appropriate CHECK
constraints and transactional persistence behavior.

### 4.3 Source snapshot integrity

A dirty or unversioned source snapshot requires a durable object reference and
a verified source_snapshot_sha256 for complete provenance.

For snapshots:
- source_snapshot_storage_backend is required;
- source_snapshot_object_key is required;
- source_snapshot_sha256 is required;
- source_snapshot_storage_container is required only for backends that use
  a container or bucket namespace.

For clean worktrees without an archived snapshot, all snapshot reference fields
may be NULL.

A source diff digest is not a substitute for the archived snapshot checksum.

### 4.4 Dataset canonical manifest

dataset_versions.manifest_format is retained as a NOT NULL format identifier.
It identifies the canonical dataset manifest format used to compute the
aggregate checksum. It is distinct from the RunManifest lifecycle.

### 4.5 Remaining additions

- artifacts.created_at: NOT NULL.
- artifacts.media_type: nullable.
- artifacts.metadata_json: NOT NULL.
- dataset_version_files.media_type: nullable.
- experiment_runs.queued_at: nullable until queued.
- experiment_runs.failure_reason: nullable; required only for FAILED.
- experiments.description: nullable.
- run_datasets.created_at: NOT NULL.
- run_parameters.created_at: NOT NULL.

## 5. Reconciliation of Physical Type Notation

The Data Dictionary physical type definitions are authoritative.
The ERD must be updated to use exactly the same declared type and precision.

| Table.Column | ERD notation | Data Dictionary type |
|---|---|---|
| artifacts.artifact_type | VARCHAR | VARCHAR(50) |
| artifacts.checksum_sha256 | CHAR | CHAR(64) |
| artifacts.name | VARCHAR | VARCHAR(255) |
| artifacts.storage_backend | VARCHAR | VARCHAR(50) |
| artifacts.storage_container | VARCHAR | VARCHAR(200) |
| dataset_version_files.checksum_sha256 | CHAR | CHAR(64) |
| dataset_version_files.storage_backend | VARCHAR | VARCHAR(50) |
| dataset_version_files.storage_container | VARCHAR | VARCHAR(200) |
| dataset_versions.checksum_sha256 | CHAR | CHAR(64) |
| dataset_versions.version_label | VARCHAR | VARCHAR(100) |
| datasets.name | VARCHAR | VARCHAR(200) |
| experiment_revisions.name_snapshot | VARCHAR | VARCHAR(200) |
| experiment_revisions.specification_sha256 | CHAR | CHAR(64) |
| experiment_runs.status | VARCHAR | VARCHAR(20) |
| experiments.name | VARCHAR | VARCHAR(200) |
| experiments.status | VARCHAR | VARCHAR(20) |
| research_projects.name | VARCHAR | VARCHAR(200) |
| research_projects.status | VARCHAR | VARCHAR(20) |
| run_datasets.role | VARCHAR | VARCHAR(30) |
| run_events.event_type | VARCHAR | VARCHAR(100) |
| run_events.from_status | VARCHAR | VARCHAR(20) |
| run_events.to_status | VARCHAR | VARCHAR(20) |
| run_manifests.config_sha256 | CHAR | CHAR(64) |
| run_manifests.cuda_version | VARCHAR | VARCHAR(50) |
| run_manifests.dependency_lock_sha256 | CHAR | CHAR(64) |
| run_manifests.framework_version | VARCHAR | VARCHAR(50) |
| run_manifests.python_version | VARCHAR | VARCHAR(50) |
| run_manifests.reproducibility_status | VARCHAR | VARCHAR(30) |
| run_manifests.source_git_sha | VARCHAR | VARCHAR(64) |
| run_manifests.source_worktree_state | VARCHAR | VARCHAR(20) |
| run_metrics.metric_key | VARCHAR | VARCHAR(200) |
| run_metrics.value | DOUBLE | DOUBLE PRECISION |
| run_parameters.parameter_key | VARCHAR | VARCHAR(200) |
| run_parameters.source | VARCHAR | VARCHAR(30) |

Note: DOUBLE and DOUBLE PRECISION are PostgreSQL equivalent type spellings,
but the explicit DOUBLE PRECISION notation is retained for consistency.

## 6. Expected Reconciliation Outcome

The initial audit has 114 Data Dictionary columns and 96 ERD columns.

The following changes are expected before final structural validation:

- Add the 18 initially missing Data Dictionary columns to the ERD, applying
  the two explicit renames captured_at -> created_at and
  compute_device -> observed_compute_device.
- Add manifest_state and finalized_at.
- Add requested_compute_device.
- Add source snapshot backend, container and checksum fields.
- Add config_canonicalization_profile.
- Add specification_canonicalization_profile.

Expected column count after these decisions:
- Data Dictionary: 122 columns.
- ERD: 122 columns.

This is an expected count, not a validation result. The actual final count must
be calculated from the resulting documents.

## 7. Constraints and Integrity Review Still Required

The column reconciliation does not complete the schema review.

The next review must explicitly validate:

- all primary keys and foreign keys;
- experiment/run composite foreign key;
- revision and run-number uniqueness;
- unique sequence constraints for metrics and events;
- DatasetVersionFile path uniqueness and path confinement;
- RunManifest state-dependent nullability;
- status-dependent timestamps and failure_reason;
- checksum length and hexadecimal validation;
- non-negative file sizes, run numbers, steps and sequence numbers;
- finite numeric metric values;
- RunDataset roles and composite key;
- artifact and source snapshot storage reference rules;
- deletion restrictions and archival behavior;
- intended indexes and query access paths.

## 8. Implementation Boundary

This plan records schema decisions for review.

It does not generate SQL, modify PostgreSQL, create migrations or implement
storage adapters.

The ERD and Data Dictionary may be updated only after this plan is reviewed.
A final column, type, constraint and relationship reconciliation must pass
before SQL migration design begins.
