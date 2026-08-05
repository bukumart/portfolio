class MiraError(Exception):
    """Base exception for expected domain failures."""


class ValidationError(MiraError):
    """Raised when an input violates a domain invariant."""


class NoFeasibleAlternativeError(MiraError):
    """Raised when no material candidate satisfies a scenario."""

