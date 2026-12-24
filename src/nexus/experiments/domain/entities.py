from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from uuid import UUID, uuid4

from nexus.experiments.domain.enums import (
    ExperimentStatus,
    ProjectStatus,
    RunStatus,
)
from nexus.experiments.domain.exceptions import (
    InvalidStateTransition,
    InvariantViolation,
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def normalize_timestamp(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise InvariantViolation("Timestamps must include timezone information.")
    return value.astimezone(timezone.utc)


def validate_name(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise InvariantViolation(f"{field_name} must be a non-empty string.")
    return value.strip()


@dataclass(frozen=True, slots=True)
class ResearchProject:
    name: str
    description: str = ""
    id: UUID = field(default_factory=uuid4)
    status: ProjectStatus = ProjectStatus.ACTIVE
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", validate_name(self.name, "Project name"))
        created = normalize_timestamp(self.created_at)
        updated = normalize_timestamp(self.updated_at)

        if updated < created:
            raise InvariantViolation("Project updated_at cannot precede created_at.")

        object.__setattr__(self, "created_at", created)
        object.__setattr__(self, "updated_at", updated)


@dataclass(frozen=True, slots=True)
class Experiment:
    project_id: UUID
    name: str
    objective: str
    description: str = ""
    hypothesis: str | None = None
    id: UUID = field(default_factory=uuid4)
    status: ExperimentStatus = ExperimentStatus.DRAFT
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        if not isinstance(self.project_id, UUID):
            raise InvariantViolation("Experiment project_id must be a UUID.")

        object.__setattr__(self, "name", validate_name(self.name, "Experiment name"))
        object.__setattr__(
            self,
            "objective",
            validate_name(self.objective, "Experiment objective"),
        )

        created = normalize_timestamp(self.created_at)
        updated = normalize_timestamp(self.updated_at)

        if updated < created:
            raise InvariantViolation("Experiment updated_at cannot precede created_at.")

        if self.hypothesis is not None:
            object.__setattr__(self, "hypothesis", self.hypothesis.strip())

        object.__setattr__(self, "created_at", created)
        object.__setattr__(self, "updated_at", updated)


_ALLOWED_TRANSITIONS = {
    RunStatus.CREATED: {
        RunStatus.QUEUED,
        RunStatus.CANCELLED,
    },
    RunStatus.QUEUED: {
        RunStatus.PREPARING,
        RunStatus.FAILED,
        RunStatus.CANCELLED,
        RunStatus.INTERRUPTED,
    },
    RunStatus.PREPARING: {
        RunStatus.RUNNING,
        RunStatus.FAILED,
        RunStatus.CANCELLED,
        RunStatus.INTERRUPTED,
    },
    RunStatus.RUNNING: {
        RunStatus.COMPLETED,
        RunStatus.FAILED,
        RunStatus.CANCELLED,
        RunStatus.INTERRUPTED,
    },
}


@dataclass(frozen=True, slots=True)
class ExperimentRun:
    experiment_id: UUID
    id: UUID = field(default_factory=uuid4)
    status: RunStatus = RunStatus.CREATED
    created_at: datetime = field(default_factory=utc_now)
    queued_at: datetime | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    failure_reason: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.experiment_id, UUID):
            raise InvariantViolation("ExperimentRun experiment_id must be a UUID.")

        created = normalize_timestamp(self.created_at)
        object.__setattr__(self, "created_at", created)

        timestamps = [
            normalize_timestamp(value)
            for value in (
                self.queued_at,
                self.started_at,
                self.finished_at,
            )
            if value is not None
        ]

        if any(value < created for value in timestamps):
            raise InvariantViolation(
                "Run lifecycle timestamps cannot precede created_at."
            )

        if self.queued_at is not None:
            object.__setattr__(self, "queued_at", normalize_timestamp(self.queued_at))

        if self.started_at is not None:
            object.__setattr__(self, "started_at", normalize_timestamp(self.started_at))

        if self.finished_at is not None:
            object.__setattr__(
                self, "finished_at", normalize_timestamp(self.finished_at)
            )

        if self.status == RunStatus.FAILED:
            if not self.failure_reason or not self.failure_reason.strip():
                raise InvariantViolation("Failed runs require a failure_reason.")
        elif self.failure_reason is not None:
            raise InvariantViolation("failure_reason is only valid for failed runs.")

    def transition_to(
        self,
        target: RunStatus,
        at: datetime | None = None,
        failure_reason: str | None = None,
    ) -> "ExperimentRun":
        if not isinstance(target, RunStatus):
            raise InvariantViolation("Target must be a RunStatus value.")

        allowed = _ALLOWED_TRANSITIONS.get(self.status, set())

        if target not in allowed:
            raise InvalidStateTransition(
                f"Transition from {self.status.value} "
                f"to {target.value} is not permitted."
            )

        event_time = normalize_timestamp(at or utc_now())

        previous_times = [
            value
            for value in (
                self.created_at,
                self.queued_at,
                self.started_at,
                self.finished_at,
            )
            if value is not None
        ]

        if event_time < max(previous_times):
            raise InvariantViolation("Lifecycle event timestamp cannot move backwards.")

        if target == RunStatus.FAILED:
            if not failure_reason or not failure_reason.strip():
                raise InvariantViolation(
                    "A failure_reason is required for failed runs."
                )
            failure_reason = failure_reason.strip()
        elif failure_reason is not None:
            raise InvariantViolation("failure_reason can only be supplied for FAILED.")

        changes = {"status": target}

        if target == RunStatus.QUEUED:
            changes["queued_at"] = event_time

        elif target == RunStatus.RUNNING:
            changes["started_at"] = event_time

        if target.is_terminal:
            changes["finished_at"] = event_time

        changes["failure_reason"] = failure_reason

        return replace(self, **changes)
