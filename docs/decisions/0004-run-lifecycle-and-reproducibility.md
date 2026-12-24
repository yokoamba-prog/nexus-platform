# ADR 0004: Run Lifecycle and Reproducibility Contract

Status: Proposed
Stage: 2.1.3 — Lifecycle & Reproducibility Specification
Decision scope: Logical domain and execution contract

## Context

NEXUS must support repeatable research and engineering experiments while preserving
historical execution evidence.

The Stage 2.1.1 domain model defines immutable ResearchProject, Experiment and
ExperimentRun entities and an initial run state machine.

The Stage 2.1.2 data architecture introduces ExperimentRevision, run numbering,
RunManifest, immutable dataset versions, append-only RunEvents and transactional
run creation.

The implementation must reconcile these concepts before persistence and worker
orchestration are built.

## Decision 1: A run is bound to an immutable experiment revision

Every run references exactly one ExperimentRevision belonging to the same experiment.

The revision is immutable. Changes to the experiment definition create a new revision.
A queued or running run never follows a newer revision automatically.

The run stores both experiment_revision_id and run_number.

## Decision 2: Run numbers are unique and concurrency-safe

Run numbers are positive and unique within an experiment.

Allocation takes a transaction and locks the parent experiment row using
SELECT FOR UPDATE. A committed run number is never reused.

The unique database constraint remains the final duplicate-allocation safeguard.

## Decision 3: Terminal runs are immutable

COMPLETED, FAILED, CANCELLED and INTERRUPTED are terminal states.

No terminal run may be reset or resumed in place.

Retry and checkpoint-resume operations create new runs with new identifiers,
run numbers, manifests and event histories.

## Decision 4: Current state is an event-backed projection

The run row stores the current status and lifecycle timestamps.

RunEvent stores append-only transition history. This is not full event sourcing:
the run row remains the current state projection, while the event log provides
an immutable audit history.

A state transition and its event must commit in the same database transaction.

Event sequence number is the authoritative ordering mechanism.

## Decision 5: RunManifest is created atomically and finalized before execution

Exactly one manifest row is created with the run.

Request-time evidence is captured during run creation. Actual worker runtime and
hardware evidence is collected during PREPARING.

The manifest must be finalized before the PREPARING -> RUNNING transition commits.
After RUNNING begins, the manifest is immutable.

If a run terminates before RUNNING, the manifest is finalized with the available
evidence and must not overstate provenance completeness.

## Decision 6: Provenance completeness is not a determinism guarantee

The reproducibility_status values are:
- complete
- partial
- not_reproducible

Complete means that the required source, dependency, configuration, data,
randomness and environment evidence has been captured and verified.

It does not guarantee bitwise-identical results across different hardware,
drivers, software versions or nondeterministic algorithms.

The execution specification separately declares an equivalence mode:
bitwise, numerical, statistical or provenance_only.

## Decision 7: Recovery creates a new run

A failed, cancelled or interrupted run remains terminal.

A retry uses a new run identity and run number. It may reuse an immutable revision,
parameter set or dataset version, but the effective inputs must be recorded again.

Checkpoint resume also creates a new run and references the exact prior checkpoint
artifact. A dedicated lineage relationship is deferred to a later schema decision.

## Decision 8: Distributed execution is not claimed to be exactly once

Queue delivery may be at least once.

Worker-side idempotency, duplicate-delivery protection, worker leases, fencing and
a transactional outbox are required future orchestration capabilities.

NEXUS does not claim exactly-once distributed execution in this stage.


## Decision 9: A manifest has an explicit pending state

The RunManifest row is created atomically with ExperimentRun, but worker-observed
runtime and hardware evidence may not yet exist.

A manifest begins in PENDING state. Actual worker fields remain nullable until
captured. reproducibility_status remains unset until provenance evaluation.

The manifest becomes FINALIZED before PREPARING -> RUNNING commits, or when a run
terminates before execution. Finalization assigns finalized_at and a valid
reproducibility_status. A finalized manifest is immutable.

The Stage 2.1.2 ERD and data dictionary must be reconciled to represent this
lifecycle before persistence implementation. In particular, actual python_version,
actual compute_device and the reproducibility classification cannot be required
before worker evidence exists.

## Decision 10: Revision allocation serializes on the parent experiment

Revision creation and run creation acquire a lock on the same parent experiment
row. This serializes revision-number allocation and latest-revision selection.

A run resolves an exact committed revision while holding the parent lock and
persists that revision identity. It never follows a later revision automatically.

## Decision 11: Canonical JSON uses RFC 8785 JCS

NEXUS adopts RFC 8785 JSON Canonicalization Scheme under the profile identifier
nexus-jcs-v1 for experiment specification and effective configuration digests.

Unicode code point sequences are preserved as-is. The implementation rejects
duplicate property names, invalid Unicode and non-finite numbers. Values requiring
precision beyond JCS binary64 number semantics are represented as typed strings.

The profile identifier is retained with the digest so that future
canonicalization changes can be versioned without silently invalidating
historical hashes.

## Decision 12: Event ordering and metric writers are serialized

RunEvent sequence allocation is serialized on the parent run row and committed
atomically with event insertion and any corresponding state transition.

The initial metric persistence contract permits one authoritative writer per
run. Concurrent metric writers require a future database-backed allocator or
fenced single-writer design.

## Decision 13: Explicit JCS input and serialization requirements

The nexus-jcs-v1 profile applies to both ExperimentRevision specification
digests and effective run configuration digests.

JCS inputs must reject duplicate JSON property names, invalid Unicode and
non-finite numbers. Values must comply with I-JSON and IEEE 754 binary64
number constraints. Higher-precision values require explicit typed-string
semantics.

JCS preserves Unicode strings as-is without normalization, sorts object
properties recursively according to RFC 8785 UTF-16 code-unit ordering,
and preserves array element order. Primitive serialization follows the
ECMAScript rules referenced by RFC 8785.

The canonicalization profile identifier and source data must remain
available so historical digests can be independently verified.

## Consequences

Positive:
- Historical runs remain auditable and immutable.
- Concurrent run creation has an explicit serialization point.
- Run provenance is captured before results can be produced.
- Reproducibility claims become evidence-based.
- Retry and recovery behavior do not corrupt previous execution history.

Trade-offs:
- Run creation and transition operations require explicit transaction boundaries.
- Source snapshots and object uploads require coordination with metadata persistence.
- Manifest finalization introduces a pre-execution validation gate.
- The domain model must be extended before persistence implementation.
- Some operational capabilities remain deferred to the orchestration contract.

## Required follow-up work

Before implementation:
1. Add experiment_revision_id and run_number to ExperimentRun.
2. Introduce ExperimentRevision as an immutable domain entity.
3. Define RunManifest and RunEvent contracts.
4. Strengthen constructor timestamp and status invariants.
5. Implement and test the complete transition matrix.
6. Reconcile ERD and data dictionary column-level differences.
7. Define storage and execution interfaces.
8. Add transactional and concurrency tests when PostgreSQL persistence is introduced.

## Rejected alternatives

### Reopening failed or interrupted runs

Rejected because it overwrites the historical execution context and makes audit
and reproducibility evidence ambiguous.

### Updating experiment revisions in place

Rejected because existing runs could no longer identify the exact specification
under which they were executed.

### Treating a complete manifest as a guarantee of identical output

Rejected because hardware, numerical libraries, nondeterministic kernels and
distributed execution can affect results even when provenance is complete.

### Claiming exactly-once queue execution

Rejected because distributed delivery and worker failure require explicit
idempotency and fencing mechanisms; a database transaction alone cannot guarantee it.

## Implementation boundary

This ADR defines design decisions and follow-up requirements. It does not authorize
SQL migrations, production infrastructure deployment or implementation of a queue.
