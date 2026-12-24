# NEXUS Experiment Data Dictionary

Stage: 2.1.2
Database target: PostgreSQL
Identifier convention: UUID
Timestamp convention: TIMESTAMPTZ in UTC

## 1. research_projects

| Column | Type | Constraint | Description |
|---|---|---|---|
| id | UUID | PK | Project identity |
| name | VARCHAR(200) | NOT NULL | Project name |
| description | TEXT | NULL | Description |
| status | VARCHAR(20) | NOT NULL, CHECK | active or archived |
| created_at | TIMESTAMPTZ | NOT NULL | Creation time |
| updated_at | TIMESTAMPTZ | NOT NULL | Last update |

## 2. experiments

| Column | Type | Constraint | Description |
|---|---|---|---|
| id | UUID | PK | Experiment identity |
| project_id | UUID | FK, NOT NULL | Parent research project |
| name | VARCHAR(200) | NOT NULL | Current display name |
| description | TEXT | NULL | Description |
| status | VARCHAR(20) | NOT NULL, CHECK | draft, active or archived |
| created_at | TIMESTAMPTZ | NOT NULL | Creation time |
| updated_at | TIMESTAMPTZ | NOT NULL | Last update |

Recommended unique constraint: (project_id, name), subject to rename policy.

## 3. experiment_revisions

| Column | Type | Constraint | Description |
|---|---|---|---|
| id | UUID | PK | Revision identity |
| experiment_id | UUID | FK, NOT NULL | Parent experiment |
| revision_number | INTEGER | NOT NULL, CHECK > 0 | Revision sequence |
| name_snapshot | VARCHAR(200) | NOT NULL | Name at revision time |
| objective | TEXT | NOT NULL | Research objective |
| hypothesis | TEXT | NULL | Research hypothesis |
| methodology | TEXT | NULL | Research methodology |
| specification_json | JSONB | NOT NULL | Canonical specification |
| specification_sha256 | CHAR(64) | NOT NULL | Specification digest |
| created_at | TIMESTAMPTZ | NOT NULL | Creation time |
| created_by | UUID | NULL | Deferred actor reference |

Unique:
- (experiment_id, revision_number)
- (experiment_id, id)

Revisions are immutable.

## 4. experiment_runs

| Column | Type | Constraint | Description |
|---|---|---|---|
| id | UUID | PK | Run identity |
| experiment_id | UUID | FK, NOT NULL | Parent experiment |
| experiment_revision_id | UUID | Composite FK, NOT NULL | Exact revision used |
| run_number | INTEGER | NOT NULL, CHECK > 0 | Run sequence |
| status | VARCHAR(20) | NOT NULL, CHECK | Run lifecycle state |
| created_at | TIMESTAMPTZ | NOT NULL | Creation time |
| queued_at | TIMESTAMPTZ | NULL | Queue time |
| started_at | TIMESTAMPTZ | NULL | Execution start |
| finished_at | TIMESTAMPTZ | NULL | Execution finish |
| failure_reason | TEXT | NULL | Failure explanation |

Unique: (experiment_id, run_number).

Composite foreign key:
(experiment_id, experiment_revision_id)
references experiment_revisions(experiment_id, id).

Run statuses:
created, queued, preparing, running, completed,
failed, cancelled, interrupted.

## 5. run_manifests

| Column | Type | Constraint | Description |
|---|---|---|---|
| run_id | UUID | PK, FK | Parent run |
| source_git_sha | VARCHAR(64) | NULL | Source commit |
| source_worktree_state | VARCHAR(20) | NOT NULL, CHECK | clean, dirty or unversioned |
| source_diff_sha256 | CHAR(64) | NULL | Dirty diff digest |
| source_snapshot_object_key | TEXT | NULL | Archived source snapshot |
| reproducibility_status | VARCHAR(30) | NOT NULL, CHECK | complete, partial, not_reproducible |
| python_version | VARCHAR(50) | NOT NULL | Python runtime |
| framework_name | VARCHAR(100) | NULL | ML framework |
| framework_version | VARCHAR(50) | NULL | Framework version |
| cuda_version | VARCHAR(50) | NULL | CUDA runtime |
| cuda_driver_version | VARCHAR(50) | NULL | GPU driver |
| compute_device | VARCHAR(50) | NOT NULL | cpu, cuda or accelerator |
| precision | VARCHAR(30) | NULL | fp32, fp16, bf16 or other |
| random_seed | BIGINT | NULL | Random seed |
| dependency_lock_sha256 | CHAR(64) | NULL | Dependency fingerprint |
| config_sha256 | CHAR(64) | NOT NULL | Effective config digest |
| hardware_json | JSONB | NOT NULL | GPU, CPU, RAM and device details |
| runtime_json | JSONB | NOT NULL | OS and runtime metadata |
| captured_at | TIMESTAMPTZ | NOT NULL | Capture time |

One manifest per run.
A complete manifest must satisfy the provenance requirements
documented in the data architecture.

## 6. run_parameters

| Column | Type | Constraint | Description |
|---|---|---|---|
| id | UUID | PK | Parameter identity |
| run_id | UUID | FK, NOT NULL | Parent run |
| parameter_key | VARCHAR(200) | NOT NULL | Parameter name |
| value_json | JSONB | NOT NULL | Effective typed JSON value |
| source | VARCHAR(30) | NOT NULL | default, revision, override |
| created_at | TIMESTAMPTZ | NOT NULL | Record time |

Unique: (run_id, parameter_key).

Parameters represent the effective configuration for that run.

## 7. run_metrics

| Column | Type | Constraint | Description |
|---|---|---|---|
| id | UUID | PK | Metric record |
| run_id | UUID | FK, NOT NULL | Parent run |
| sequence_number | BIGINT | NOT NULL, CHECK >= 0 | Run-local ordering |
| metric_key | VARCHAR(200) | NOT NULL | Metric name |
| value | DOUBLE PRECISION | NOT NULL | Finite numeric value |
| step | BIGINT | NULL, CHECK >= 0 | Training or simulation step |
| recorded_at | TIMESTAMPTZ | NOT NULL | Measurement time |
| context_json | JSONB | NOT NULL | Additional dimensions |

Unique: (run_id, sequence_number).

Metric values must be finite.
Repeated metric keys at different sequence numbers are allowed.

## 8. datasets

| Column | Type | Constraint | Description |
|---|---|---|---|
| id | UUID | PK | Dataset identity |
| name | VARCHAR(200) | NOT NULL | Dataset name |
| description | TEXT | NULL | Dataset description |
| created_at | TIMESTAMPTZ | NOT NULL | Creation time |

## 9. dataset_versions

| Column | Type | Constraint | Description |
|---|---|---|---|
| id | UUID | PK | Dataset version identity |
| dataset_id | UUID | FK, NOT NULL | Parent dataset |
| version_label | VARCHAR(100) | NOT NULL | Version identifier |
| checksum_sha256 | CHAR(64) | NOT NULL | Aggregate manifest digest |
| manifest_format | VARCHAR(30) | NOT NULL | Canonical manifest version |
| file_count | INTEGER | NOT NULL, CHECK >= 0 | Number of files |
| total_size_bytes | BIGINT | NOT NULL, CHECK >= 0 | Total bytes |
| metadata_json | JSONB | NOT NULL | Dataset schema and metadata |
| created_at | TIMESTAMPTZ | NOT NULL | Registration time |

Unique: (dataset_id, version_label).

## 10. dataset_version_files

| Column | Type | Constraint | Description |
|---|---|---|---|
| id | UUID | PK | File record identity |
| dataset_version_id | UUID | FK, NOT NULL | Parent dataset version |
| relative_path | TEXT | NOT NULL | Normalized relative file path |
| checksum_sha256 | CHAR(64) | NOT NULL | File content digest |
| size_bytes | BIGINT | NOT NULL, CHECK >= 0 | File size |
| media_type | VARCHAR(150) | NULL | MIME type |
| storage_backend | VARCHAR(50) | NOT NULL | Storage adapter |
| storage_container | VARCHAR(200) | NULL | Bucket or container |
| object_key | TEXT | NOT NULL | Durable object identifier |

Unique: (dataset_version_id, relative_path).

Paths must be normalized, relative and confined to the dataset root.

## 11. run_datasets

| Column | Type | Constraint | Description |
|---|---|---|---|
| run_id | UUID | PK, FK | Parent run |
| dataset_version_id | UUID | PK, FK | Exact dataset version |
| role | VARCHAR(30) | PK, CHECK | Dataset usage role |
| mapping_json | JSONB | NOT NULL | Optional schema mapping |
| created_at | TIMESTAMPTZ | NOT NULL | Association time |

Composite primary key:
(run_id, dataset_version_id, role).

Allowed roles:
train, validation, test, inference, reference, other.

## 12. artifacts

| Column | Type | Constraint | Description |
|---|---|---|---|
| id | UUID | PK | Artifact identity |
| run_id | UUID | FK, NOT NULL | Parent run |
| artifact_type | VARCHAR(50) | NOT NULL | Artifact classification |
| name | VARCHAR(255) | NOT NULL | Display name |
| storage_backend | VARCHAR(50) | NOT NULL | Storage adapter |
| storage_container | VARCHAR(200) | NULL | Bucket or container |
| object_key | TEXT | NOT NULL | Durable object key |
| checksum_sha256 | CHAR(64) | NOT NULL | Content digest |
| size_bytes | BIGINT | NOT NULL, CHECK >= 0 | Artifact size |
| media_type | VARCHAR(150) | NULL | MIME type |
| metadata_json | JSONB | NOT NULL | Additional metadata |
| created_at | TIMESTAMPTZ | NOT NULL | Registration time |

Large binary payloads are not stored in PostgreSQL.

## 13. run_events

| Column | Type | Constraint | Description |
|---|---|---|---|
| id | UUID | PK | Event identity |
| run_id | UUID | FK, NOT NULL | Parent run |
| sequence_number | BIGINT | NOT NULL, CHECK >= 0 | Run-local ordering |
| event_type | VARCHAR(100) | NOT NULL | Event category |
| from_status | VARCHAR(20) | NULL | Previous lifecycle status |
| to_status | VARCHAR(20) | NULL | New lifecycle status |
| occurred_at | TIMESTAMPTZ | NOT NULL | Event time |
| payload_json | JSONB | NOT NULL | Event context |

Unique: (run_id, sequence_number).

Events are append-only at the application policy level.

## 14. Common database conventions

- UUID primary identifiers.
- Explicit foreign keys.
- TIMESTAMPTZ timestamps normalized to UTC.
- JSONB for structured and typed metadata.
- SHA-256 hexadecimal digest validation.
- Non-negative sizes, steps and sequence numbers.
- RESTRICT deletion policy for research history.
- Database transactions for multi-entity operations.
