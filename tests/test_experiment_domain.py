from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from nexus.experiments.domain import (
    Experiment,
    ExperimentRun,
    InvalidStateTransition,
    InvariantViolation,
    ResearchProject,
    RunStatus,
)


def test_research_project_requires_name():
    with pytest.raises(InvariantViolation):
        ResearchProject(name="   ")


def test_experiment_requires_project_id():
    with pytest.raises(InvariantViolation):
        Experiment(
            project_id="not-a-uuid",
            name="Model comparison",
            objective="Compare model performance",
        )


def test_experiment_requires_objective():
    with pytest.raises(InvariantViolation):
        Experiment(
            project_id=uuid4(),
            name="Model comparison",
            objective=" ",
        )


def test_run_lifecycle_completes():
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    experiment_id = uuid4()

    run = ExperimentRun(
        experiment_id=experiment_id,
        created_at=start,
    )

    run = run.transition_to(
        RunStatus.QUEUED,
        at=start + timedelta(seconds=1),
    )
    run = run.transition_to(
        RunStatus.PREPARING,
        at=start + timedelta(seconds=2),
    )
    run = run.transition_to(
        RunStatus.RUNNING,
        at=start + timedelta(seconds=3),
    )
    run = run.transition_to(
        RunStatus.COMPLETED,
        at=start + timedelta(seconds=4),
    )

    assert run.status == RunStatus.COMPLETED
    assert run.queued_at == start + timedelta(seconds=1)
    assert run.started_at == start + timedelta(seconds=3)
    assert run.finished_at == start + timedelta(seconds=4)


def test_invalid_transition_is_rejected():
    run = ExperimentRun(experiment_id=uuid4())

    with pytest.raises(InvalidStateTransition):
        run.transition_to(RunStatus.RUNNING)


def test_failed_run_requires_reason():
    run = ExperimentRun(experiment_id=uuid4())
    run = run.transition_to(RunStatus.QUEUED)
    run = run.transition_to(RunStatus.PREPARING)

    with pytest.raises(InvariantViolation):
        run.transition_to(RunStatus.FAILED)


def test_terminal_run_cannot_transition_again():
    run = ExperimentRun(experiment_id=uuid4())
    run = run.transition_to(RunStatus.CANCELLED)

    with pytest.raises(InvalidStateTransition):
        run.transition_to(RunStatus.QUEUED)


def test_lifecycle_timestamp_cannot_move_backwards():
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    run = ExperimentRun(
        experiment_id=uuid4(),
        created_at=start,
    )
    run = run.transition_to(
        RunStatus.QUEUED,
        at=start + timedelta(seconds=10),
    )

    with pytest.raises(InvariantViolation):
        run.transition_to(
            RunStatus.PREPARING,
            at=start + timedelta(seconds=5),
        )


def test_naive_datetime_is_rejected():
    with pytest.raises(InvariantViolation):
        ExperimentRun(
            experiment_id=uuid4(),
            created_at=datetime(2026, 1, 1),
        )


def test_failure_reason_is_recorded():
    run = ExperimentRun(experiment_id=uuid4())
    run = run.transition_to(RunStatus.QUEUED)
    run = run.transition_to(RunStatus.PREPARING)
    run = run.transition_to(
        RunStatus.FAILED,
        failure_reason="Worker initialization failed",
    )

    assert run.status == RunStatus.FAILED
    assert run.failure_reason == "Worker initialization failed"
    assert run.finished_at is not None
