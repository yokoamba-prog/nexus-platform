# NEXUS Experiment Lifecycle & Reproducibility Specification

Status: Proposed — Stage 2.1.3
Scope: Logical lifecycle, execution integrity and reproducibility contract
Dependencies: Stage 2.1.1 Domain Model; Stage 2.1.2 Data Architecture
Implementation boundary: No SQL migration or infrastructure deployment in this stage

## 1. Purpose

This specification defines the lifecycle contract for research projects, experiments,
immutable experiment revisions and experiment runs. It also defines the evidence
required to assess whether a run can be reproduced.

The objectives are to:

- Make every experiment execution independently identifiable.
- Preserve the exact experiment revision selected for each run.
- Make run state transitions explicit, auditable and concurrency-safe.
- Prevent completed or terminal runs from being silently modified or restarted.
- Preserve execution inputs, source provenance and environment information.
- Distinguish provenance completeness from deterministic output equivalence.
- Define recovery and retry behavior without mutating historical executions.

This document is a logical specification. It does not implement a database migration,
queue, worker scheduler, object-storage provider or production recovery service.

## 2. Core Concepts and Terminology

### 2.1 ResearchProject

A ResearchProject is the top-level research workspace. It groups experiments
and provides an archival boundary.

### 2.2 Experiment

An Experiment represents a research or engineering activity. It has a lifecycle
status and owns an ordered sequence of immutable revisions.

### 2.3 ExperimentRevision

An ExperimentRevision is an immutable snapshot of the experiment definition.
It captures the exact research objective, hypothesis, methodology and structured
specification used to configure one or more runs.

A revision is never edited in place. A logical change creates a new revision.

### 2.4 ExperimentRun

An ExperimentRun is one execution of one exact ExperimentRevision.

A run has:
- Its own UUID.
- A run number unique within its parent experiment.
- A reference to one exact experiment revision.
- A current lifecycle status.
- Lifecycle timestamps.
- An immutable record of execution inputs after queueing.
- An associated RunManifest.
- Append-only lifecycle events, metrics and artifact records.

A retry is a new run, not a reopening of an existing run.

### 2.5 RunManifest

A RunManifest is the provenance record for one run. Exactly one manifest belongs
to each run. It records source, configuration, dependencies, dataset identity,
randomness policy, software runtime and hardware information.

### 2.6 Provenance completeness

Provenance completeness measures whether enough trustworthy evidence was captured
to reconstruct and inspect the execution context. It does not by itself guarantee
that every output will be bit-for-bit identical on another machine.

## 3. Lifecycle of Research Projects and Experiments

### 3.1 ResearchProject lifecycle

Allowed transition:

| Current status | Target status | Allowed |
|---|---|---|
| ACTIVE | ARCHIVED | Yes |
| ARCHIVED | ACTIVE | No, not in the initial contract |

ARCHIVED is terminal in the initial implementation scope.

Archiving a project:
- Prevents creation of new experiments under the project.
- Prevents new revisions and run submissions under the project.
- Preserves all existing experiments, revisions, runs and artifacts.
- Must not delete historical data.
- Must be rejected while a run in the project is non-terminal.

Restoration of archived projects is explicitly deferred. It requires a future
authorization and audit policy rather than silently reversing archival state.

### 3.2 Experiment lifecycle

Allowed transitions:

| Current status | Target status | Allowed |
|---|---|---|
| DRAFT | ACTIVE | Yes |
| DRAFT | ARCHIVED | Yes |
| ACTIVE | ARCHIVED | Yes |
| ARCHIVED | DRAFT | No |
| ARCHIVED | ACTIVE | No |

ARCHIVED is terminal in the initial contract.

Activation requires at least one valid immutable revision. Only ACTIVE experiments
under ACTIVE projects may accept new run submissions.

Archiving an experiment:
- Blocks new revisions and new run submissions.
- Preserves all previous revisions and runs.
- Must be rejected while the experiment has a non-terminal run.
- Does not mutate the status or contents of historical runs.

### 3.3 Experiment revision lifecycle

ExperimentRevision has no mutable lifecycle status.

Rules:
1. The first valid revision is numbered 1.
2. Revision numbers increase monotonically within one experiment.
3. A revision number is never reused after a committed revision.
4. Revision content is immutable after creation.
5. Every revision has a canonical specification digest.
6. A run must reference an exact revision belonging to its experiment.
7. Updating an experiment creates a new revision; existing runs remain attached
   to the revision they originally selected.
8. Revision creation and revision-number allocation must be concurrency-safe.

When a caller does not explicitly select a revision, the service may resolve the
latest committed revision at run-creation time. The resolved revision UUID must
then be persisted on the run. A queued run must never dynamically follow a newer
revision.

## 4. ExperimentRun State Machine

### 4.1 Supported states

| State | Meaning | Terminal |
|---|---|---|
| CREATED | Run record and initial execution request created | No |
| QUEUED | Run accepted for scheduling | No |
| PREPARING | Worker is validating and preparing execution inputs | No |
| RUNNING | Experiment workload is executing | No |
| COMPLETED | Workload finished successfully | Yes |
| FAILED | Workload or preparation failed with a known error | Yes |
| CANCELLED | Cancellation was requested and execution was confirmed stopped | Yes |
| INTERRUPTED | Execution was lost or forcibly terminated unexpectedly | Yes |

### 4.2 Allowed transitions

| From | To | Allowed |
|---|---|---|
| CREATED | QUEUED | Yes |
| CREATED | CANCELLED | Yes |
| QUEUED | PREPARING | Yes |
| QUEUED | FAILED | Yes |
| QUEUED | CANCELLED | Yes |
| QUEUED | INTERRUPTED | Yes |
| PREPARING | RUNNING | Yes |
| PREPARING | FAILED | Yes |
| PREPARING | CANCELLED | Yes |
| PREPARING | INTERRUPTED | Yes |
| RUNNING | COMPLETED | Yes |
| RUNNING | FAILED | Yes |
| RUNNING | CANCELLED | Yes |
| RUNNING | INTERRUPTED | Yes |

All transitions not listed above are rejected.

A terminal state cannot transition to another state. In particular:
- COMPLETED cannot become FAILED.
- FAILED cannot become RUNNING.
- CANCELLED cannot become QUEUED.
- INTERRUPTED cannot become RUNNING.
- A terminal run cannot be reused for another execution.

### 4.3 Transition semantics

CREATED:
- The run identity and run number have been allocated.
- The selected experiment revision has been validated.
- Initial run inputs and the initial manifest record have been persisted.
- The run may be queued or cancelled before scheduling.

QUEUED:
- The run has been accepted for scheduling.
- Its selected revision, effective parameters and dataset-version references are frozen.
- The scheduler may assign it to an eligible compute worker.

PREPARING:
- A worker has accepted the execution.
- Source, dependencies, configuration and dataset references are being validated.
- Actual runtime and hardware provenance is being captured.
- The workload itself has not yet entered the RUNNING state.

RUNNING:
- The workload has begun.
- The actual execution environment has been captured.
- The RunManifest has been finalized and frozen.
- Parameters and input dataset references cannot be changed.

COMPLETED:
- The workload ended successfully.
- Required completion metadata has been persisted.
- Any produced artifacts must be registered only after upload and checksum verification.

FAILED:
- A known execution or preparation error prevented successful completion.
- A non-empty failure_reason is mandatory.
- Diagnostic details should be recorded in the terminal event payload and appropriate logs.

CANCELLED:
- An authorized cancellation was requested.
- The worker or execution supervisor has confirmed that the workload stopped.
- The cancellation reason should be captured in the terminal event payload.
- A cancellation request alone must not prematurely mark a still-running process as stopped.

INTERRUPTED:
- Execution was unexpectedly lost, terminated or could no longer be safely supervised.
- The interruption reason and available worker diagnostics should be recorded.
- An interrupted run is terminal and is not resumed in place.

### 4.4 Cancellation race

A cancellation request may race with successful completion or failure.

The database transaction that first commits a valid terminal transition wins.
After a terminal state is committed, any competing terminal transition is rejected.

If a worker cannot confirm that cancellation stopped execution, the supervisor must
not claim CANCELLED. Once the execution is known to be lost or unsafe to continue,
INTERRUPTED is the appropriate terminal state.

## 5. Lifecycle Timestamp Contract

All timestamps are timezone-aware and normalized to UTC.

| Field | Set when | Meaning |
|---|---|---|
| created_at | Run creation | Run record creation time |
| queued_at | CREATED -> QUEUED | Accepted for scheduling |
| started_at | PREPARING -> RUNNING | Workload execution start |
| finished_at | Any terminal transition | Time the run became terminal |

The PREPARING transition is represented by its RunEvent timestamp. A dedicated
preparing_at column is not required by this logical contract because the ordered
event history already records it.

Rules:
- No lifecycle timestamp may precede created_at.
- Present lifecycle timestamps must be chronologically non-decreasing.
- started_at is null unless the run entered RUNNING.
- finished_at is null while the run is non-terminal.
- finished_at is required for every terminal state.
- A run may become FAILED, CANCELLED or INTERRUPTED before started_at exists.
- The timestamp of each committed transition must be recorded in its event.
- Event sequence, not wall-clock timestamp, is the authoritative ordering key.

The domain constructor must validate timestamp order as strictly as the transition
method. It must not accept an out-of-order timestamp snapshot merely because the
individual timestamps are timezone-aware.

## 6. Run Numbering and Revision Binding

### 6.1 Run numbering

Run numbers are positive integers, unique within an experiment.

Constraint:
UNIQUE(experiment_id, run_number)

Allocation contract:
1. Begin a database transaction.
2. Lock the parent experiment row using SELECT FOR UPDATE.
3. Verify the project and experiment permit new runs.
4. Validate the selected revision belongs to the same experiment.
5. Allocate the next committed run number.
6. Insert the run and its initial records.
7. Commit.

A committed run number is never reused, even if the run is later cancelled or fails.
Gaps are acceptable and must not be interpreted as missing or corrupt history.

### 6.2 Revision binding

Every run must have:
- experiment_id
- experiment_revision_id
- run_number

The pair (experiment_id, experiment_revision_id) must reference a revision owned
by the same experiment.

The application must not accept a revision from a different experiment even when
the UUID itself is valid. The database composite foreign key remains the final
integrity safeguard.

### 6.3 Revision-number allocation

Revision creation and run creation must serialize against the same parent
Experiment row.

Revision allocation contract:

1. Begin a database transaction.
2. Lock the parent experiment row using SELECT FOR UPDATE.
3. Verify that the experiment is not ARCHIVED and its project is ACTIVE.
4. Read the highest committed revision number.
5. Allocate the next positive revision number.
6. Insert the immutable revision.
7. Commit.

Run creation must acquire the same parent-row lock before resolving the
selected or latest revision. It must read the latest revision after acquiring
the lock, preventing an ambiguous latest-revision selection.

Revision numbers are never reused after a committed revision. Failed
transactions must not create visible revision records.

DRAFT and ACTIVE experiments may receive new revisions. ARCHIVED experiments
may not receive new revisions.

## 7. Run Events and Audit Integrity

### 7.1 Event model

RunEvent is an append-only record of a lifecycle or operational event.

The initial event is:
- event_type: run.created
- sequence_number: 0
- from_status: null
- to_status: created

Recommended lifecycle event types:

| Event type | State implication |
|---|---|
| run.created | Initial record |
| run.queued | CREATED -> QUEUED |
| run.preparing | QUEUED -> PREPARING |
| run.started | PREPARING -> RUNNING |
| run.completed | RUNNING -> COMPLETED |
| run.failed | Non-terminal -> FAILED |
| run.cancelled | Non-terminal -> CANCELLED |
| run.interrupted | Non-terminal -> INTERRUPTED |

Optional operational events may include:
- run.worker_assigned
- run.source_verified
- run.dependencies_verified
- run.dataset_verified
- run.checkpoint_created
- run.artifact_registered

High-frequency telemetry and heartbeat traffic should not be written as unbounded
RunEvent records. It belongs in an operational telemetry channel or a future
dedicated execution-monitoring subsystem.

### 7.2 Event sequencing

Sequence numbers are unique within a run:
UNIQUE(run_id, sequence_number)

The initial event uses sequence 0. Each later committed event receives a greater
sequence number.

Event sequence is the authoritative order. Wall-clock timestamps are supporting
evidence and may not be used as the sole event ordering mechanism.

Events must not be updated or deleted through normal application interfaces.

### 7.3 Atomic state transition

A state transition and its corresponding event must be persisted in one transaction.

The transaction must:
1. Lock the run row or use a compare-and-swap update.
2. Read and validate the current status.
3. Validate the requested transition.
4. Validate transition-specific invariants and timestamps.
5. Update the current run status and applicable timestamps.
6. Allocate the next event sequence number.
7. Insert the immutable event record.
8. Commit both changes together.

A transaction failure must leave neither the status update nor the event committed.

A stale worker must not be allowed to overwrite a newer run state. The implementation
must use row locking or an equivalent optimistic concurrency condition.

For the initial persistence implementation, RunEvent writes must serialize
on the parent ExperimentRun row.

The writer must:
- Lock the run row.
- Allocate the next sequence number.
- Insert the event.
- Commit the event in the same transaction as any associated state update.

RunMetric uses a separate run-local sequence namespace. The initial execution
contract permits one authoritative metric writer per run. That writer assigns
monotonically increasing sequence numbers and persists observations in ordered
batches.

Multiple concurrent metric writers must not be enabled until a database-backed
per-run allocator or a fenced single-writer mechanism has been designed and
tested. The unique database constraint remains the final duplicate-sequence
safeguard.

## 8. Run Creation Transaction

Run creation is one atomic metadata operation.

The initial transaction must:
1. Lock the parent experiment.
2. Confirm the project is ACTIVE.
3. Confirm the experiment is ACTIVE.
4. Validate the selected immutable revision.
5. Allocate the next run number.
6. Validate the effective parameter snapshot.
7. Validate selected immutable dataset versions.
8. Insert ExperimentRun in CREATED state.
9. Insert exactly one RunManifest record.
10. Insert the initial RunParameter snapshot.
11. Insert RunDataset references.
12. Insert run.created as sequence 0.
13. Commit.

The exact subset of run parameters and dataset references may be empty when a
workload legitimately has no configurable parameters or external datasets.
That absence must be explicit in the effective configuration.

External object uploads cannot be made atomic with a PostgreSQL transaction.
They must use a staged-upload, verification and registration process. Unreferenced
temporary uploads must be eligible for safe cleanup.

## 9. Run Input Immutability

The following inputs are frozen when the run transitions to QUEUED:

- experiment_revision_id
- run_number
- effective run parameter values
- parameter sources
- selected dataset-version references and roles
- effective configuration identity
- requested execution profile

Once RUNNING, these inputs must never be changed.

If a queued run needs different parameters, a different revision or different data,
the original run must be cancelled and a new run must be created.

Run metrics and artifacts are append-only outputs. They do not authorize changing
the original execution inputs.

## 10. RunManifest Lifecycle

### 10.1 Manifest creation

Exactly one RunManifest row must be created in the same database transaction as
its ExperimentRun.

At initial creation, the manifest captures all known request-time evidence:
- source identity and worktree state
- dependency lock identity
- effective configuration digest
- selected dataset-version identities
- master random seed or explicit deterministic seed policy
- requested compute device and execution profile
- expected runtime image or environment profile

The schema's required runtime and hardware JSON documents must be valid JSON
documents even when actual worker hardware has not yet been allocated. They may
record an explicit capture state such as pending and distinguish requested values
from observed values.

The Python and runtime version recorded at submission must not be misrepresented
as the actual worker version. Actual worker values must be captured during PREPARING.

### 10.2 Manifest preparation and finalization

During PREPARING, the worker must:
1. Verify the requested source identity.
2. Verify source snapshot or Git commit availability.
3. Verify dependency lock identity.
4. Resolve and verify the effective configuration.
5. Verify immutable dataset references and checksums.
6. Capture actual Python, OS, framework and accelerator runtime information.
7. Capture actual CPU, RAM, GPU, VRAM and device details where available.
8. Capture random seed and deterministic-execution settings.
9. Evaluate provenance completeness.

Before PREPARING -> RUNNING commits, the manifest must be finalized and frozen.
The manifest finalization and the transition to RUNNING must be atomic.

If execution terminates before RUNNING, the manifest must be finalized with the
evidence available at termination and must not claim complete provenance when
required execution evidence was never captured.

A finalized manifest cannot be silently rewritten. Corrections require an explicit
append-only audit mechanism or a new run; this mechanism is deferred to a later
persistence contract.

For a terminal transition before RUNNING, manifest finalization, the run's
terminal status update and the corresponding terminal RunEvent must commit
in the same database transaction.

If any of these writes fails, none may commit. The system must not expose a
terminal run with a PENDING manifest or a FINALIZED manifest without its
corresponding terminal audit event.

## 11. Reproducibility Evidence Contract

### 11.1 Source provenance

The manifest must identify the exact source used for execution.

For a clean worktree:
- Record the Git commit SHA.
- Ensure the referenced commit is available.
- Record the source repository identity.

For a dirty worktree:
- Record the base commit SHA when available.
- Capture a source snapshot containing the effective changes.
- Record a SHA-256 digest of the diff or canonical source snapshot.
- Store the source snapshot under a durable object reference.

For unversioned source:
- Archive the complete executable source snapshot.
- Verify the archived snapshot checksum.
- A clean Git commit SHA must not be fabricated.

A dirty or unversioned source without a verified durable snapshot cannot receive
complete provenance status.

### 11.2 Dependency provenance

Capture:
- Dependency lockfile identity and SHA-256.
- Python version.
- Operating system and relevant runtime details.
- Framework name and version.
- CUDA runtime and driver versions where applicable.
- Any required system-level or native dependency information.

A hash alone proves identity only when the corresponding lockfile content remains
available. The lockfile must be recoverable from the committed source or a durable
snapshot.

Installing unconstrained latest package versions is not an acceptable reproducible
execution policy.

### 11.3 Configuration provenance

The effective configuration is the resolved combination of:
- experiment revision defaults
- run-specific overrides
- execution settings that influence the workload

RunParameter records represent the effective typed values and their source.

The configuration digest must be calculated from a canonical representation.
Canonicalization profile: RFC 8785 JSON Canonicalization Scheme (JCS), profile identifier: nexus-jcs-v1.
- UTF-8 encoding.
- Unicode code point sequences are preserved exactly; no Unicode normalization is applied.
- Object properties are sorted recursively according to RFC 8785.
- No insignificant whitespace.
- JSON types preserved.
- Non-finite numeric values rejected.
- Null values represented explicitly.
- Canonicalization version recorded with provenance metadata.

The digest is SHA-256 over the canonical UTF-8 bytes.

The input MUST comply with the I-JSON constraints required by JCS.
Duplicate object property names and invalid Unicode MUST be rejected.
JSON numbers MUST follow JCS IEEE 754 binary64 serialization semantics.
Values requiring greater integer precision or exact decimal semantics
MUST use schema-defined typed strings.

The canonicalization profile identifier MUST be retained with the digest.
The same profile MUST be used for experiment specification and effective
run configuration digests.

Reference: https://www.rfc-editor.org/rfc/rfc8785.html

The configuration cannot be reconstructed from a digest alone. The complete
effective parameter/configuration values must remain available.

### 11.4 Dataset provenance

Each run must reference exact immutable DatasetVersion identifiers and semantic
roles.

For every dataset version:
- All file paths are normalized and confined to the dataset root.
- Every file has a verified SHA-256 checksum.
- The canonical aggregate manifest checksum is verified.
- The storage references are durable.
- The version cannot be mutated after registration.

External mutable data sources must be snapshotted or exported into a versioned
dataset before a run can claim complete provenance.

A URL to a mutable remote dataset is not sufficient evidence of data identity.

### 11.5 Randomness provenance

For stochastic workloads:
- A master random seed must be recorded.
- If the caller does not provide one, the platform should generate one before
  execution and persist it.
- The seed must be within the supported non-negative signed BIGINT range.
- Derived seeds for individual libraries, workers or devices must be recorded
  when they affect the workload.
- Deterministic algorithm settings must be captured.
- Data-loader or distributed-worker seed policies must be documented where relevant.

For workloads that are deterministic by construction, a null random_seed is allowed
only when the effective configuration explicitly declares the deterministic policy.

A stochastic workload with no recoverable seed policy cannot be classified as
complete provenance.

### 11.6 Runtime and hardware provenance

Capture actual execution values rather than only requested values:

Software:
- Python version.
- Operating system and architecture.
- Framework name and version.
- CUDA runtime and driver versions where applicable.
- Relevant native libraries and dependency versions.

Hardware:
- CPU model and available core information.
- System RAM.
- GPU or accelerator model.
- Device count and relevant accelerator properties.
- VRAM or accelerator memory capacity.
- Compute capability or equivalent device details where available.

Execution:
- Actual device used.
- Precision mode.
- Deterministic algorithm configuration.
- Runtime image or environment identity.
- Relevant environment variables that affect computation, excluding secrets.

Credentials, access tokens, passwords and secret environment values must never be
stored in the manifest or run logs.

## 12. Reproducibility Classification

The initial reproducibility_status values are:

| Status | Definition |
|---|---|
| complete | All required provenance evidence for the declared workload profile was captured and verified |
| partial | Some non-critical evidence is missing, but the run can still be inspected with stated limitations |
| not_reproducible | Critical source, configuration, data identity or integrity evidence is missing or invalid |

Classification rules:
- A missing critical source snapshot prevents complete status.
- A missing effective configuration prevents complete status.
- A missing immutable dataset identity for a data-dependent workload prevents complete status.
- Missing seed policy for a stochastic workload prevents complete status.
- An unverified dependency lock prevents complete status.
- Missing actual worker environment evidence prevents complete status.
- A checksum mismatch is an integrity failure and must not be classified as complete.
- Any workload-specific exception must be explicitly declared and justified.

The word complete describes provenance evidence completeness. It does not promise
bitwise-identical outputs across GPU models, drivers, frameworks or nondeterministic
kernels.

## 13. Reproducibility and Outcome-Equivalence Policies

The execution specification declares two separate concepts.

### 13.1 Outcome-equivalence target

| Target | Meaning |
|---|---|
| bitwise | Output bytes are expected to be identical under a declared controlled environment |
| numerical | Numeric outputs are expected to match within a declared tolerance |
| statistical | Repeated stochastic outcomes are evaluated under a declared statistical protocol |

The target, tolerance or statistical protocol must be recorded in the
immutable effective configuration or manifest metadata.

### 13.2 Provenance-only policy

A workload may declare provenance_only when NEXUS records source, configuration,
data, dependency and environment evidence but does not claim output equivalence.

provenance_only is not an output-equivalence target. It describes the scope
of the reproducibility claim.

### 13.3 Classification remains independent

A target declaration does not override provenance classification.

A run may request bitwise equivalence but still be classified partial if
required evidence is missing. A run may have complete provenance while its
declared numerical or statistical outcome-equivalence target is not achieved.

## 14. Failure, Interruption and Recovery

### 14.1 FAILED

Use FAILED when the platform has a known error outcome, such as:
- invalid execution configuration
- dependency resolution failure
- source or dataset validation error
- workload exception
- unrecoverable application error

A non-empty failure_reason is mandatory.

### 14.2 CANCELLED

Use CANCELLED only after the workload is confirmed stopped because of an authorized
cancellation request.

Cancellation reason and actor context should be captured in the event payload.

### 14.3 INTERRUPTED

Use INTERRUPTED when execution is lost, unexpectedly terminated or can no longer
be safely supervised.

A worker lease or heartbeat mechanism may later support interruption detection.
The exact lease duration, fencing token, heartbeat cadence and worker-expiry policy
are deferred to the orchestration contract.

### 14.4 Retry policy

A failed, cancelled or interrupted run is never reset to CREATED.

A retry creates a new ExperimentRun with:
- a new UUID
- a new run_number
- the selected immutable experiment revision
- an explicit effective parameter snapshot
- exact dataset-version references
- a new RunManifest
- a new event sequence beginning at zero

The retry may reuse the same revision, parameters and datasets when appropriate.
It must not silently inherit mutable values from the previous run.

### 14.5 Checkpoint resume

Checkpoint resume is a new run.

The new run must:
- reference the exact checkpoint artifact from the prior run
- record the source run and checkpoint identity in its effective configuration
  or provenance metadata
- record its own environment and random seed policy
- have its own manifest and lifecycle events

The original run remains terminal and unchanged.

A dedicated retry/resume lineage foreign key is a candidate schema enhancement
and is not silently assumed to exist in the current ERD.

## 15. Concurrency and Idempotency Contract

Run-number allocation must serialize on the parent experiment row.

Run-state transitions must serialize on the run row or use a correct optimistic
concurrency condition.

Event-sequence allocation must be atomic within the same transaction as event insert.

Job delivery may be at-least-once. The worker must not assume that a queue message
is delivered exactly once.

A future orchestration implementation must provide:
- idempotent dispatch identity
- duplicate-delivery protection
- worker lease or fencing semantics
- a transactional outbox or equivalent reliable dispatch mechanism

Exactly-once distributed execution is not claimed by this specification.

## 16. Artifact Integrity

Artifact registration follows this sequence:
1. Produce the artifact in a controlled temporary location.
2. Upload it to the selected durable storage backend.
3. Verify the uploaded object's checksum and size.
4. Insert artifact metadata and durable object reference.
5. Mark the artifact available only after successful verification.

Signed URLs are temporary access mechanisms and must not be stored as permanent
artifact identity.

Failed uploads must not create metadata that falsely represents an available artifact.
Temporary orphan objects may be cleaned up only after reference checks.

## 17. Security and Sensitive Metadata

The manifest and event payload must not capture:
- passwords
- API keys
- access tokens
- private credentials
- secret environment variable values
- unrelated personal information

Environment capture must use an allowlist of relevant non-secret values.

Source snapshots and artifacts must follow the project's access-control and retention
policies when those subsystems are introduced.

## 18. Domain Model Changes Required Before Implementation

The following changes are required to align the Stage 2.1.1 domain model with the
Stage 2.1.2 data architecture:

ExperimentRun:
- Add experiment_revision_id as a UUID.
- Add run_number as a positive integer.
- Validate both fields.
- Preserve the existing immutable entity behavior.
- Validate chronological ordering of all supplied lifecycle timestamps.
- Validate status-specific timestamp invariants.
- Keep terminal states immutable.

ExperimentRevision:
- Add a dedicated immutable domain entity.
- Include experiment_id, revision_number, name_snapshot, objective, hypothesis,
  methodology, specification digest and creation metadata.
- Validate positive revision numbering.
- Validate the SHA-256 digest format.
- Prevent mutation of nested structured specification data.

RunManifest:
- Introduce a domain/value-object contract for provenance evidence.
- Separate requested environment from observed environment.
- Define manifest finalization and classification rules.
- Prevent changes after finalization.

RunEvent:
- Define event identity, run identity, sequence, type, timestamp and payload contract.
- Prevent mutation after persistence.

Cross-entity checks:
- The selected revision must belong to the run's experiment.
- The selected datasets must be immutable and checksum-verified.
- These checks must be enforced by an application/domain service and by database
  constraints where relational integrity applies.

No implementation or migration is authorized merely by this specification.

## 19. Acceptance Criteria for Stage 2.1.3

The specification is accepted when:
- Project and experiment archival rules are explicit.
- Experiment revision immutability and numbering are explicit.
- All run states and permitted transitions are documented.
- Terminal-state behavior is unambiguous.
- Timestamp semantics and invariants are explicit.
- Run-number concurrency rules are explicit.
- State transitions and events are atomic.
- Manifest creation, preparation, finalization and freeze points are explicit.
- Source, dependency, configuration, dataset, randomness and environment evidence
  requirements are documented.
- Provenance completeness is distinguished from bitwise determinism.
- Retry, cancellation, interruption and checkpoint-resume behavior are explicit.
- Domain model changes required before implementation are listed.
- The state-machine diagram matches the transition table.
- Static consistency validation passes.
- The documentation is committed and GitHub CI passes.

## 20. Deferred Decisions

The following items are intentionally deferred:
- SQL migrations and ORM persistence mapping.
- Transactional outbox implementation.
- Queue technology and delivery semantics.
- Worker lease, heartbeat and fencing implementation details.
- Distributed execution and multi-worker coordination.
- Retry lineage and checkpoint lineage columns.
- User identity, authorization and multi-tenancy.
- Production object-storage provider.
- Backup, disaster recovery and retention implementation.
- High-volume event and metric partitioning.
- Formal statistical reproducibility evaluation service.

## 21. Implementation Boundary

This specification defines the lifecycle and reproducibility contract only.

The next implementation stages must translate these rules into:
- domain entities and services
- persistence contracts
- database constraints and transaction behavior
- storage interfaces
- execution orchestration contracts
- automated unit, integration and concurrency tests

No production database migration should be created until these contracts have
passed architecture review.

## 22. RunManifest Pending-State Schema Reconciliation

### 22.1 Problem identified

The Stage 2.1.2 data dictionary currently marks several RunManifest fields
as NOT NULL, although the manifest row must be created atomically with the
run before a compute worker has supplied its actual runtime evidence.

In particular:
- python_version is declared NOT NULL, but the actual worker Python version
  is only trustworthy after a worker has been allocated and inspected.
- compute_device is declared NOT NULL, but the actual device may differ from
  the requested device or may not yet be allocated.
- reproducibility_status is declared NOT NULL, although provenance cannot be
  classified until required evidence has been collected and verified.

Writing control-plane values into observed-worker fields would misrepresent
the execution environment. This is prohibited.

### 22.2 Decision

RunManifest has an explicit lifecycle:

| Manifest state | Meaning |
|---|---|
| PENDING | Manifest row exists, evidence is being collected |
| FINALIZED | Evidence collection is complete for this run; manifest is immutable |

The manifest row is inserted in the same transaction as ExperimentRun creation.

While PENDING:
- finalized_at is NULL.
- reproducibility_status is NULL.
- Actual worker python_version may be NULL.
- Actual compute_device may be NULL.
- Requested execution profile is captured separately from observed values.
- hardware_json and runtime_json remain valid JSON documents and explicitly
  identify fields whose capture state is pending.
- Request-time evidence may be recorded, but it must not be represented as
  observed worker evidence.

Before PREPARING -> RUNNING:
- The worker captures actual runtime and hardware evidence.
- The platform verifies source, dependencies, configuration and datasets.
- The platform evaluates provenance completeness.
- The manifest is changed to FINALIZED.
- finalized_at is assigned.
- reproducibility_status is assigned as complete, partial or not_reproducible.
- The manifest finalization and run transition commit atomically.

If a run terminates before RUNNING:
- The manifest is finalized with the evidence available.
- Missing worker-observed fields remain NULL.
- reproducibility_status must be partial or not_reproducible as appropriate.
- The manifest must never claim complete provenance without the required evidence.

A FINALIZED manifest cannot return to PENDING or be edited in place.

### 22.3 Required schema reconciliation

The Stage 2.1.2 ERD and data dictionary must be reconciled before persistence
implementation. The intended logical changes are:

- Add manifest_state with PENDING and FINALIZED values.
- Add finalized_at as a nullable TIMESTAMPTZ.
- Make reproducibility_status nullable while manifest_state is PENDING.
- Make actual python_version nullable until worker evidence exists.
- Distinguish requested compute device from actual observed compute_device.
- Keep actual compute_device nullable until observed.
- Retain valid JSON objects for hardware_json and runtime_json, using explicit
  capture-state markers while evidence is pending.
- Add database checks so FINALIZED manifests have finalized_at and a valid
  reproducibility_status.
- Prevent changes to a FINALIZED manifest through the persistence interface.

The exact SQL constraints and migration details belong to a later persistence
stage. This section defines the required logical behavior, not executable SQL.

### 22.4 Acceptance criteria addition

Stage 2.1.3 cannot pass final architecture review unless:
- PENDING and FINALIZED manifest states are explicit.
- Unknown worker-observed values are not fabricated.
- Reproducibility classification is deferred until finalization.
- Finalization is atomic with PREPARING -> RUNNING.
- Early terminal runs can finalize with partial or not_reproducible evidence.
- The required data dictionary and ERD changes are recorded for Stage 2.1.4.

## 23. Architecture Review Observations

The current Stage 2.1.1 domain implementation was compared with this
specification. The following are known implementation gaps, not accepted
deviations:

1. ExperimentRun does not yet contain experiment_revision_id or run_number.
2. ExperimentRevision is not yet implemented as a dedicated immutable entity.
3. ExperimentRun timestamp construction does not enforce the complete
   chronological order queued_at <= started_at <= finished_at.
4. ExperimentRun construction does not yet enforce every status-specific
   timestamp invariant.
5. RunManifest and RunEvent do not yet have dedicated domain contracts.
6. Frozen dataclasses do not by themselves guarantee deep immutability of
   nested dictionaries or lists.

These gaps must be addressed with unit tests before persistence integration.

The Stage 2.1.2 ERD and data dictionary also require a complete column-level
reconciliation. Review every entity, column, type, nullability, key, uniqueness
rule and lifecycle field. The pending/finalized manifest lifecycle is included.

The previous 40/40 Stage 2.1.2 validation checked selected logical requirements
and table-name coverage. It did not constitute a complete column-by-column
schema equivalence proof.

## 24. Normative Clarifications for Architecture Review

### 24.1 RFC 8785 JCS conformance

The nexus-jcs-v1 profile MUST apply to both ExperimentRevision
specification_sha256 and effective run configuration digests.

The following requirements are normative:

- Duplicate property names rejected: JSON objects containing duplicate
  property names MUST be rejected before conversion into a mapping that
  could silently discard duplicate-name evidence.
- Non-finite values rejected: NaN, positive Infinity and negative Infinity
  MUST be rejected before canonicalization.
- Array order preserved: JCS preserves array element order. JSON objects
  nested inside arrays still have their properties recursively canonicalized.
- Unicode strings MUST be preserved exactly as received. NFC, NFD or any
  other Unicode normalization MUST NOT be applied by the canonicalizer.
- Object property sorting MUST follow RFC 8785, including its UTF-16 code-unit
  comparison rules. Locale-sensitive sorting MUST NOT be used.
- Primitive serialization MUST follow the ECMAScript serialization rules
  referenced by RFC 8785.
- Inputs MUST comply with I-JSON constraints. Values that cannot be represented
  with the required IEEE 754 binary64 semantics MUST use explicit typed-string
  representations where the application schema permits them.
- Invalid Unicode data MUST be rejected.
- The canonicalization profile identifier nexus-jcs-v1 MUST be retained
  alongside the digest or in immutable metadata that can be resolved later.

A digest is meaningful only when the canonicalization profile and exact input
data remain available. The digest alone is not a substitute for storing the
canonical specification or effective configuration.

### 24.2 Event and metric writer concurrency

RunEvent sequence allocation must serialize on the parent ExperimentRun row.
The run lock, next sequence allocation, event insertion and any related run
status update must be committed atomically.

RunMetric uses a separate sequence namespace. The initial implementation
permits one authoritative metric writer per run. Concurrent metric writers
require a database-backed allocator or a fenced single-writer design before
they can be enabled.

The uniqueness constraints remain the final duplicate-sequence safeguard;
they do not replace application-level concurrency control.

### 24.3 Retry and resume semantics

A retry creates a new run. It never reopens or resets a FAILED, CANCELLED,
INTERRUPTED or COMPLETED run.

The new run receives a new UUID, a new run number, its own RunManifest and
its own event sequence. It may reuse an immutable revision, parameter set
or dataset version only when those exact inputs are explicitly recorded again.

Checkpoint resume is also a new run and must reference the exact checkpoint
artifact from the previous run.

### 24.4 Known domain-model implementation gaps

The current domain implementation does not enforce the complete chronological
order queued_at <= started_at <= finished_at for all supplied lifecycle
timestamps. This must be addressed before persistence integration.

The domain implementation must also enforce status-specific timestamp rules:
- CREATED has no queued_at, started_at or finished_at.
- QUEUED requires queued_at and has no started_at or finished_at.
- PREPARING requires queued_at and has no started_at or finished_at.
- RUNNING requires queued_at and started_at, with no finished_at.
- Every terminal status requires finished_at.
- FAILED requires a non-empty failure_reason.
- Non-FAILED states must not retain failure_reason.

These are target invariants for the future domain implementation. They are
not a claim that the current Stage 2.1.1 entities already enforce them.

### 24.5 Stage 2.1.4 schema reconciliation requirement

Stage 2.1.4 requires a complete column-level reconciliation between the ERD,
data dictionary, lifecycle specification and domain contracts.

The reconciliation must cover every table and every column, including:
- column name and logical meaning;
- PostgreSQL data type and length/precision;
- nullable and NOT NULL behavior;
- primary keys and foreign keys;
- composite keys and composite foreign keys;
- unique and check constraints;
- default values and generated values;
- lifecycle timestamps and status-dependent nullability;
- indexes and their intended query patterns;
- immutable and append-only policies;
- object-storage references and checksum fields.

The review must explicitly include the PENDING/FINALIZED RunManifest lifecycle.
No SQL migration may be generated from a partially reconciled schema.
