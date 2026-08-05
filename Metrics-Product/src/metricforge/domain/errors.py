"""Domain-specific failures surfaced by the pipeline."""


class MetricForgeError(Exception):
    """Base class for expected application failures."""


class ContractViolation(MetricForgeError):
    """Raised when source data does not satisfy the public event contract."""


class QualityGateFailed(MetricForgeError):
    """Raised when a batch is unsafe to publish."""


class ConcurrentRunError(MetricForgeError):
    """Raised when an older run attempts to replace a newer checkpoint."""

