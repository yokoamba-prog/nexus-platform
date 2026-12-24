class DomainError(ValueError):
    """Base exception for NEXUS domain rule violations."""


class InvariantViolation(DomainError):
    """Raised when an entity violates a domain invariant."""


class InvalidStateTransition(DomainError):
    """Raised when a lifecycle transition is not permitted."""
